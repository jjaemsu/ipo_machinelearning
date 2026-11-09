"""IPO 첫날 수익률 예측 모형을 학습·평가한다(방법론은 docs/methodology.md 14절).

이 모듈은 pandas·numpy·scikit-learn·xgboost가 필요하다(수집 모듈과 달리 표준 라이브러리만으로 만들지 않는다).

과제(task)
  reg  회귀: first_day_return
  bin  분류: 손실(첫날 수익률 <= 0) = 1, 나머지 = 0
  tri  분류: 0 = 0% 이하, 1 = 0% 초과~50% 이하, 2 = 50% 초과
변수 묶음(feature set): A(원논문 established 한국판 12), B(A + 한국 확장 9), C(B + 재무 9)
  보조: K(한국 공모 제도 변수 8: 수요예측·청약·배정·확약·유통·가격제한), K2(K + 최소 통제 4), K3(확약률·기관 경쟁률·일반청약 경쟁률 3개)
        P(청약 전 묶음 = B - 일반청약 경쟁률 20개: 청약 여부를 정할 때 알 수 있는 정보만, 투자 전략 평가용)

평가 방식(scheme)
  time    시간 순서(기본): 예측 연도 t(2017~2025)마다 학습 = 2010~t-3년, 검증 = t-2~t-1년, 예측 = t년.
          하이퍼파라미터는 학습 구간으로 적합하고 검증 구간 성능으로 고른 뒤, 학습+검증 구간으로 다시 적합해 t년을 예측한다.
  random  원논문 주요 표 방식(비교용): 수익률 층(0% 이하 / 0~100% / 100% 초과, STRATA_BINS)으로 층화한 무작위 80/20 분할, 학습 80%에서 5겹 교차검증으로
          하이퍼파라미터 선택. 연도를 섞으므로 미래 IPO로 과거를 예측하는 정보 누수가 있다(한계로 명시).

전처리(비트리 모형: OLS·로짓, Elastic Net, SVR·SVC, kNN): 학습 데이터에서만 기준을 정한다.
  결측 = 같은 KIND 업종(학습 데이터 5건 이상) 중앙값, 없으면 전체 중앙값 -> 1/99% 윈저라이즈(0/1 더미 제외) -> 표준화.
트리 모형(랜덤포레스트, XGBoost)은 결측·원값을 그대로 쓴다. 앙상블 = 랜덤포레스트와 XGBoost 예측(확률)의 평균.
분류 모형에는 클래스 가중치를 주지 않는다. 손실 분류의 판정 기준값은 검증 자료에서 균형 정확도를 최대로 하는 값으로 정한다.

실행: python -m ipo_ml.modeling [scheme] [task] [set] [n_iter]   예) python -m ipo_ml.modeling time reg A 20
      인자를 생략하면 두 방식 x 세 과제 x 세 묶음을 모두 돌린다.
산출물: data/processed/models/{scheme}_{task}_{set}_metrics.csv, _predictions.csv, _insample.csv, _params.json
"""

from __future__ import annotations

import json
import sys
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin, clone
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import ElasticNet, LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score, balanced_accuracy_score, f1_score, log_loss, mean_absolute_error, mean_squared_error, r2_score, roc_auc_score,
)
from sklearn.model_selection import KFold, ParameterSampler, StratifiedKFold, train_test_split
from sklearn.neighbors import KNeighborsClassifier, KNeighborsRegressor
from sklearn.pipeline import Pipeline
from sklearn.svm import SVC, SVR
from xgboost import XGBClassifier, XGBRegressor

from ipo_ml.cache import PROJECT_ROOT


DATASET = PROJECT_ROOT / "data/interim/ipo_dataset.csv"
OUTPUT = PROJECT_ROOT / "data/processed/models"
SEED = 42
FIRST_YEAR = 2010
TEST_YEARS = range(2017, 2026)
VALIDATION_YEARS = 2
# 3구간 분류의 중간 경계(50%). 100% 기준은 초기 학습기간에 100% 초과가 32건뿐이고 2023-06-26 전후로 의미가 달라 바꿨다
TRI_CUTOFF = 0.5
# 무작위 분할 층화 경계(첫 1차 실행과 같은 분할을 유지하려고 고정)
STRATA_BINS = (0.0, 1.0)

