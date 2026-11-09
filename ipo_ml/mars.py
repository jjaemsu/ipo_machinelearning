"""MARS(Friedman 1991)를 R earth 패키지로 적합해 다른 모형과 같은 분할·전처리·지표로 평가한다.

파이썬 MARS 구현(py-earth)은 관리되지 않아 R을 쓴다. 분할과 전처리는 ipo_ml.modeling과 같다.
  - 분할: 시간 순서(학습 2010~t-3, 검증 t-2~t-1, 예측 t) / 무작위 80/20 + 학습 80%에서 5겹 교차검증(같은 시드).
  - 전처리: 비트리 모형과 같은 LinearPrep(업종 중앙값 대체 -> 1/99% 윈저라이즈 -> 표준화)을 적합 데이터에서만 맞춘다.
  - 탐색: 상호작용 차수 {1, 2, 3} x 가지치기 후 최대 항 수 {3, 5, 10, 15, 20, 30, 제한 없음} = 21개 조합 전부.
  - 분류: earth의 이항 GLM. 3구간은 범주별 이항 GLM 확률을 행 합 1로 정규화(one-vs-rest).

필요: R과 earth 패키지(install.packages("earth")). Rscript 위치는 환경변수 RSCRIPT, PATH, C:/Program Files/R 순으로 찾는다.
실행: python -m ipo_ml.mars [scheme] [task] [set]   (생략 시 두 방식 x 세 과제 x A·B·C)
산출물: data/processed/models/mars/{scheme}_{task}_{set}_metrics.csv, _predictions.csv, _insample.csv, _params.csv
  (손실 분류의 판정 기준값은 modeling과 같이 검증 예측으로 정한다)
"""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import KFold, StratifiedKFold, train_test_split

from ipo_ml.modeling import (
    FEATURE_SETS, FIRST_YEAR, OUTPUT, SEED, TEST_YEARS, LinearPrep, choose_threshold, insample_table, time_masks,
    load_dataset, metrics, strata, summarize, target,
)

R_SCRIPT = Path(__file__).with_name("r") / "mars.R"
MARS_OUTPUT = OUTPUT / "mars"


def find_rscript() -> str:
    candidates = [os.environ.get("RSCRIPT"), shutil.which("Rscript")]
    candidates += sorted(glob.glob("C:/Program Files/R/R-*/bin/Rscript.exe"), reverse=True)
    for candidate in candidates:
        if candidate and Path(candidate).exists():
            return candidate
    raise FileNotFoundError("Rscript를 찾지 못했다. 환경변수 RSCRIPT에 경로를 지정한다.")


def _job(name: str, fit: pd.DataFrame, y_fit: pd.Series, evaluate: pd.DataFrame, y_eval: pd.Series) -> pd.DataFrame:
    """LinearPrep을 fit 부분에서만 맞춰 fit·eval 두 부분을 변환한 긴 표."""
    prep = LinearPrep().fit(fit)
    frames = []
    for role, frame, y in (("fit", fit, y_fit), ("eval", evaluate, y_eval)):
        values = pd.DataFrame(prep.transform(frame), columns=prep.columns_)
        values.insert(0, "y", np.asarray(y))
        values.insert(0, "row", frame.index.to_numpy())
        values.insert(0, "role", role)
        values.insert(0, "job", name)
        frames.append(values)
    return pd.concat(frames, ignore_index=True)


def build_jobs(data: pd.DataFrame, y_all: pd.Series, scheme: str, task: str, columns: list[str]):
    """R에 넘길 작업 표와 창별 (최종 적합 마스크, 예측 마스크)."""
    jobs, windows = [], {}
    if scheme == "time":
        for year in TEST_YEARS:
            test = data["year"] == year
            if not test.any():
                continue
            train, valid = time_masks(data["year"], year)
            label = str(year)
            jobs.append(_job(f"tune|{label}|1", data.loc[train, columns], y_all[train],
                             data.loc[valid, columns], y_all[valid]))
            jobs.append(_job(f"final|{label}", data.loc[train | valid, columns], y_all[train | valid],
                             data.loc[test, columns], y_all[test]))
            windows[label] = (train | valid, test)
    elif scheme == "random":
        train_index, test_index = train_test_split(data.index, test_size=0.2, stratify=strata(data), random_state=SEED)
        train, test = data.index.isin(train_index), data.index.isin(test_index)
        x_train, y_train = data.loc[train, columns], y_all[train]
        folds = (KFold(5, shuffle=True, random_state=SEED) if task == "reg"
                 else StratifiedKFold(5, shuffle=True, random_state=SEED))
        for k, (fit_index, valid_index) in enumerate(folds.split(x_train, y_train), start=1):
            jobs.append(_job(f"tune|random|{k}", x_train.iloc[fit_index], y_train.iloc[fit_index],
                             x_train.iloc[valid_index], y_train.iloc[valid_index]))
        jobs.append(_job("final|random", x_train, y_train, data.loc[test, columns], y_all[test]))
        windows["random"] = (train, test)
    else:
        raise ValueError(scheme)
    return pd.concat(jobs, ignore_index=True), windows


