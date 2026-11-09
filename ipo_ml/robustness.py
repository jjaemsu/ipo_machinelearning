"""강건성 분석: 시간 순서 방식, 핵심 모형(OLS·로짓, 랜덤포레스트, XGBoost, 앙상블)으로 표본·변수·설정을 바꿔 다시 추정한다
(docs/methodology.md 16절). 하이퍼파라미터는 각 변형마다 기본 분석과 같은 방식으로 다시 고른다.

변형
  no_stale      원문 재무 표기를 못 읽은 25건(stale_financials=1) 제외 (묶음 B, C)
  no_financial  금융업 20건 제외 (묶음 B)
  band_position 공모가 수정률 대신 밴드 내 위치 (묶음 B)
  kosdaq_only   KOSDAQ 상장만 (묶음 B)
  no_hot        공모주 과열기 2020~2021년 상장 제외(원논문의 1999~2000년 제외에 대응, 묶음 B)
  tuning200     탐색 예산 확대: 랜덤포레스트 160개 조합 전부, XGBoost 200개(묶음 B, 랜덤포레스트·XGBoost·앙상블)
  tri100        3구간 분류 경계 100%(최초 설정, 묶음 B, 3구간 과제만)

비교 기준: 표본을 줄인 변형은 평가 종목도 달라지므로, 기본 모형을 같은 평가 종목으로 다시 계산한 값(base_same)과 비교한다.
(이전의 '제도 변경 전 상장만' 변형은 2017~2023년 예측의 학습 자료가 기본 분석과 같아 기본 모형의 부분 표본 성능과
 똑같았다. 그래서 강건성에서 빼고, 기본 모형의 제도 변경 전·후 성능을 period_pre_reform·period_post_reform으로 보고한다.)

실행: python -m ipo_ml.robustness [variant ...]   (생략 시 전체)
산출물: data/processed/robustness/time_{task}_{set}_{variant}_metrics.csv 등, robustness_summary.csv
"""

from __future__ import annotations

import sys
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import r2_score, roc_auc_score

from ipo_ml.cache import PROJECT_ROOT
from ipo_ml.modeling import FEATURE_SETS, OUTPUT, load_dataset, run


ROBUSTNESS = PROJECT_ROOT / "data/processed/robustness"
CORE_MODELS = {"reg": ["ols", "rf", "xgb"], "bin": ["logit", "rf", "xgb"], "tri": ["logit", "rf", "xgb"]}
HOT_YEARS = (2020, 2021)


def _swap(features: list[str], old: str, new: str) -> list[str]:
    return [new if feature == old else feature for feature in features]


# 변형 이름 -> 설정. sets: 변수 묶음, tasks: 과제, 나머지는 modeling.run 인자
VARIANTS: dict[str, dict] = {
    "no_stale": {"sets": ["B", "C"], "tasks": ["reg", "bin"], "sample_filter": lambda d: d["stale_financials"] != 1},
    "no_financial": {"sets": ["B"], "tasks": ["reg", "bin"], "sample_filter": lambda d: d["financial"] != 1},
    "band_position": {"sets": ["B"], "tasks": ["reg", "bin"],
                      "features": lambda s: _swap(FEATURE_SETS[s], "price_revision", "band_position")},
    "kosdaq_only": {"sets": ["B"], "tasks": ["reg", "bin"], "sample_filter": lambda d: d["kosdaq"] == 1},
    "no_hot": {"sets": ["B"], "tasks": ["reg", "bin"], "sample_filter": lambda d: ~d["year"].isin(HOT_YEARS)},
    "tuning200": {"sets": ["B"], "tasks": ["reg", "bin"], "n_iter": 200, "models": {"reg": ["rf", "xgb"], "bin": ["rf", "xgb"]}},
    "tri100": {"sets": ["B"], "tasks": ["tri"], "tri_cutoff": 1.0},
}


def _metric(task: str) -> str:
    return {"reg": "r2", "bin": "auc", "tri": "balanced_accuracy"}[task]


def _score(task: str, part: pd.DataFrame) -> float:
    if task == "reg":
        return r2_score(part["y"], part["prediction"])
    if task == "bin":
        return roc_auc_score(part["y"], part["p1"]) if part["y"].nunique() > 1 else np.nan
    return np.nan