FEATURE_SETS: dict[str, list[str]] = {}
FEATURE_SETS["A"] = [
    "price_revision", "free_float", "lockup_ratio", "firm_age", "vc_backed", "high_tech",
    "roa_volatility", "oi_volatility", "waiting_days", "kospi_return_12m", "kosdaq_return_12m", "market_heat",
]
FEATURE_SETS["B"] = FEATURE_SETS["A"] + [
    "log_demand_ratio", "log_retail_subscription_ratio", "institution_allocation", "high_price_demand",
    "tradable_ratio", "ipo_mkt_90d", "log_offer_amount", "kosdaq", "post_2023_price_limit",
]
FEATURE_SETS["C"] = FEATURE_SETS["B"] + [
    "log_bs_total_assets", "revenue_growth", "roa", "operating_margin", "debt_to_equity", "current_ratio",
    "loss_firm", "negative_equity", "financial",
]
# 한국 공모 제도에서 나오는 변수만(수요예측 결과로 정한 공모가, 경쟁률, 배정, 확약, 유통, 가격제한 제도)
FEATURE_SETS["K"] = [
    "price_revision", "lockup_ratio", "log_demand_ratio", "log_retail_subscription_ratio", "institution_allocation",
    "high_price_demand", "tradable_ratio", "post_2023_price_limit",
]
FEATURE_SETS["K2"] = FEATURE_SETS["K"] + ["log_offer_amount", "kosdaq", "ipo_mkt_90d", "firm_age"]
FEATURE_SETS["K3"] = ["lockup_ratio", "log_demand_ratio", "log_retail_subscription_ratio"]
# 청약 전 묶음: 일반청약 경쟁률은 청약 마감 후에야 알 수 있으므로, 청약 여부를 정하는 시점의 정보만 쓰는 묶음(투자 전략 평가용)
FEATURE_SETS["P"] = [f for f in FEATURE_SETS["B"] if f != "log_retail_subscription_ratio"]
TREE_MODELS = {"rf", "xgb"}


def load_dataset() -> pd.DataFrame:
    data = pd.read_csv(DATASET, dtype={"stock_code": str})
    data["year"] = data["listing_date"].str[:4].astype(int)
    data["industry"] = data["industry"].fillna("미상")
    return data


def target(data: pd.DataFrame, task: str, tri_cutoff: float = TRI_CUTOFF) -> pd.Series:
    returns = data["first_day_return"]
    if task == "reg":
        return returns
    if task == "bin":
        return (returns <= 0).astype(int)
    if task == "tri":
        return pd.Series(np.select([returns <= 0, returns <= tri_cutoff], [0, 1], default=2), index=data.index)
    raise ValueError(task)


def strata(data: pd.DataFrame) -> pd.Series:
    """무작위 분할의 층화 기준(과제와 무관하게 고정해 모든 과제가 같은 80/20 분할을 쓴다)."""
    returns = data["first_day_return"]
    low, high = STRATA_BINS
    return pd.Series(np.select([returns <= low, returns <= high], [0, 1], default=2), index=data.index)


