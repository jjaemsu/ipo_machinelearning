"""논문 그림·표(재현용). 실행: python -m ipo_ml.paper_figures

그림(docs/figures/)
  fig1_sample.png        연도별 표본 수와 평균 첫날 수익률
  fig2_yearly_r2.png     연도별 표본 외 R²(시간 순서, 묶음 B, OLS·XGBoost)
  fig_paper_compare.png  원논문과 모형별 표본 외 성능 비교(무작위 분할, 묶음 A·B)
                         원논문 수치: 기존(established) 변수 16개, R² = Table 5 Panel A(8쪽), AUC = Table 4 Panel B(7쪽)
  fig_shap_dependence_{task}_{set}.png  상위 변수의 SHAP 의존도(원논문 Fig. 2 대응)
표(data/processed/paper/)
  yearly_returns.csv     연도별 건수, 양·0·음 비율, 평균 수익률, 첫날 가격 상승분 합계(원논문 Table 1 대응)
  shap_group_share.csv   변수군별 평균 |SHAP| 비중(원논문의 established 60% / latent 40% 대응)
"""

from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ipo_ml.cache import PROJECT_ROOT  # noqa: E402
from ipo_ml.modeling import FEATURE_SETS, OUTPUT, load_dataset  # noqa: E402

FIGURES = PROJECT_ROOT / "docs/figures"
TABLES = PROJECT_ROOT / "data/processed/paper"
IMPORTANCE = PROJECT_ROOT / "data/processed/importance"
MODELS = [("ols", "logit", "OLS·로짓"), ("enet", "enet", "Elastic Net"), ("mars", "mars", "MARS"),
          ("svr", "svr", "SVR·SVM"), ("knn", "knn", "kNN"), ("rf", "rf", "랜덤포레스트"), ("xgb", "xgb", "XGBoost")]
PAPER_R2 = {"ols": 0.251, "enet": 0.251, "mars": 0.322, "svr": 0.363, "knn": 0.256, "rf": 0.385, "xgb": 0.804}
PAPER_AUC = {"logit": 0.650, "enet": 0.656, "mars": 0.724, "svr": 0.595, "knn": 0.611, "rf": 0.719, "xgb": 0.960}

BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
SERIES = [("원논문 (미국, 기존 변수 16개)", BLUE), ("본 연구 A (한국, 원논문 변수 12개)", ORANGE),
          ("본 연구 B (A + 한국 제도 변수 9개)", AQUA)]
TEXT, MUTED, GRID = "#2b2a28", "#52514e", "#e6e5e1"

# 정보 성격 기준 변수군(묶음 기준과 따로 보고한다. 확약률·공모가 수정률은 묶음 A에 있지만 수요예측에서 나오는 정보다)
INFO_GROUPS = {
    "공모 과정 수요 정보": ["price_revision", "lockup_ratio", "log_demand_ratio", "log_retail_subscription_ratio",
                    "high_price_demand", "institution_allocation"],
    "공급·공모 구조": ["free_float", "tradable_ratio", "log_offer_amount"],
    "기업 특성": ["firm_age", "vc_backed", "high_tech", "roa_volatility", "oi_volatility"],
    "시장 상황·타이밍": ["kospi_return_12m", "kosdaq_return_12m", "market_heat", "ipo_mkt_90d", "waiting_days"],
    "시장 구분·제도": ["kosdaq", "post_2023_price_limit"],
    "재무": ["log_bs_total_assets", "revenue_growth", "roa", "operating_margin", "debt_to_equity", "current_ratio",
           "loss_firm", "negative_equity", "financial"],
}


def _korean() -> None:
    plt.rcParams["font.family"] = "Malgun Gothic"
    plt.rcParams["axes.unicode_minus"] = False


