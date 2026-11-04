"""강건성 분석: 시간 순서 방식, 핵심 모형(OLS·로짓, 랜덤포레스트, XGBoost, 앙상블)으로 표본·변수를 바꿔 다시 추정한다
(docs/methodology.md 16절). 하이퍼파라미터는 각 변형마다 기본 분석과 같은 방식으로 다시 고른다.

변형
  no_stale      원문 재무 표기를 못 읽은 25건(stale_financials=1) 제외 (묶음 B, C)
  no_financial  금융업 20건 제외 (묶음 B)
  band_position 공모가 수정률 대신 밴드 내 위치 (묶음 B)
  pre_reform    2023-06-26 가격제한폭 확대 이전 상장만 (묶음 B, 예측 연도 2017~2023)
  kosdaq_only   KOSDAQ 상장만 (묶음 B)

실행: python -m ipo_ml.robustness   (전체 약 30분)
산출물: data/processed/robustness/time_{task}_{set}_{variant}_metrics.csv 등, robustness_summary.csv
"""

from __future__ import annotations

import sys
import time
import warnings

import pandas as pd

from ipo_ml.cache import PROJECT_ROOT
from ipo_ml.modeling import FEATURE_SETS, OUTPUT, run


ROBUSTNESS = PROJECT_ROOT / "data/processed/robustness"
CORE_MODELS = {"reg": ["ols", "rf", "xgb"], "bin": ["logit", "rf", "xgb"]}


def _swap(features: list[str], old: str, new: str) -> list[str]:
    return [new if feature == old else feature for feature in features]


VARIANTS = {
    "no_stale": (["B", "C"], lambda d: d["stale_financials"] != 1, None),
    "no_financial": (["B"], lambda d: d["financial"] != 1, None),
    "band_position": (["B"], None, lambda s: _swap(FEATURE_SETS[s], "price_revision", "band_position")),
    "pre_reform": (["B"], lambda d: d["post_2023_price_limit"] == 0, None),
    "kosdaq_only": (["B"], lambda d: d["kosdaq"] == 1, None),
}


def summarize() -> pd.DataFrame:
    rows = []
    for task, metric in (("reg", "r2"), ("bin", "auc")):
        for feature_set in ("B", "C"):
            base = pd.read_csv(OUTPUT / f"time_{task}_{feature_set}_metrics.csv")
            base = base[(base["window"] == "pooled") & base["model"].isin(CORE_MODELS[task] + ["ens"])]
            for _, row in base.iterrows():
                rows.append({"task": task, "set": feature_set, "variant": "base", "model": row["model"],
                             "n": row["n"], metric: row[metric]})
            for variant, (sets, _, _) in VARIANTS.items():
                if feature_set not in sets:
                    continue
                path = ROBUSTNESS / f"time_{task}_{feature_set}_{variant}_metrics.csv"
                if not path.exists():
                    continue
                part = pd.read_csv(path)
                for _, row in part[part["window"] == "pooled"].iterrows():
                    rows.append({"task": task, "set": feature_set, "variant": variant, "model": row["model"],
                                 "n": row["n"], metric: row[metric]})
    summary = pd.DataFrame(rows)
    summary.to_csv(ROBUSTNESS / "robustness_summary.csv", index=False, encoding="utf-8-sig")
    return summary


def main(argv: list[str]) -> None:
    warnings.filterwarnings("ignore")
    for variant, (sets, sample_filter, features) in VARIANTS.items():
        for feature_set in sets:
            for task in ("reg", "bin"):
                started = time.time()
                run("time", task, feature_set, 20, sample_filter=sample_filter,
                    features=features(feature_set) if features else None, models=CORE_MODELS[task],
                    tag=variant, output=ROBUSTNESS)
                print(f"== {variant} {task} {feature_set} ({time.time() - started:.0f}초)", flush=True)
    summary = summarize()
    for (task, feature_set), part in summary.groupby(["task", "set"]):
        metric = "r2" if task == "reg" else "auc"
        print(f"== {task} {feature_set} ({metric})")
        print(part.pivot_table(index="variant", columns="model", values=metric).round(3).to_string())


if __name__ == "__main__":
    main(sys.argv[1:])