class LinearPrep(BaseEstimator, TransformerMixin):
    """비트리 모형용 전처리. 입력은 설명변수 + 'industry' 열. 기준은 fit 데이터(학습 데이터)에서만 정한다."""

    def __init__(self, min_industry: int = 5, lower: float = 0.01, upper: float = 0.99):
        self.min_industry = min_industry
        self.lower = lower
        self.upper = upper

    def fit(self, frame: pd.DataFrame, y=None):
        features = frame.drop(columns="industry")
        self.columns_ = list(features.columns)
        self.overall_ = features.median()
        counts = frame["industry"].value_counts()
        groups = counts[counts >= self.min_industry].index
        self.industry_ = features[frame["industry"].isin(groups)].groupby(frame["industry"]).median()
        filled = self._fill(frame)
        self.low_ = filled.quantile(self.lower)
        self.high_ = filled.quantile(self.upper)
        # 0/1 더미는 자르지 않는다. 1의 비율이 1%보다 작으면 99% 분위수가 0이 되어 더미 전체가 0으로 지워진다
        self.binary_ = [column for column in self.columns_ if set(features[column].dropna().unique()) <= {0, 1}]
        self.low_[self.binary_] = -np.inf
        self.high_[self.binary_] = np.inf
        clipped = filled.clip(self.low_, self.high_, axis=1)
        self.mean_ = clipped.mean()
        self.std_ = clipped.std(ddof=0).replace(0, 1.0)
        return self

    def _fill(self, frame: pd.DataFrame) -> pd.DataFrame:
        features = frame[self.columns_].copy()
        industry_values = self.industry_.reindex(frame["industry"]).set_axis(frame.index)
        features = features.fillna(industry_values)
        return features.fillna(self.overall_).fillna(0.0)

    def transform(self, frame: pd.DataFrame) -> np.ndarray:
        clipped = self._fill(frame).clip(self.low_, self.high_, axis=1)
        return ((clipped - self.mean_) / self.std_).to_numpy(dtype=float)


class DropIndustry(BaseEstimator, TransformerMixin):
    """트리 모형용: industry 열만 빼고 원값(결측 포함) 그대로."""

    def fit(self, frame: pd.DataFrame, y=None):
        return self

    def transform(self, frame: pd.DataFrame) -> np.ndarray:
        return frame.drop(columns="industry").to_numpy(dtype=float)


def _logspace(low: float, high: float, n: int = 12) -> list[float]:
    return list(np.logspace(low, high, n))


def model_specs(task: str) -> dict[str, tuple[object, dict[str, list]]]:
    """모형 이름 -> (추정기, 무작위 탐색 공간). 앙상블은 rf·xgb 결과로 따로 만든다."""
    xgb_space = {
        "n_estimators": [100, 200, 300, 500], "max_depth": [2, 3, 4, 5, 6],
        "learning_rate": [0.01, 0.03, 0.05, 0.1], "subsample": [0.6, 0.8, 1.0],
        "colsample_bytree": [0.5, 0.7, 1.0], "min_child_weight": [1, 3, 5, 10], "reg_lambda": [0.1, 1.0, 10.0],
    }
    rf_space = {
        "n_estimators": [300, 500], "max_depth": [None, 3, 5, 8, 12], "min_samples_leaf": [1, 3, 5, 10],
        "max_features": ["sqrt", 0.3, 0.5, 1.0],
    }
    knn_space = {"n_neighbors": [5, 10, 15, 20, 30, 50], "weights": ["uniform", "distance"]}
    if task == "reg":
        return {
            "ols": (LinearRegression(), {}),
            "enet": (ElasticNet(max_iter=20000, random_state=SEED),
                     {"alpha": _logspace(-4, 1), "l1_ratio": [0.1, 0.3, 0.5, 0.7, 0.9, 1.0]}),
            "rf": (RandomForestRegressor(random_state=SEED, n_jobs=-1), rf_space),
            "xgb": (XGBRegressor(random_state=SEED, n_jobs=8, tree_method="hist"), xgb_space),
            "svr": (SVR(), {"C": _logspace(-2, 2), "gamma": ["scale", *_logspace(-3, 0, 6)],
                            "epsilon": [0.01, 0.05, 0.1, 0.2]}),
            "knn": (KNeighborsRegressor(), knn_space),
        }
    logit_base = {"max_iter": 5000}
    return {
        "logit": (LogisticRegression(C=1e6, **logit_base), {}),
        "enet": (LogisticRegression(solver="saga", l1_ratio=0.5, **logit_base, random_state=SEED),
                 {"C": _logspace(-3, 2), "l1_ratio": [0.1, 0.3, 0.5, 0.7, 0.9, 1.0]}),
        # 클래스 가중치는 어느 모형에도 주지 않는다(확률 척도를 모형 간에 맞춰 Brier 기반 DM 검정·앙상블 평균이 공정하도록)
        "rf": (RandomForestClassifier(random_state=SEED, n_jobs=-1), rf_space),
        "xgb": (XGBClassifier(random_state=SEED, n_jobs=8, tree_method="hist"), xgb_space),
        "svr": (SVC(probability=True, random_state=SEED),
                {"C": _logspace(-2, 2), "gamma": ["scale", *_logspace(-3, 0, 6)]}),
        "knn": (KNeighborsClassifier(), knn_space),
    }