def _style(axis) -> None:
    axis.grid(axis="y", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    for side in ("top", "right"):
        axis.spines[side].set_visible(False)
    axis.tick_params(colors=MUTED, labelsize=9)


# ---------- 원논문 비교 그림 ----------

def pooled(task: str, feature_set: str, column: str) -> dict[str, float]:
    frames = [pd.read_csv(OUTPUT / f"random_{task}_{feature_set}_metrics.csv"),
              pd.read_csv(OUTPUT / "mars" / f"random_{task}_{feature_set}_metrics.csv")]
    table = pd.concat(frames)
    table = table[table["window"] == "pooled"]
    return dict(zip(table["model"], table[column]))


def _panel(axis, values: list[dict[str, float]], keys: list[str], title: str, xmax: float) -> None:
    height = 0.26
    labels = [label for *_, label in MODELS]
    for k, ((name, color), series) in enumerate(zip(SERIES, values)):
        for i, key in enumerate(keys):
            y = i + (k - 1) * height
            value = series[key]
            axis.barh(y, value, height=height - 0.03, color=color, edgecolor="white", linewidth=0.8,
                      label=name if i == 0 else None)
            axis.text(max(value, 0) + xmax * 0.01, y, f"{value:.2f}", va="center", ha="left", fontsize=7, color=MUTED)
    axis.set_yticks(range(len(keys)), labels, fontsize=9, color=TEXT)
    axis.invert_yaxis()
    axis.set_xlim(0, xmax)
    axis.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    axis.set_title(title, loc="left", fontsize=11, color=TEXT, fontweight="bold")
    axis.grid(axis="x", color=GRID, linewidth=0.8)
    axis.set_axisbelow(True)
    for side in ("top", "right", "left"):
        axis.spines[side].set_visible(False)
    axis.spines["bottom"].set_color(GRID)
    axis.tick_params(axis="x", colors=MUTED, labelsize=8)
    axis.tick_params(axis="y", length=0)


def paper_compare(path=None) -> None:
    _korean()
    r2 = [PAPER_R2, pooled("reg", "A", "r2"), pooled("reg", "B", "r2")]
    auc = [PAPER_AUC, pooled("bin", "A", "auc"), pooled("bin", "B", "auc")]
    figure, axes = plt.subplots(1, 2, figsize=(10, 5.6), sharey=False)
    _panel(axes[0], r2, [key for key, _, _ in MODELS], "수익률 예측 (표본 외 R²)", 1.0)
    _panel(axes[1], auc, [key for _, key, _ in MODELS], "손실 여부 판별 (표본 외 AUC)", 1.08)
    axes[1].set_yticklabels([])
    handles, labels = axes[0].get_legend_handles_labels()
    figure.legend(handles, labels, loc="lower center", ncol=3, frameon=False, fontsize=9, labelcolor=TEXT)
    figure.tight_layout(rect=(0, 0.07, 1, 1))
    figure.savefig(path or FIGURES / "fig_paper_compare.png", dpi=200, facecolor="white")
    plt.close(figure)


# ---------- 표본 ----------

def yearly_returns() -> pd.DataFrame:
    """연도별 건수, 첫날 수익률 양·0·음 비율, 평균·중앙값, 첫날 가격 상승분 합계(억원, 공모금액 x 수익률의 합)."""
    data = load_dataset()
    data["value"] = data["offer_amount_thousand_won"] * 1000 * data["first_day_return"] / 1e8

    def row(year, part: pd.DataFrame) -> dict:
        r = part["first_day_return"]
        return {"year": year, "n": len(part), "positive_pct": (r > 0).mean() * 100, "zero_pct": (r == 0).mean() * 100,
                "negative_pct": (r < 0).mean() * 100, "mean_return_pct": r.mean() * 100,
                "median_return_pct": r.median() * 100, "money_left_eok": part["value"].sum()}

    rows = [row(str(year), part) for year, part in data.groupby("year")] + [row("전체", data)]
    table = pd.DataFrame(rows)
    TABLES.mkdir(parents=True, exist_ok=True)
    table.to_csv(TABLES / "yearly_returns.csv", index=False, encoding="utf-8-sig")
    return table


def sample_figure() -> None:
    _korean()
    table = yearly_returns()
    table = table[table["year"] != "전체"]
    years = table["year"].astype(int)
    figure, axes = plt.subplots(1, 2, figsize=(11, 3.9))
    axes[0].bar(years, table["n"], color=BLUE, width=0.75)
    axes[0].set_title("(a) 연도별 표본 수(건)", loc="left", fontsize=11, color=TEXT)
    axes[1].bar(years, table["mean_return_pct"], color=BLUE, width=0.75)
    axes[1].set_title("(b) 연도별 평균 첫날 수익률(%)", loc="left", fontsize=11, color=TEXT)
    for year in (2022, 2023):
        value = float(table.loc[years == year, "mean_return_pct"].iloc[0])
        axes[1].text(year, value + 1, f"{value:.0f}", ha="center", va="bottom", fontsize=9, color=TEXT)
    for axis in axes:
        _style(axis)
        axis.set_xticks(range(2010, 2026, 3))
    figure.tight_layout()
    figure.savefig(FIGURES / "fig1_sample.png", dpi=200, facecolor="white")
    plt.close(figure)


def yearly_r2_figure(feature_set: str = "B") -> None:
    _korean()
    table = pd.read_csv(OUTPUT / f"time_reg_{feature_set}_metrics.csv")
    table = table[table["window"] != "pooled"]
    figure, axis = plt.subplots(figsize=(9, 4.2))
    for model, label, color in (("ols", "OLS", ORANGE), ("xgb", "XGBoost", BLUE)):
        part = table[table["model"] == model]
        axis.plot(part["window"].astype(int), part["r2"], marker="o", markersize=7, linewidth=2, color=color, label=label)
    axis.axhline(0, color=MUTED, linewidth=1)
    axis.set_ylabel("표본 외 R²", color=TEXT)
    axis.set_xticks(range(2017, 2026))
    axis.legend(frameon=False, loc="lower left")
    _style(axis)
    figure.tight_layout()
    figure.savefig(FIGURES / "fig2_yearly_r2.png", dpi=200, facecolor="white")
    plt.close(figure)


# ---------- 변수 중요도 ----------

def _moving_average(x: np.ndarray, y: np.ndarray, share: float = 0.15) -> tuple[np.ndarray, np.ndarray]:
    """x 순으로 정렬한 뒤 점의 share만큼의 창으로 x·y를 함께 이동평균한다."""
    order = np.argsort(x)
    window = max(5, int(len(x) * share))
    kernel = np.ones(window) / window
    return np.convolve(x[order], kernel, mode="valid"), np.convolve(y[order], kernel, mode="valid")


def shap_dependence(task: str = "reg", feature_set: str = "B", top: int = 6) -> None:
    """상위 변수의 변수 값(가로) - SHAP 값(세로) 산점도와 이동평균선. 원논문 Fig. 2(GAM 평활선)에 대응한다."""
    from ipo_ml.importance import LABELS

    _korean()
    shap = pd.read_csv(IMPORTANCE / f"{task}_{feature_set}_shap.csv", dtype={"stock_code": str})
    summary = pd.read_csv(IMPORTANCE / f"{task}_{feature_set}_summary.csv")
    data = load_dataset().set_index("stock_code")
    features = summary["feature"].head(top).tolist()
    columns = 3
    rows = int(np.ceil(top / columns))
    figure, axes = plt.subplots(rows, columns, figsize=(11, 3.3 * rows))
    for axis, feature in zip(np.ravel(axes), features):
        x = data.loc[shap["stock_code"], feature].to_numpy(dtype=float)
        y = shap[feature].to_numpy(dtype=float)
        keep = ~np.isnan(x)
        axis.scatter(x[keep], y[keep], s=8, color=BLUE, alpha=0.35, linewidths=0)
        if keep.sum() > 20:
            axis.plot(*_moving_average(x[keep], y[keep]), color=ORANGE, linewidth=2)
        axis.axhline(0, color=MUTED, linewidth=0.8)
        axis.set_title(LABELS.get(feature, feature), loc="left", fontsize=10, color=TEXT)
        _style(axis)
    for axis in np.ravel(axes)[len(features):]:
        axis.set_visible(False)
    figure.supylabel("SHAP(첫날 수익률)" if task == "reg" else "SHAP(손실 로그오즈)", color=TEXT, fontsize=10)
    figure.tight_layout()
    figure.savefig(FIGURES / f"fig_shap_dependence_{task}_{feature_set}.png", dpi=200, facecolor="white")
    plt.close(figure)


def shap_group_share() -> pd.DataFrame:
    """변수군별 평균 |SHAP| 합의 비중. 묶음 기준(A / B 추가분 / C 추가분)과 정보 성격 기준을 함께 낸다."""
    a, b = set(FEATURE_SETS["A"]), set(FEATURE_SETS["B"])
    rows = []
    for task in ("reg", "bin"):
        for feature_set in ("B", "C"):
            path = IMPORTANCE / f"{task}_{feature_set}_shap.csv"
            if not path.exists():
                continue
            importance = pd.read_csv(path).drop(columns=["stock_code", "year"]).abs().mean()
            total = importance.sum()
            by_set = {"묶음 A(원논문 변수)": [f for f in importance.index if f in a],
                      "묶음 B 추가분(한국 확장)": [f for f in importance.index if f in b and f not in a],
                      "묶음 C 추가분(재무)": [f for f in importance.index if f not in b]}
            for basis, groups in (("묶음", by_set), ("정보 성격", INFO_GROUPS)):
                for group, features in groups.items():
                    features = [f for f in features if f in importance.index]
                    if features:
                        rows.append({"task": task, "set": feature_set, "basis": basis, "group": group,
                                     "share": importance[features].sum() / total, "n_features": len(features)})
    table = pd.DataFrame(rows)
    TABLES.mkdir(parents=True, exist_ok=True)
    table.to_csv(TABLES / "shap_group_share.csv", index=False, encoding="utf-8-sig")
    return table


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    sample_figure()
    yearly_r2_figure()
    paper_compare()
    for task in ("reg", "bin"):
        shap_dependence(task, "B")
    print(yearly_returns().round(2).to_string(index=False))
    print(shap_group_share().round(3).to_string(index=False))


if __name__ == "__main__":
    main()