def run_variant(variant: str) -> None:
    config = VARIANTS[variant]
    for feature_set in config["sets"]:
        for task in config["tasks"]:
            started = time.time()
            models = config.get("models", {}).get(task, CORE_MODELS[task])
            features = config["features"](feature_set) if "features" in config else None
            run("time", task, feature_set, config.get("n_iter", 20), sample_filter=config.get("sample_filter"),
                features=features, models=models, tag=variant, output=ROBUSTNESS,
                **({"tri_cutoff": config["tri_cutoff"]} if "tri_cutoff" in config else {}))
            print(f"== {variant} {task} {feature_set} ({time.time() - started:.0f}초)", flush=True)


def summarize_all() -> pd.DataFrame:
    """변형별 pooled 지표 + 같은 평가 종목으로 다시 계산한 기본 모형 값(base_same) + 기본 모형의 제도 전·후 성능."""
    data = load_dataset().set_index("stock_code")
    rows = []
    for task in ("reg", "bin"):
        metric = _metric(task)
        for feature_set in ("B", "C"):
            base_predictions = pd.read_csv(OUTPUT / f"time_{task}_{feature_set}_predictions.csv", dtype={"stock_code": str})
            base_predictions = base_predictions[base_predictions["model"].isin(CORE_MODELS[task] + ["ens"])]
            for model, part in base_predictions.groupby("model"):
                rows.append({"task": task, "set": feature_set, "variant": "base", "model": model, "n": len(part),
                             metric: _score(task, part), "base_same": _score(task, part)})
                post = data.loc[part["stock_code"], "post_2023_price_limit"].to_numpy() == 1
                for name, mask in (("period_pre_reform", ~post), ("period_post_reform", post)):
                    rows.append({"task": task, "set": feature_set, "variant": name, "model": model, "n": int(mask.sum()),
                                 metric: _score(task, part[mask]), "base_same": np.nan})
            for variant, config in VARIANTS.items():
                path = ROBUSTNESS / f"time_{task}_{feature_set}_{variant}_predictions.csv"
                if feature_set not in config["sets"] or task not in config["tasks"] or not path.exists():
                    continue
                predictions = pd.read_csv(path, dtype={"stock_code": str})
                for model, part in predictions.groupby("model"):
                    same = base_predictions[(base_predictions["model"] == model)
                                            & base_predictions["stock_code"].isin(part["stock_code"])]
                    rows.append({"task": task, "set": feature_set, "variant": variant, "model": model, "n": len(part),
                                 metric: _score(task, part), "base_same": _score(task, same) if len(same) else np.nan})
    # 3구간 경계 100%: 기본(50%)과 과제 정의가 달라 같은 지표로 나란히 보고만 한다
    path = ROBUSTNESS / "time_tri_B_tri100_metrics.csv"
    if path.exists():
        base = pd.read_csv(OUTPUT / "time_tri_B_metrics.csv")
        for label, table in (("base", base), ("tri100", pd.read_csv(path))):
            for _, row in table[(table["window"] == "pooled") & table["model"].isin(CORE_MODELS["tri"] + ["ens"])].iterrows():
                rows.append({"task": "tri", "set": "B", "variant": label, "model": row["model"], "n": row["n"],
                             "balanced_accuracy": row["balanced_accuracy"], "macro_f1": row["macro_f1"]})
    summary = pd.DataFrame(rows)
    ROBUSTNESS.mkdir(parents=True, exist_ok=True)
    summary.to_csv(ROBUSTNESS / "robustness_summary.csv", index=False, encoding="utf-8-sig")
    return summary


def main(argv: list[str]) -> None:
    warnings.filterwarnings("ignore")
    for variant in argv or list(VARIANTS):
        run_variant(variant)
    summary = summarize_all()
    for (task, feature_set), part in summary.groupby(["task", "set"]):
        metric = _metric(task)
        print(f"== {task} {feature_set} ({metric}; 괄호 안 base_same)")
        table = part.pivot_table(index="variant", columns="model", values=metric).round(3)
        print(table.to_string())
        if "base_same" in part and part["base_same"].notna().any():
            print(part.pivot_table(index="variant", columns="model", values="base_same").round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1:])