def make_pipeline(name: str, estimator) -> Pipeline:
    prep = DropIndustry() if name in TREE_MODELS else LinearPrep()
    return Pipeline([("prep", prep), ("model", clone(estimator))])


def _predict(pipeline: Pipeline, frame: pd.DataFrame, task: str) -> np.ndarray:
    if task == "reg":
        return pipeline.predict(frame)
    return pipeline.predict_proba(frame)


def score(y: np.ndarray, prediction: np.ndarray, task: str) -> float:
    """하이퍼파라미터 선택 기준(클수록 좋음): 회귀 -MSE, 손실 분류 AUC, 3구간 -로그손실."""
    if task == "reg":
        return -mean_squared_error(y, prediction)
    if task == "bin":
        return roc_auc_score(y, prediction[:, 1]) if len(set(y)) > 1 else np.nan
    return -log_loss(y, prediction, labels=[0, 1, 2])


def _confusion(y: np.ndarray, labels: np.ndarray, suffix: str) -> dict[str, float]:
    """손실(1)을 양성으로 본 혼동행렬과 정밀도·재현율·F1·균형 정확도."""
    tp = int(((labels == 1) & (y == 1)).sum())
    fp = int(((labels == 1) & (y == 0)).sum())
    fn = int(((labels == 0) & (y == 1)).sum())
    tn = int(((labels == 0) & (y == 0)).sum())
    return {f"tp{suffix}": tp, f"fp{suffix}": fp, f"fn{suffix}": fn, f"tn{suffix}": tn,
            f"accuracy{suffix}": accuracy_score(y, labels), f"balanced_accuracy{suffix}": balanced_accuracy_score(y, labels),
            f"precision{suffix}": tp / (tp + fp) if tp + fp else np.nan, f"recall{suffix}": tp / (tp + fn) if tp + fn else np.nan,
            f"f1_loss{suffix}": f1_score(y, labels, zero_division=0)}


def metrics(y: np.ndarray, prediction: np.ndarray, task: str, train_mean: float | None = None,
            threshold: np.ndarray | float | None = None) -> dict[str, float]:
    """threshold(손실 분류): 검증 구간에서 정한 손실 판정 기준값. 주면 그 기준의 혼동행렬 지표(접미사 _t)를 더한다."""
    if task == "reg":
        result = {
            "r2": r2_score(y, prediction),
            "rmse": float(np.sqrt(mean_squared_error(y, prediction))),
            "mae": mean_absolute_error(y, prediction),
        }
        if train_mean is not None:  # 학습 평균을 예측값으로 쓰는 기준 대비 R2(Campbell and Thompson 2008)
            result["r2_vs_train_mean"] = 1 - np.sum((y - prediction) ** 2) / np.sum((y - train_mean) ** 2)
        return result
    labels = prediction.argmax(axis=1)
    if task == "bin":
        result = {"auc": roc_auc_score(y, prediction[:, 1]) if len(set(y)) > 1 else np.nan,
                  "brier": float(np.mean((y - prediction[:, 1]) ** 2)), **_confusion(y, labels, "")}
        if threshold is not None:
            result.update(_confusion(y, (prediction[:, 1] >= threshold).astype(int), "_t"))
        return result
    return {"accuracy": accuracy_score(y, labels), "balanced_accuracy": balanced_accuracy_score(y, labels), "macro_f1": f1_score(y, labels, average="macro", zero_division=0),
            "log_loss": log_loss(y, prediction, labels=[0, 1, 2])}


