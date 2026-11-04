"""시간 순서 방식 최종 모형의 변수 중요도(docs/methodology.md 15절).

- SHAP: 예측 연도 t마다 modeling이 고른 하이퍼파라미터(_params.json)로 XGBoost를 2010~t-1년에 다시 적합하고,
  t년 종목의 SHAP 값을 XGBoost 내장 TreeSHAP(pred_contribs)으로 계산해 2017~2025년을 모은다(표본 외 설명).
  회귀는 수익률 단위, 손실 분류는 로그오즈 단위다.
- 순열 중요도: 같은 모형에서 t년 자료의 변수 하나를 뒤섞었을 때 표본 외 R²(회귀)·AUC(손실 분류) 감소, 10회 반복 평균.
  XGBoost와 랜덤포레스트 모두 계산하고 연도별 값을 종목 수로 가중 평균한다.
- 안정성: XGBoost를 시드 5개(1~5)로 다시 적합해 평균 |SHAP| 순위가 시드 42와 얼마나 같은지(스피어만 상관, 상위 10개 겹침).

실행: python -m ipo_ml.importance [task] [set]   예) python -m ipo_ml.importance reg B  (생략 시 reg·bin x B·C)
산출물: data/processed/importance/{task}_{set}_shap.csv(종목별 SHAP), _summary.csv(변수별 요약), _stability.csv,
        _shap_bar.png, _shap_beeswarm.png
"""

from __future__ import annotations

import json
import sys
import warnings

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import xgboost as xgb  # noqa: E402
from sklearn.inspection import permutation_importance  # noqa: E402

from ipo_ml.cache import PROJECT_ROOT  # noqa: E402
from ipo_ml.modeling import (  # noqa: E402
    FEATURE_SETS, FIRST_YEAR, OUTPUT, SEED, TEST_YEARS, _with_params, load_dataset, model_specs, target,
)


IMPORTANCE = PROJECT_ROOT / "data/processed/importance"
STABILITY_SEEDS = [1, 2, 3, 4, 5]
PERMUTATION_REPEATS = 10

LABELS = {
    "price_revision": "공모가 수정률", "free_float": "공모주식 비율", "lockup_ratio": "확약률", "firm_age": "업력",
    "vc_backed": "VC 더미", "high_tech": "기술업종 더미", "roa_volatility": "ROA 변동성", "oi_volatility": "영업이익 변동성",
    "waiting_days": "상장까지 기간", "kospi_return_12m": "KOSPI 12개월", "kosdaq_return_12m": "KOSDAQ 12개월",
    "market_heat": "시장 과열도", "log_demand_ratio": "기관 경쟁률(log)", "log_retail_subscription_ratio": "일반청약 경쟁률(log)",
    "institution_allocation": "기관 배정 비율", "high_price_demand": "밴드 상단 이상 신청 비율", "tradable_ratio": "유통가능 물량 비율",
    "ipo_mkt_90d": "직전 90일 IPO 수익률", "log_offer_amount": "공모 규모(log)", "kosdaq": "KOSDAQ 더미",
    "post_2023_price_limit": "가격제한 제도 더미", "log_bs_total_assets": "자산 규모(log)", "revenue_growth": "매출 성장률",
    "roa": "ROA", "operating_margin": "영업이익률", "debt_to_equity": "부채비율", "current_ratio": "유동비율",
    "loss_firm": "적자 더미", "negative_equity": "자본잠식 더미", "financial": "금융업 더미",
}


def _windows(data: pd.DataFrame):
    for year in TEST_YEARS:
        fit_mask = data["year"].between(FIRST_YEAR, year - 1)
        test_mask = data["year"] == year
        if test_mask.any():
            yield year, fit_mask, test_mask


def _shap_values(pipeline, frame: pd.DataFrame) -> np.ndarray:
    booster = pipeline.named_steps["model"].get_booster()
    matrix = xgb.DMatrix(pipeline.named_steps["prep"].transform(frame), missing=np.nan)
    return booster.predict(matrix, pred_contribs=True)[:, :-1]  # 마지막 열은 기준값(bias)


