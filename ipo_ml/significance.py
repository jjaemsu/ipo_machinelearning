"""모형 간 표본 외 예측력 차이의 유의성 검정(docs/methodology.md 17절). modeling이 저장한 예측값만 쓰고 다시 학습하지 않는다.

- Diebold–Mariano(1995) 검정: 손실 차이 d_i = L(A)_i - L(B)_i의 평균이 0인지 검정한다.
  회귀는 제곱오차, 손실 분류는 Brier 점수(손실 확률과 0/1 실제값의 제곱오차)를 손실로 쓴다.
  종목을 상장일 순으로 놓고 Newey–West 분산(Bartlett 커널, 시차 floor(n^(1/3)))으로 같은 시기 상장 종목의
  오차 상관을 반영하며, Harvey–Leybourne–Newbold(1997) 소표본 보정 후 t(n-1) 분포로 양측 p값을 구한다.
  통계량이 음수면 A의 손실이 작다(A가 낫다).
- DeLong(1988) 검정(손실 분류): 같은 종목에서 두 모형의 AUC 차이를 검정한다(Sun·Xu 2014 빠른 계산).
- 비교 대상: (1) 같은 방식·변수 묶음 안의 모든 모형 쌍(원논문 Table 5 Panel B와 같은 구성),
  (2) 같은 모형의 변수 묶음 간(B vs A, C vs B, C vs A; 같은 표본 외 종목).
  (3) 시간 순서 방식의 한국 변수 보조 묶음(K, K2, K3) 비교(KOREAN_PAIRS).

실행: python -m ipo_ml.significance
산출물: data/processed/significance/pairwise.csv, feature_sets.csv
"""

from __future__ import annotations

import itertools
import sys

import numpy as np
import pandas as pd
from scipy import stats

from ipo_ml.cache import PROJECT_ROOT
from ipo_ml.modeling import OUTPUT, load_dataset


SIGNIFICANCE = PROJECT_ROOT / "data/processed/significance"
TASKS = ("reg", "bin")
SCHEMES = ("time", "random")
SETS = ("A", "B", "C")
SET_PAIRS = (("B", "A"), ("C", "B"), ("C", "A"))
# 보조 묶음은 시간 순서 방식으로만 추정했다
KOREAN_PAIRS = (("K2", "A"), ("K2", "B"), ("K", "K2"), ("K3", "K2"), ("K3", "B"), ("K3", "A"),
                ("B", "P"), ("P", "A"))  # P = 청약 전 묶음(B - 일반청약 경쟁률)


def newey_west_variance(d: np.ndarray, lag: int) -> float:
    """평균의 장기 분산 추정치 gamma_0 + 2 sum w_k gamma_k (w_k = 1 - k/(lag+1))."""
    centered = d - d.mean()
    n = len(d)
    variance = centered @ centered / n
    for k in range(1, lag + 1):
        variance += 2 * (1 - k / (lag + 1)) * (centered[k:] @ centered[:-k]) / n
    return variance


def default_lag(n: int) -> int:
    """Newey–West 기본 시차 floor(n^(1/3))를 정수로 계산한다.

    n ** (1/3)은 부동소수 오차로 세제곱수에서 1 작게 나온다(64 ** (1/3) = 3.999…).
    """
    lag = round(n ** (1 / 3))
    while lag ** 3 > n:
        lag -= 1
    while (lag + 1) ** 3 <= n:
        lag += 1
    return lag


def diebold_mariano(loss_a: np.ndarray, loss_b: np.ndarray, lag: int | None = None) -> tuple[float, float, float]:
    """(평균 손실 차이, HLN 보정 DM 통계량, 양측 p값). 입력은 시간 순으로 정렬돼 있어야 한다."""
    d = np.asarray(loss_a, float) - np.asarray(loss_b, float)
    n = len(d)
    lag = default_lag(n) if lag is None else lag
    variance = newey_west_variance(d, lag)
    if not variance > 0:
        return float(d.mean()), np.nan, np.nan
    statistic = d.mean() / np.sqrt(variance / n) * np.sqrt((n - 1) / n)  # HLN 보정(1기 앞 예측, h=1)
    return float(d.mean()), float(statistic), float(2 * stats.t.sf(abs(statistic), n - 1))


def _midrank(x: np.ndarray) -> np.ndarray:
    order = np.argsort(x, kind="mergesort")
    sorted_x = x[order]
    ranks = np.empty(len(x))
    i = 0
    while i < len(x):
        j = i
        while j < len(x) and sorted_x[j] == sorted_x[i]:
            j += 1
        ranks[i:j] = 0.5 * (i + j - 1) + 1
        i = j
    result = np.empty(len(x))
    result[order] = ranks
    return result


def delong(y: np.ndarray, score_a: np.ndarray, score_b: np.ndarray) -> tuple[float, float, float, float]:
    """(AUC A, AUC B, z, 양측 p값). y=1이 양성(손실)."""
    y = np.asarray(y).astype(bool)
    m, n = y.sum(), (~y).sum()
    aucs, v10, v01 = [], [], []
    for score in (np.asarray(score_a, float), np.asarray(score_b, float)):
        positive, negative = score[y], score[~y]
        tx, ty, tz = _midrank(positive), _midrank(negative), _midrank(np.concatenate([positive, negative]))
        aucs.append((tz[:m].sum() - m * (m + 1) / 2) / (m * n))
        v10.append((tz[:m] - tx) / n)
        v01.append(1 - (tz[m:] - ty) / m)
    covariance = np.cov(np.vstack(v10)) / m + np.cov(np.vstack(v01)) / n
    variance = covariance[0, 0] + covariance[1, 1] - 2 * covariance[0, 1]
    if not variance > 0:
        return aucs[0], aucs[1], np.nan, np.nan
    z = (aucs[0] - aucs[1]) / np.sqrt(variance)
    return float(aucs[0]), float(aucs[1]), float(z), float(2 * stats.norm.sf(abs(z)))