THRESHOLD_GRID = np.round(np.arange(0.02, 0.99, 0.01), 2)


def choose_threshold(y: np.ndarray, p_loss: np.ndarray) -> float:
    """검증 구간에서 균형 정확도(= (재현율 + 특이도) / 2, Youden J와 같은 순서)를 최대로 하는 손실 판정 기준값.
    같은 값이 여러 개면 가장 작은 기준값. 검증 구간에 한 클래스만 있으면 0.5."""
    y = np.asarray(y)
    if len(set(y)) < 2:
        return 0.5
    values = [balanced_accuracy_score(y, (p_loss >= cut).astype(int)) for cut in THRESHOLD_GRID]
    return float(THRESHOLD_GRID[int(np.argmax(values))])


def _candidates(space: dict[str, list], n_iter: int) -> list[dict]:
    if not space:
        return [{}]
    size = int(np.prod([len(values) for values in space.values()]))
    return list(ParameterSampler(space, n_iter=min(n_iter, size), random_state=SEED))


def _with_params(name: str, estimator, params: dict) -> Pipeline:
    pipeline = make_pipeline(name, estimator)
    pipeline.set_params(**{f"model__{key}": value for key, value in params.items()})
    return pipeline


def tune_holdout(name, estimator, space, train, y_train, valid, y_valid, task, n_iter) -> tuple[dict, np.ndarray | None]:
    """(고른 조합, 그 조합의 검증 구간 예측). 검증 예측은 손실 판정 기준값을 정하는 데 쓴다."""
    best, best_params, best_prediction = -np.inf, {}, None
    for params in _candidates(space, n_iter):
        pipeline = _with_params(name, estimator, params).fit(train, y_train)
        prediction = _predict(pipeline, valid, task)
        value = score(y_valid, prediction, task)
        if np.isfinite(value) and value > best:
            best, best_params, best_prediction = value, params, prediction
    return best_params, best_prediction


def tune_cv(name, estimator, space, train, y_train, task, n_iter) -> tuple[dict, np.ndarray | None]:
    """(고른 조합, 그 조합의 5겹 교차검증 표본 외(out-of-fold) 예측)."""
    folds = list((KFold(5, shuffle=True, random_state=SEED) if task == "reg"
                  else StratifiedKFold(5, shuffle=True, random_state=SEED)).split(train, y_train))
    best, best_params, best_prediction = -np.inf, {}, None
    for params in _candidates(space, n_iter):
        values, out_of_fold = [], None
        for fit_index, valid_index in folds:
            pipeline = _with_params(name, estimator, params).fit(train.iloc[fit_index], y_train.iloc[fit_index])
            prediction = _predict(pipeline, train.iloc[valid_index], task)
            if out_of_fold is None:
                out_of_fold = np.zeros((len(train),) + prediction.shape[1:])
            out_of_fold[valid_index] = prediction
            values.append(score(y_train.iloc[valid_index].to_numpy(), prediction, task))
        value = float(np.nanmean(values))
        if value > best:
            best, best_params, best_prediction = value, params, out_of_fold
    return best_params, best_prediction


def time_masks(years: pd.Series, test_year: int) -> tuple[pd.Series, pd.Series]:
    """시간 순서 창: 검증은 예측 연도 이전에 표본이 있는 가장 최근 VALIDATION_YEARS개 연도, 학습은 그 이전 전부.
    전체 표본에서는 t-2~t-1 검증, 2010~t-3 학습과 같고, 특정 연도를 뺀 표본에서는 빈 연도를 건너뛴다."""
    prior = sorted(year for year in years.unique() if FIRST_YEAR <= year < test_year)
    valid_years = prior[-VALIDATION_YEARS:]
    valid_mask = years.isin(valid_years)
    train_mask = years.between(FIRST_YEAR, min(valid_years) - 1)
    return train_mask, valid_mask


