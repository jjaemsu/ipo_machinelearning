"""손실 예측 모형의 경제적 가치: 원논문 Table 8(롤링 예측으로 피한 손실·포착한 수익)의 한국판(docs/methodology.md 18절).

시간 순서 방식(2017~2025년, 602건)의 손실 분류 표본 외 예측을 쓴다. 각 IPO는 예측 시점에 학습·검증 자료만으로
만든 모형과 판정 기준값(검증 구간에서 정한 threshold)으로 '손실 예측(청약 회피)' 또는 '청약'으로 분류된다.

금액(억원) = 공모금액 × 첫날 수익률 = (상장일 종가 - 공모가) × 공모주식수. 원논문 각주 21과 같은 정의로, 공모주식 전부를
배정받아 첫날 종가에 판다고 가정한 상한값이다(한국은 개인 배정 물량이 작고 2021년부터 균등배정이 있어 실제 투자자가
얻을 수 있는 금액이 아니다).

  손실(첫날 수익률 <= 0) IPO: 총 손실, 모형이 손실로 예측해 피한 손실과 비율(원논문 Panel A)
  수익(> 0) IPO: 총 수익, 모형이 청약으로 분류해 포착한 수익과 비율(원논문 Panel B)
  원논문 방식은 '전부 청약'이 수익 100%를 포착하므로, 손실로 잘못 예측해 놓친 수익과
  순효과(피한 손실 - 놓친 수익, 전부 청약 대비)를 함께 보고한다. 종목당 평균 수익률(동일가중)도 함께 낸다.

실행: python -m ipo_ml.strategy [set]   (기본 B)
산출물: data/processed/strategy/strategy_{set}_by_year.csv, strategy_{set}_summary.csv
"""

from __future__ import annotations

import sys

import numpy as np
import pandas as pd

from ipo_ml.cache import PROJECT_ROOT
from ipo_ml.modeling import OUTPUT, load_dataset

STRATEGY = PROJECT_ROOT / "data/processed/strategy"
MODELS = ["logit", "rf", "xgb", "ens", "mars"]
EOK = 1e8  # 억원


def load(feature_set: str) -> pd.DataFrame:
    """종목 x 모형 예측 + 수익률·금액. 판정 기준: 검증 구간 기준값(threshold)과 0.5 두 가지."""
    frames = [pd.read_csv(OUTPUT / f"time_bin_{feature_set}_predictions.csv", dtype={"stock_code": str})]
    mars = OUTPUT / "mars" / f"time_bin_{feature_set}_predictions.csv"
    if mars.exists():
        frames.append(pd.read_csv(mars, dtype={"stock_code": str}))
    predictions = pd.concat(frames, ignore_index=True)
    predictions = predictions[predictions["model"].isin(MODELS)]
    data = load_dataset().set_index("stock_code")
    predictions["ret"] = data.loc[predictions["stock_code"], "first_day_return"].to_numpy()
    predictions["value"] = (data.loc[predictions["stock_code"], "offer_amount_thousand_won"].to_numpy() * 1000
                            * predictions["ret"] / EOK)
    if "threshold" not in predictions:
        predictions["threshold"] = 0.5
    return predictions


def evaluate(part: pd.DataFrame, flagged: np.ndarray) -> dict[str, float]:
    loss = (part["ret"] <= 0).to_numpy()
    value = part["value"].to_numpy()
    total_loss, total_gain = -value[loss].sum(), value[~loss].sum()
    avoided = -value[loss & flagged].sum()
    captured = value[~loss & ~flagged].sum()
    forgone = value[~loss & flagged].sum()
    subscribed = ~flagged
    return {
        "n": len(part), "n_loss": int(loss.sum()), "n_flagged": int(flagged.sum()),
        "loss_detected": int((loss & flagged).sum()), "gain_flagged": int((~loss & flagged).sum()),
        "total_loss": total_loss, "avoided_loss": avoided, "avoided_share": avoided / total_loss if total_loss else np.nan,
        "total_gain": total_gain, "captured_gain": captured, "captured_share": captured / total_gain if total_gain else np.nan,
        "forgone_gain": forgone, "net_vs_all": avoided - forgone,
        "mean_ret_all": part["ret"].mean(),
        "mean_ret_subscribed": part.loc[subscribed, "ret"].mean() if subscribed.any() else np.nan,
    }


def run(feature_set: str = "B") -> tuple[pd.DataFrame, pd.DataFrame]:
    predictions = load(feature_set)
    by_year, summary = [], []
    for rule in ("validation", "0.5"):
        for model, group in predictions.groupby("model", sort=False):
            cut = group["threshold"].to_numpy() if rule == "validation" else 0.5
            group = group.assign(flagged=group["p1"].to_numpy() >= cut)
            summary.append({"rule": rule, "model": model, "year": "total",
                            **evaluate(group, group["flagged"].to_numpy())})
            for year, part in group.groupby("year"):
                by_year.append({"rule": rule, "model": model, "year": year, **evaluate(part, part["flagged"].to_numpy())})
    by_year, summary = pd.DataFrame(by_year), pd.DataFrame(summary)
    STRATEGY.mkdir(parents=True, exist_ok=True)
    by_year.to_csv(STRATEGY / f"strategy_{feature_set}_by_year.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(STRATEGY / f"strategy_{feature_set}_summary.csv", index=False, encoding="utf-8-sig")
    return by_year, summary


def main(argv: list[str]) -> None:
    feature_set = argv[0] if argv else "B"
    _, summary = run(feature_set)
    columns = ["rule", "model", "n_flagged", "loss_detected", "n_loss", "avoided_loss", "avoided_share",
               "captured_share", "forgone_gain", "net_vs_all", "mean_ret_all", "mean_ret_subscribed"]
    print(f"== 묶음 {feature_set} (금액 억원, 2017~2025년 시간 순서 표본 외)")
    print(summary[columns].round(3).to_string(index=False))


if __name__ == "__main__":
    main(sys.argv[1:])
