"""R1 민감도 분석: 표 12의 "XGBoost·앙상블이 OLS보다 유의하게 낫다"(회귀, 시간 순서 방식, 묶음 B)가
의존 구조 가정에 얼마나 민감한지 잰다. 저장된 표본 외 예측값만 쓰고 모형을 다시 학습하지 않는다.
ipo_ml은 읽기만 하고 고치지 않는다.

1. 재현: 기본 시차(floor(602^(1/3)) = 8)로 표 12의 DM 통계량(XGBoost 2.13, 앙상블 2.11)을 재현한다.
   재현되지 않으면 아무것도 계산하지 않고 멈춘다.
2. 시차 민감도: 같은 함수(ipo_ml.significance.diebold_mariano), 같은 정렬(상장일 순), 같은 HLN 보정으로
   시차 0, 8, 15, 30, 60, 75의 DM 통계량과 양측 p값.
3. 블록 부트스트랩: d = L(OLS) - L(모형)의 평균을 (a) 상장 월, (b) 상장 연도 블록을 통째로 복원 추출해
   재표본한다. 반복 10,000회, 시드 20261109. 양측 p값 = |부트스트랩 평균 - 관측 평균| >= |관측 평균|인 비율,
   95% 구간 = 부트스트랩 평균의 2.5%·97.5% 분위수.
4. 연도별: 연도마다 평균 d, 부호, 그 연도의 DM 통계량(시차 floor(n_year^(1/3))), 모형이 OLS보다 제곱오차가
   작은 연도 수와 정확 이항(부호) 검정 양측 p값.

실행(저장소 최상위에서): .venv/Scripts/python.exe -B docs/paper/ars/11_r1_sensitivity/run_dm_sensitivity.py
산출물(이 폴더): dm_lag_sensitivity.csv, dm_block_bootstrap.csv, dm_by_year.csv
"""

from __future__ import annotations

import sys

sys.dont_write_bytecode = True  # ipo_ml/__pycache__에 아무것도 쓰지 않는다

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]  # 11_r1_sensitivity -> ars -> paper -> docs -> 저장소 최상위
sys.path.insert(0, str(ROOT))

from ipo_ml.modeling import load_dataset  # noqa: E402
from ipo_ml.significance import diebold_mariano, load_predictions, loss  # noqa: E402

SCHEME, TASK, FEATURE_SET = "time", "reg", "B"
BASE = "ols"
MODELS = {"xgb": "XGBoost", "ens": "RF+XGB 앙상블", "rf": "RF", "mars": "MARS"}
EXPECTED = {"xgb": 2.13, "ens": 2.11}  # 표 12(논문), OLS 대 모형 순서라 양수면 모형이 낫다
LAGS = (0, 8, 15, 30, 60, 75)
GRID = range(0, 101)  # 보조: p값이 0.05를 처음 넘는 시차를 찾는 촘촘한 격자
SEED = 20261109
REPS = 10_000


def integer_cube_root(n: int) -> int:
    """floor(n^(1/3))를 부동소수 오차 없이(예: 64 -> 4) 구한다."""
    r = int(round(n ** (1 / 3)))
    while r ** 3 > n:
        r -= 1
    while (r + 1) ** 3 <= n:
        r += 1
    return r


def block_bootstrap(d: np.ndarray, draws: np.ndarray, codes: np.ndarray, n_blocks: int) -> dict:
    """블록 단위 복원 추출. draws는 (반복 수 x 블록 수) 블록 번호. 블록 크기가 달라 표본 크기도 반복마다 다르다."""
    sums = np.bincount(codes, weights=d, minlength=n_blocks)
    counts = np.bincount(codes, minlength=n_blocks)
    boot_mean = sums[draws].sum(axis=1) / counts[draws].sum(axis=1)
    observed = d.mean()
    centered = boot_mean - observed
    low, high = np.percentile(boot_mean, [2.5, 97.5])
    return {"n_blocks": n_blocks, "block_size_min": int(counts.min()), "block_size_max": int(counts.max()),
            "mean_d": observed, "boot_se": boot_mean.std(ddof=1), "z_boot": observed / boot_mean.std(ddof=1),
            "boot_p": float(np.mean(np.abs(centered) >= abs(observed))),
            "ci95_low": low, "ci95_high": high, "share_boot_mean_le_0": float(np.mean(boot_mean <= 0))}