def run(scheme: str, task: str, feature_set: str, n_iter: int = 20, *, sample_filter=None,
        features: list[str] | None = None, models: list[str] | None = None, tag: str = "",
        output=None, tri_cutoff: float = TRI_CUTOFF) -> pd.DataFrame:
    """sample_filter: 데이터 -> bool Series(강건성 표본), features: 변수 목록 직접 지정, models: 일부 모형만,
    tag: 산출물 이름 접미사, output: 산출 폴더(기본 data/processed/models), tri_cutoff: 3구간 분류의 중간 경계.

    산출물에 더해 _insample.csv(최종 적합 데이터에 대한 표본 내 지표, 창별과 창 평균)를 남긴다.
    손실 분류는 검증 구간(시간 순서) 또는 교차검증 표본 외 예측(무작위 분할)으로 손실 판정 기준값을 정해 예측 표의
    threshold 열에 두고, 지표에 그 기준의 혼동행렬(_t)을 더한다. 테스트 자료는 기준값 선택에 쓰지 않는다."""
    data = load_dataset()
    if sample_filter is not None:
        data = data[sample_filter(data)].reset_index(drop=True)
    columns = (features or FEATURE_SETS[feature_set]) + ["industry"]
    y_all = target(data, task, tri_cutoff)
    specs = model_specs(task)
    if models:
        specs = {name: spec for name, spec in specs.items() if name in models}
    predictions, chosen = [], {}

    if scheme == "time":
        splits = []
        for year in TEST_YEARS:
            if (data["year"] == year).any():  # 강건성 표본(예: 2020~21년 제외)에서 예측 대상이 없는 연도는 건너뛴다
                train_mask, valid_mask = time_masks(data["year"], year)
                splits.append((str(year), train_mask, valid_mask, data["year"] == year))
    elif scheme == "random":
        train_index, test_index = train_test_split(data.index, test_size=0.2, stratify=strata(data), random_state=SEED)
        splits = [("random", data.index.isin(train_index), None, data.index.isin(test_index))]
    else:
        raise ValueError(scheme)

    insample_rows = []
    for label, train_mask, valid_mask, test_mask in splits:
        test = data.loc[test_mask, columns]
        y_test = y_all[test_mask].to_numpy()
        fitted, validation, insample = {}, {}, {}
        for name, (estimator, space) in specs.items():
            if scheme == "time":
                params, validation[name] = tune_holdout(
                    name, estimator, space, data.loc[train_mask, columns], y_all[train_mask],
                    data.loc[valid_mask, columns], y_all[valid_mask].to_numpy(), task, n_iter)
                final_mask = train_mask | valid_mask
                y_validation = y_all[valid_mask].to_numpy()
            else:
                params, validation[name] = tune_cv(name, estimator, space, data.loc[train_mask, columns],
                                                   y_all[train_mask], task, n_iter)
                final_mask = train_mask
                y_validation = y_all[train_mask].to_numpy()
            pipeline = _with_params(name, estimator, params).fit(data.loc[final_mask, columns], y_all[final_mask])
            fitted[name] = _predict(pipeline, test, task)
            insample[name] = _predict(pipeline, data.loc[final_mask, columns], task)
            chosen[f"{label}:{name}"] = {key: (value.item() if hasattr(value, "item") else value)
                                        for key, value in params.items()}
        if "rf" in fitted and "xgb" in fitted:
            for store in (fitted, validation, insample):
                if store.get("rf") is not None and store.get("xgb") is not None:
                    store["ens"] = (store["rf"] + store["xgb"]) / 2
        y_final = y_all[final_mask].to_numpy()
        for name, prediction in fitted.items():
            frame = pd.DataFrame({"window": label, "model": name, "stock_code": data.loc[test_mask, "stock_code"].to_numpy(),
                                  "year": data.loc[test_mask, "year"].to_numpy(), "y": y_test,
                                  "train_mean": float(y_final.mean()) if task == "reg" else np.nan})
            if task == "reg":
                frame["prediction"] = prediction
            else:
                for k in range(prediction.shape[1]):
                    frame[f"p{k}"] = prediction[:, k]
            if task == "bin":
                found = validation.get(name)
                frame["threshold"] = 0.5 if found is None else choose_threshold(y_validation, found[:, 1])
            predictions.append(frame)
            insample_rows.append({"window": label, "model": name, "n": len(y_final),
                                  **metrics(y_final, insample[name], task)})

    predictions = pd.concat(predictions, ignore_index=True)
    result = summarize(predictions, scheme, task, feature_set)
    folder = output or OUTPUT
    folder.mkdir(parents=True, exist_ok=True)
    stem = folder / f"{scheme}_{task}_{feature_set}{'_' + tag if tag else ''}"
    result.to_csv(f"{stem}_metrics.csv", index=False, encoding="utf-8-sig")
    predictions.to_csv(f"{stem}_predictions.csv", index=False, encoding="utf-8-sig")
    insample_table(insample_rows, scheme, task, feature_set).to_csv(f"{stem}_insample.csv", index=False, encoding="utf-8-sig")
    with open(f"{stem}_params.json", "w", encoding="utf-8") as file:
        json.dump(chosen, file, ensure_ascii=False, indent=1, default=str)
    return result