def explain(task: str, feature_set: str) -> pd.DataFrame:
    data = load_dataset()
    features = FEATURE_SETS[feature_set]
    columns = features + ["industry"]
    y_all = target(data, task)
    params = json.loads((OUTPUT / f"time_{task}_{feature_set}_params.json").read_text(encoding="utf-8"))
    specs = model_specs(task)
    scoring = "r2" if task == "reg" else "roc_auc"

    shap_rows, permutation_rows, stability = [], [], {seed: [] for seed in [SEED, *STABILITY_SEEDS]}
    for year, fit_mask, test_mask in _windows(data):
        test = data.loc[test_mask, columns]
        fitted = {}
        for name in ("xgb", "rf"):
            estimator = specs[name][0]
            fitted[name] = _with_params(name, estimator, params[f"{year}:{name}"]).fit(data.loc[fit_mask, columns], y_all[fit_mask])
            if len(set(y_all[test_mask])) < 2 and task != "reg":
                continue
            result = permutation_importance(fitted[name], test, y_all[test_mask], scoring=scoring,
                                            n_repeats=PERMUTATION_REPEATS, random_state=SEED, n_jobs=1)
            for index, feature in enumerate(features):
                permutation_rows.append({"year": year, "model": name, "feature": feature, "n": int(test_mask.sum()),
                                         "drop": result.importances_mean[index]})
        values = _shap_values(fitted["xgb"], test)
        frame = pd.DataFrame(values, columns=features)
        frame.insert(0, "year", year)
        frame.insert(0, "stock_code", data.loc[test_mask, "stock_code"].to_numpy())
        shap_rows.append(frame)
        stability[SEED].append(np.abs(values))
        for seed in STABILITY_SEEDS:
            seeded = {**params[f"{year}:xgb"], "random_state": seed}
            pipeline = _with_params("xgb", specs["xgb"][0], seeded).fit(data.loc[fit_mask, columns], y_all[fit_mask])
            stability[seed].append(np.abs(_shap_values(pipeline, test)))

    shap = pd.concat(shap_rows, ignore_index=True)
    values = data.set_index("stock_code").loc[shap["stock_code"], features].reset_index(drop=True)
    permutation = pd.DataFrame(permutation_rows)
    weighted = (permutation.assign(w=permutation["drop"] * permutation["n"])
                .groupby(["model", "feature"])[["w", "n"]].sum())
    weighted = (weighted["w"] / weighted["n"]).unstack(0)

    summary = pd.DataFrame({
        "feature": features,
        "label": [LABELS.get(feature, feature) for feature in features],
        "mean_abs_shap": [shap[feature].abs().mean() for feature in features],
        # 방향: 변수 값과 SHAP 값의 상관(+면 값이 클수록 예측 수익률·손실 확률을 올림)
        "direction_corr": [values[feature].corr(shap[feature]) for feature in features],
        "missing_share": [values[feature].isna().mean() for feature in features],
        "perm_drop_xgb": [weighted.get("xgb", pd.Series()).get(feature, np.nan) for feature in features],
        "perm_drop_rf": [weighted.get("rf", pd.Series()).get(feature, np.nan) for feature in features],
    }).sort_values("mean_abs_shap", ascending=False).reset_index(drop=True)
    summary.insert(0, "rank", range(1, len(summary) + 1))

    base = np.vstack(stability[SEED]).mean(axis=0)
    base_top = set(np.argsort(-base)[:10])
    stability_rows = []
    for seed in STABILITY_SEEDS:
        other = np.vstack(stability[seed]).mean(axis=0)
        rank_corr = pd.Series(base).rank().corr(pd.Series(other).rank())
        stability_rows.append({"seed": seed, "spearman_vs_42": rank_corr,
                               "top10_overlap": len(base_top & set(np.argsort(-other)[:10]))})

    IMPORTANCE.mkdir(parents=True, exist_ok=True)
    stem = IMPORTANCE / f"{task}_{feature_set}"
    shap.to_csv(f"{stem}_shap.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(f"{stem}_summary.csv", index=False, encoding="utf-8-sig")
    pd.DataFrame(stability_rows).to_csv(f"{stem}_stability.csv", index=False, encoding="utf-8-sig")
    _plots(shap, values, summary, stem, task, feature_set)
    return summary


def _plots(shap: pd.DataFrame, values: pd.DataFrame, summary: pd.DataFrame, stem, task: str, feature_set: str) -> None:
    plt.rcParams["font.family"] = "Malgun Gothic"  # 윈도우 한글 글꼴
    plt.rcParams["axes.unicode_minus"] = False
    unit = "첫날 수익률" if task == "reg" else "손실 로그오즈"
    order = summary["feature"].tolist()[::-1]
    labels = [LABELS.get(feature, feature) for feature in order]

    figure, axis = plt.subplots(figsize=(7, 0.32 * len(order) + 1.2))
    axis.barh(labels, [shap[feature].abs().mean() for feature in order], color="#3b6ea5")
    axis.set_xlabel(f"평균 |SHAP| ({unit})")
    axis.set_title(f"변수 중요도: XGBoost, {'회귀' if task == 'reg' else '손실 분류'}, 묶음 {feature_set}")
    figure.tight_layout()
    figure.savefig(f"{stem}_shap_bar.png", dpi=150)
    plt.close(figure)

    figure, axis = plt.subplots(figsize=(7.5, 0.36 * len(order) + 1.4))
    rng = np.random.default_rng(SEED)
    for position, feature in enumerate(order):
        x = shap[feature].to_numpy()
        raw = values[feature]
        scaled = (raw.rank(pct=True)).to_numpy()  # 변수 값 순위(0~1)로 색칠, 결측은 회색
        colors = np.where(np.isnan(scaled), 0.5, scaled)
        axis.scatter(x, position + rng.uniform(-0.3, 0.3, len(x)), c=colors, cmap="coolwarm", s=6, alpha=0.7,
                     vmin=0, vmax=1, linewidths=0)
    axis.axvline(0, color="#888888", linewidth=0.8)
    axis.set_yticks(range(len(order)))
    axis.set_yticklabels(labels)
    axis.set_xlabel(f"SHAP 값 ({unit}), 색: 변수 값 순위(파랑 낮음 → 빨강 높음)")
    axis.set_title(f"SHAP 분포: XGBoost, {'회귀' if task == 'reg' else '손실 분류'}, 묶음 {feature_set}")
    figure.tight_layout()
    figure.savefig(f"{stem}_shap_beeswarm.png", dpi=150)
    plt.close(figure)


def main(argv: list[str]) -> None:
    warnings.filterwarnings("ignore")
    jobs = [(argv[0], argv[1])] if len(argv) >= 2 else [("reg", "B"), ("reg", "C"), ("bin", "B"), ("bin", "C")]
    for task, feature_set in jobs:
        summary = explain(task, feature_set)
        print(f"== {task} {feature_set}", flush=True)
        print(summary[["rank", "label", "mean_abs_shap", "direction_corr", "perm_drop_xgb", "perm_drop_rf"]]
              .round(4).to_string(index=False), flush=True)
        stability = pd.read_csv(IMPORTANCE / f"{task}_{feature_set}_stability.csv")
        print("  안정성:", stability.round(3).to_dict("records"), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