def main() -> None:
    data = load_dataset()
    listing_dates = data.set_index("stock_code")["listing_date"]
    table = load_predictions(SCHEME, TASK, FEATURE_SET, listing_dates)  # 표 12와 같은 함수·같은 정렬
    dates = pd.to_datetime(listing_dates.reindex(table.index))
    n = len(table)
    missing = table[[BASE, *MODELS]].isna().sum()
    if n != 602 or missing.any() or dates.isna().any():
        raise SystemExit(f"표본 확인 실패: n={n}, 결측 예측={missing.to_dict()}, 상장일 결측={dates.isna().sum()}")
    if not dates.is_monotonic_increasing:
        raise SystemExit("상장일 순 정렬이 아니다")
    base_loss = loss(table, BASE)
    losses = {m: loss(table, m) for m in MODELS}

    # 1. 재현
    print(f"== 재현 확인 (n={n}, 기본 시차={int(np.floor(n ** (1 / 3)))})")
    reproduced = True
    for model, expected in EXPECTED.items():
        _, statistic, p_value = diebold_mariano(base_loss, losses[model])
        ok = round(statistic, 2) == expected
        reproduced &= ok
        print(f"{MODELS[model]} vs OLS: DM={statistic:.4f} p={p_value:.4f} (표 12: {expected:.2f}) -> {'일치' if ok else '불일치'}")
    if not reproduced:
        raise SystemExit("표 12를 재현하지 못했다. 이후 분석을 하지 않는다.")

    # 2. 시차 민감도
    lag_rows = []
    for model, label in MODELS.items():
        for lag in LAGS:
            mean_d, statistic, p_value = diebold_mariano(base_loss, losses[model], lag=lag)
            lag_rows.append({"model": model, "label": label, "n": n, "lag": lag, "default_lag": lag == 8,
                             "loss_ols": base_loss.mean(), "loss_model": losses[model].mean(), "mean_d": mean_d,
                             "dm_stat": statistic, "dm_p": p_value, "sig_5pct": p_value < 0.05})
    lag_table = pd.DataFrame(lag_rows)
    lag_table.to_csv(HERE / "dm_lag_sensitivity.csv", index=False, encoding="utf-8-sig")
    print("\n== 시차 민감도 (양수면 모형이 OLS보다 낫다)")
    print(lag_table.pivot(index="lag", columns="model", values="dm_stat").round(3).to_string())
    print(lag_table.pivot(index="lag", columns="model", values="dm_p").round(4).to_string())
    print("\n== 보조: 시차 0~100 격자")
    for model in MODELS:
        grid = [(lag, *diebold_mariano(base_loss, losses[model], lag=lag)[1:]) for lag in GRID]
        crossing = next((lag for lag, _, p in grid if p >= 0.05), None)
        p_max = max(grid, key=lambda row: row[2])
        print(f"{model}: p>=0.05가 처음 되는 시차={crossing}, 격자 최대 p={p_max[2]:.4f}(시차 {p_max[0]}), "
              f"격자 최소 DM={min(row[1] for row in grid):.3f}")

    # 3. 블록 부트스트랩 (모형 간 같은 블록 추출을 공유한다)
    blockings = {"month": dates.dt.strftime("%Y-%m").to_numpy(), "year": dates.dt.year.astype(str).to_numpy()}
    boot_rows = []
    for blocking, labels in blockings.items():
        codes, uniques = pd.factorize(labels)
        draws = np.random.default_rng(SEED).integers(0, len(uniques), size=(REPS, len(uniques)))
        for model, label in MODELS.items():
            boot_rows.append({"model": model, "label": label, "blocking": blocking, "n": n, "reps": REPS,
                              "seed": SEED, **block_bootstrap(base_loss - losses[model], draws, codes, len(uniques))})
    boot_table = pd.DataFrame(boot_rows)
    boot_table["sig_5pct"] = boot_table["boot_p"] < 0.05
    boot_table.to_csv(HERE / "dm_block_bootstrap.csv", index=False, encoding="utf-8-sig")
    print("\n== 블록 부트스트랩")
    print(boot_table.drop(columns=["label", "n", "reps", "seed"]).round(4).to_string(index=False))

    # 4. 연도별
    years = dates.dt.year.to_numpy()
    year_rows = []
    for model, label in MODELS.items():
        rows = []
        for year in np.unique(years):
            mask = years == year
            n_year = int(mask.sum())
            lag = integer_cube_root(n_year)
            mean_d, statistic, p_value = diebold_mariano(base_loss[mask], losses[model][mask], lag=lag)
            rows.append({"model": model, "label": label, "year": int(year), "n": n_year,
                         "loss_ols": base_loss[mask].mean(), "loss_model": losses[model][mask].mean(),
                         "mean_d": mean_d, "sign": "+" if mean_d > 0 else "-" if mean_d < 0 else "0",
                         "lag": lag, "lag_float_floor": int(np.floor(n_year ** (1 / 3))),
                         "dm_stat": statistic, "dm_p": p_value})
        wins = sum(r["mean_d"] > 0 for r in rows)
        sign_p = stats.binomtest(wins, len(rows), 0.5, alternative="two-sided").pvalue
        for r in rows:
            r.update({"years_model_better": wins, "n_years": len(rows), "sign_test_p": sign_p})
        year_rows.extend(rows)
    year_table = pd.DataFrame(year_rows)
    year_table.to_csv(HERE / "dm_by_year.csv", index=False, encoding="utf-8-sig")
    print("\n== 연도별 (mean_d > 0이면 그 해 모형의 제곱오차가 작다)")
    print(year_table.drop(columns=["label"]).round(4).to_string(index=False))
    print("\n== 부호 검정")
    print(year_table.groupby("model")[["years_model_better", "n_years", "sign_test_p"]].first().round(4).to_string())


if __name__ == "__main__":
    main()