def insample_table(rows: list[dict], scheme: str, task: str, feature_set: str) -> pd.DataFrame:
    """창별 표본 내 지표와, 모형별 창 평균(window = 'mean', 시간 순서 방식은 9개 연도 모형의 단순 평균)."""
    table = pd.DataFrame(rows)
    numeric = table.drop(columns=["window", "model"]).columns
    mean = table.groupby("model", sort=False)[list(numeric)].mean().reset_index().assign(window="mean")
    table = pd.concat([table, mean], ignore_index=True)
    table.insert(0, "set", feature_set)
    table.insert(0, "task", task)
    table.insert(0, "scheme", scheme)
    return table


def summarize(predictions: pd.DataFrame, scheme: str, task: str, feature_set: str) -> pd.DataFrame:
    """예측 표 -> 모형별 지표(전체 pooled, 시간 순서 방식이면 연도별도)."""
    def values(part: pd.DataFrame) -> np.ndarray:
        return part["prediction"].to_numpy() if task == "reg" else part.filter(regex=r"^p\d+$").to_numpy()

    def cut(part: pd.DataFrame):  # 손실 판정 기준값(행마다 그 창에서 정한 값)
        return part["threshold"].to_numpy() if "threshold" in part else None

    rows = []
    for name, group in predictions.groupby("model", sort=False):
        pooled = metrics(group["y"].to_numpy(), values(group), task, threshold=cut(group))
        if task == "reg":  # 기간별 학습 평균 기준 R2는 행마다 학습 평균이 다르므로 직접 계산
            pooled["r2_vs_train_mean"] = 1 - np.sum((group["y"] - group["prediction"]) ** 2) / np.sum(
                (group["y"] - group["train_mean"]) ** 2)
        rows.append({"scheme": scheme, "task": task, "set": feature_set, "model": name, "window": "pooled",
                     "n": len(group), **pooled})
        if scheme == "time":
            for year, part in group.groupby("year"):
                rows.append({"scheme": scheme, "task": task, "set": feature_set, "model": name, "window": str(year),
                             "n": len(part), **metrics(part["y"].to_numpy(), values(part), task, threshold=cut(part))})
    return pd.DataFrame(rows)


def main(argv: list[str]) -> None:
    warnings.filterwarnings("ignore")
    schemes, tasks, sets = ["time", "random"], ["reg", "bin", "tri"], ["A", "B", "C"]
    n_iter = 20
    if argv:
        schemes, tasks, sets = [argv[0]], [argv[1]], [argv[2]]
        n_iter = int(argv[3]) if len(argv) > 3 else n_iter
    for scheme in schemes:
        for task in tasks:
            for feature_set in sets:
                started = time.time()
                result = run(scheme, task, feature_set, n_iter)
                pooled = result[result["window"] == "pooled"].drop(columns=["scheme", "task", "set", "window"])
                print(f"== {scheme} {task} {feature_set} ({time.time() - started:.0f}초)", flush=True)
                print(pooled.round(4).to_string(index=False), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