def load_predictions(scheme: str, task: str, feature_set: str, listing_dates: pd.Series) -> pd.DataFrame:
    """종목 x 모형 표: 회귀는 예측 수익률, 분류는 손실 확률(p1). 행은 상장일 순, 'y' 열은 실제값."""
    frame = pd.read_csv(OUTPUT / f"{scheme}_{task}_{feature_set}_predictions.csv", dtype={"stock_code": str})
    mars = OUTPUT / "mars" / f"{scheme}_{task}_{feature_set}_predictions.csv"  # R earth로 따로 적합한 MARS(ipo_ml.mars)
    if mars.exists():
        frame = pd.concat([frame, pd.read_csv(mars, dtype={"stock_code": str})], ignore_index=True)
    value = "prediction" if task == "reg" else "p1"
    table = frame.pivot(index="stock_code", columns="model", values=value)
    table["y"] = frame.groupby("stock_code")["y"].first()
    table["listing_date"] = listing_dates.reindex(table.index)
    return table.sort_values(["listing_date"]).rename_axis(None).drop(columns="listing_date").sort_index(axis=1)


def loss(table: pd.DataFrame, model: str) -> np.ndarray:
    return ((table["y"] - table[model]) ** 2).to_numpy()  # 회귀는 제곱오차, 분류(p1)는 Brier


def _row(task: str, table_a: pd.DataFrame, model_a: str, table_b: pd.DataFrame, model_b: str) -> dict:
    mean_diff, statistic, p_value = diebold_mariano(loss(table_a, model_a), loss(table_b, model_b))
    row = {"n": len(table_a), "loss_a": loss(table_a, model_a).mean(), "loss_b": loss(table_b, model_b).mean(),
           "mean_diff": mean_diff, "dm_stat": statistic, "dm_p": p_value}
    if task == "bin":
        auc_a, auc_b, z, auc_p = delong(table_a["y"], table_a[model_a], table_b[model_b])
        row.update({"auc_a": auc_a, "auc_b": auc_b, "delong_z": z, "delong_p": auc_p})
    return row


def run() -> tuple[pd.DataFrame, pd.DataFrame]:
    data = load_dataset()
    listing_dates = data.set_index("stock_code")["listing_date"]
    pairwise, across = [], []
    for scheme, task in itertools.product(SCHEMES, TASKS):
        tables = {s: load_predictions(scheme, task, s, listing_dates) for s in SETS}
        for feature_set, table in tables.items():  # 모형 쌍 비교는 주 묶음 A·B·C만
            models = [c for c in table.columns if c != "y"]
            for model_a, model_b in itertools.permutations(models, 2):
                pairwise.append({"scheme": scheme, "task": task, "set": feature_set, "model_a": model_a,
                                 "model_b": model_b, **_row(task, table, model_a, table, model_b)})
        pairs = SET_PAIRS
        if scheme == "time":
            tables.update({s: load_predictions(scheme, task, s, listing_dates) for s in ("K", "K2", "K3", "P")})
            pairs = SET_PAIRS + KOREAN_PAIRS
        for set_a, set_b in pairs:
            table_a, table_b = tables[set_a], tables[set_b]
            if not table_a.index.equals(table_b.index):  # 같은 종목·같은 순서여야 짝지은 검정이 된다
                raise ValueError(f"{scheme} {task}: 묶음 {set_a}와 {set_b}의 표본 외 종목이 다르다")
            for model in [c for c in table_a.columns if c != "y" and c in table_b.columns]:
                across.append({"scheme": scheme, "task": task, "model": model, "set_a": set_a, "set_b": set_b,
                               **_row(task, table_a, model, table_b, model)})
    SIGNIFICANCE.mkdir(parents=True, exist_ok=True)
    pairwise, across = pd.DataFrame(pairwise), pd.DataFrame(across)
    pairwise.to_csv(SIGNIFICANCE / "pairwise.csv", index=False, encoding="utf-8-sig")
    across.to_csv(SIGNIFICANCE / "feature_sets.csv", index=False, encoding="utf-8-sig")
    return pairwise, across


def _stars(p: float) -> str:
    return "" if not np.isfinite(p) else "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""


def main(argv: list[str]) -> None:
    pairwise, across = run()
    for (scheme, task, feature_set), part in pairwise.groupby(["scheme", "task", "set"], sort=False):
        cells = part.assign(cell=[f"{s:.2f}{_stars(p)}" for s, p in zip(part["dm_stat"], part["dm_p"])])
        print(f"== DM {scheme} {task} {feature_set} (행 A vs 열 B, 음수면 행 모형이 낫다)")
        print(cells.pivot(index="model_a", columns="model_b", values="cell").fillna("").to_string())
        if task == "bin":
            cells = part.assign(cell=[f"{z:.2f}{_stars(p)}" for z, p in zip(part["delong_z"], part["delong_p"])])
            print(f"== DeLong {scheme} {task} {feature_set} (양수면 행 모형 AUC가 높다)")
            print(cells.pivot(index="model_a", columns="model_b", values="cell").fillna("").to_string())
    columns = ["scheme", "task", "model", "set_a", "set_b", "mean_diff", "dm_stat", "dm_p"]
    print("== 변수 묶음 간")
    print(across[columns + (["delong_z", "delong_p"])].round(4).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:])