def run(scheme: str, task: str, feature_set: str, output: Path = MARS_OUTPUT) -> pd.DataFrame:
    data = load_dataset()
    columns = FEATURE_SETS[feature_set] + ["industry"]
    y_all = target(data, task)
    jobs, windows = build_jobs(data, y_all, scheme, task, columns)

    with tempfile.TemporaryDirectory() as folder:
        # R에 한글 경로를 넘기지 않도록 작업 폴더 안의 상대 파일명만 쓴다
        jobs.to_csv(Path(folder) / "jobs.csv", index=False)
        shutil.copy(R_SCRIPT, Path(folder) / "mars.R")
        completed = subprocess.run([find_rscript(), "mars.R", "jobs.csv", "pred.csv", "params.csv", task],
                                   cwd=folder, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if completed.returncode != 0:
            raise RuntimeError(f"R 실행 실패:\n{completed.stderr}")
        raw = pd.read_csv(Path(folder) / "pred.csv", dtype={"window": str})
        params = pd.read_csv(Path(folder) / "params.csv", dtype={"window": str})

    value_columns = [column for column in raw.columns if column == "prediction" or re.fullmatch(r"p\d+", column)]
    frames, insample_rows = [], []
    for label, window in raw.groupby("window", sort=False):
        final_mask, _ = windows[label]
        test = window[window["part"] == "test"]
        rows = test["row"].to_numpy()
        frame = pd.DataFrame({"window": label, "model": "mars", "stock_code": data.loc[rows, "stock_code"].to_numpy(),
                              "year": data.loc[rows, "year"].to_numpy(), "y": y_all[rows].to_numpy(),
                              "train_mean": float(y_all[final_mask].mean()) if task == "reg" else np.nan})
        for column in value_columns:
            frame[column] = test[column].to_numpy()
        if task == "bin":  # 검증 예측으로 손실 판정 기준값(modeling.choose_threshold와 같은 규칙)
            valid = window[window["part"] == "valid"]
            frame["threshold"] = choose_threshold(y_all[valid["row"].to_numpy()].to_numpy(), valid["p1"].to_numpy())
        frames.append(frame)
        fit = window[window["part"] == "insample"]
        prediction = fit["prediction"].to_numpy() if task == "reg" else fit[value_columns].to_numpy()
        insample_rows.append({"window": label, "model": "mars", "n": len(fit),
                              **metrics(y_all[fit["row"].to_numpy()].to_numpy(), prediction, task)})
    predictions = pd.concat(frames, ignore_index=True)
    result = summarize(predictions, scheme, task, feature_set)

    output.mkdir(parents=True, exist_ok=True)
    stem = output / f"{scheme}_{task}_{feature_set}"
    result.to_csv(f"{stem}_metrics.csv", index=False, encoding="utf-8-sig")
    predictions.to_csv(f"{stem}_predictions.csv", index=False, encoding="utf-8-sig")
    insample_table(insample_rows, scheme, task, feature_set).to_csv(f"{stem}_insample.csv", index=False, encoding="utf-8-sig")
    params.to_csv(f"{stem}_params.csv", index=False, encoding="utf-8-sig")
    return result


def main(argv: list[str]) -> None:
    schemes, tasks, sets = ["time", "random"], ["reg", "bin", "tri"], ["A", "B", "C"]
    if argv:
        schemes, tasks, sets = [argv[0]], [argv[1]], [argv[2]]
    for scheme in schemes:
        for task in tasks:
            for feature_set in sets:
                started = time.time()
                result = run(scheme, task, feature_set)
                pooled = result[result["window"] == "pooled"].drop(columns=["scheme", "task", "set", "window"])
                print(f"== {scheme} {task} {feature_set} ({time.time() - started:.0f}초)", flush=True)
                print(pooled.round(4).to_string(index=False), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
