# 한국 IPO 첫날 수익률 ML 복제연구

Colak, Fu, Hasan (2025), "Predicting IPO first-day returns: Evidence from machine learning analyses"의 예측 방법을 KOSPI·KOSDAQ 신규상장에 적용한다.

## 연구 범위

- 표본 기간: 2010~2025년
- 시장: KOSPI, KOSDAQ
- 표본: KIND 신규상장기업현황의 `신규상장` 중 증권구분 `주권`이고 국적이 대한민국인 기업
- 제외: 코넥스, 이전상장·재상장, 리츠·선박투자회사·인프라펀드·투자회사 등 펀드형 증권, DR·외국주권 등 외국기업, SPAC, 부동산 업종·부동산신탁 기업(에스케이디앤디·자이에스앤디·한국자산신탁), 공모 없는 상장(공모가 0 또는 없음: 지주회사 전환 등)
- 결측 제거: 수요예측 참여내역·요약재무·첫날 수익률 중 하나라도 없으면 모형 표본에서 뺀다(`data/interim/ipo_sample_dropped.csv`에 사유 기록)
- SPAC 판정: 이름에 `스팩`·`기업인수목적`이 있거나, 금융 업종이면서 이름이 `N호`로 끝나는 경우(`엔에이치스펙5호`, `골든브릿지이안5호` 등)
- 데이터 원천: KIND(상장 목록·상장일 주가), OpenDART API(투자설명서·실적보고서 원문), 38커뮤니케이션(교차 확인용). pykrx는 1.2.9부터 KRX 로그인이 필요해 쓰지 않는다
- 제도 구간: 2023-06-26부터 상장일 가격제한폭 60~400% 적용. 모형에 제도 변경 더미 변수를 넣는다
- 목표변수: 첫날 수익률 = 상장일 종가 / 확정 공모가 - 1 (KIND 공모가 대비 주가정보). 액면분할 등으로 주가가 조정된 종목은 KIND 등락률(소수 1자리)을 쓴다. 연속값을 저장하고, 분류용 구간 라벨은 모형 단계에서 정한다

## 원논문에서 확인한 기준

- IPO 원자료는 1985~2016년 4,980건이다. 재무자료 확보를 위해 IPO 전 최소 1년의 Compustat 자료가 필요하며, 예측 분석은 2000~2016년을 대상으로 한다.
- 예측변수는 선행 연구에 기반한 16개 established 변수와 847개 accounting 변수로 구성된다.
- 논문은 6개 머신러닝 알고리즘을 비교하며 XGBoost가 가장 효과적이라고 보고한다. 방법 절에는 OLS/GLM 기준모형도 등장하므로, 연구 개요의 7개 모델은 기준모형을 포함한 수일 수 있다. 나머지 알고리즘 이름과 정확한 비교표는 원문 확인 전까지 임의로 채우지 않는다.
- 예측은 rolling-window 방식이다. 분류 성능은 AUC, 회귀 성능은 R-squared를 주요 지표로 사용한다.

## 데이터 수집 규칙

- 모든 HTTP 요청은 `ipo_ml.cache.CachedHttpClient`를 사용한다. `data/raw/{source}/`의 캐시를 먼저 확인하며, 캐시가 있으면 다시 요청하지 않는다. 다시 받아야 하면 `refresh=True`를 쓴다.
- 네트워크 오류와 408·425·429·5xx 응답은 캐시하지 않는다. 404 같은 확정 실패는 캐시한다.
- OpenDART는 `ipo_ml.dart_api.dart_request`로 요청한다. HTTP 200 본문의 status를 검사해 013(데이터 없음)·014(파일 없음)는 오류로 캐시하고, 키 오류·요청 한도 초과(020)·점검(800) 등은 캐시하지 않는다.
- 인증키 쿼리 파라미터(`crtfc_key` 등)는 캐시 키·메타데이터·로그에서 제외한다. 메타데이터에는 키를 뺀 URL과 메서드를 기록한다.
- 캐시 미스 요청은 최소 1초 간격으로 실행한다. 기본 요청·캐시 로그는 `data/logs/http_requests.jsonl`에 기록한다.
- 출처에서 값을 찾지 못하면 `ipo_ml.missing.missing_value`를 사용해 NaN과 사유 로그를 남긴다. 값 추정이나 생성은 하지 않는다.
- KIND·38커뮤니케이션 HTML은 선언된 인코딩에 따라 디코딩하고, 파서 테스트는 저장된 샘플만 사용한다.
- API 키는 환경변수로 관리하고 `.env` 파일은 저장소에 추가하지 않는다.

## 현재 구현

- `ipo_ml/cache.py`: 캐시 우선 HTTP 요청, 폼 POST 인코딩, 요청 간격, 확정 실패만 캐시, 본문 오류 검사 훅, 강제 재요청, 인증키를 제외한 캐시 키·요청 로그
- `ipo_ml/dart_api.py`: OpenDART 요청(`.env`의 `DART_API_KEY` 사용)과 응답 본문 status 판별
- `ipo_ml/html_tables.py`: HTML 인코딩 디코딩과 표 레이블·값 추출
- `ipo_ml/missing.py`: NaN 반환 및 결측 사유 로그
- `ipo_ml/price_limits.py`: 2023-06-26 가격제한제도 구간 분류
- `ipo_ml/dart_documents.py`: OpenDART 원문(`document.xml`) 디코딩(선언과 다른 cp949 대응), 정정 전·후 대조 블록 제거, 병합 셀을 펼친 표 파싱, 최종 투자설명서의 수요예측 참여내역·요약재무정보 추출. 샘플은 `data/raw/sample/dart_document_{접수번호}.zip`(2010·2011·2013·2018·2024년 최종 [기재정정]투자설명서)
- `ipo_ml/kind_listings.py`: KIND 신규상장기업현황을 연도별·페이지별로 받아 전체 건수와 대조하고, 제외 사유를 붙여 `data/interim/kind_listings.csv`(전체)와 `data/interim/ipo_universe.csv`(표본)를 만든다. 실행: `python -m ipo_ml.kind_listings 2010 2025`
- `ipo_ml/dart_filings.py`: 유니버스 종목별로 corp_code를 찾고, 상장 전 마지막 [기재정정]투자설명서와 증권발행실적보고서 원문을 받아 수요예측·요약재무를 추출한다(최종 원문이 없으면 직전 투자설명서). 산출물: `dart_filings.csv`(종목별 요약·이슈), `dart_demand_forecast.csv`, `dart_summary_financials.csv`. 실행: `python -m ipo_ml.dart_filings` (첫 실행은 요청 약 3,000건으로 1시간가량, 이후 캐시 사용)
- `ipo_ml/kind_prices.py`: KIND 공모가 대비 주가정보(상장일 시가·종가, 1개월~1년 주가)를 연도별로 받아 첫날 수익률과 2023-06-26 가격제한제도 더미를 만든다. 산출물: `kind_prices.csv`, `first_day_returns.csv`. 실행: `python -m ipo_ml.kind_prices 2010 2025`
- `ipo_ml/build_sample.py`: 유니버스·DART·수익률을 합쳐 결측을 제거한 모형 표본 `ipo_sample.csv`를 만든다. 실행: `python -m ipo_ml.build_sample`
- `ipo_ml/financials.py`: 요약재무를 표준 항목·회계연도·연간/중간으로 정리(`financials_standardized.csv`)하고 IPO당 1행 재무 변수(`ipo_financial_features.csv`)를 만든다. 실행: `python -m ipo_ml.financials`
- `ipo_ml/validate_outputs.py`: 결과를 숫자 관계로 검증해 `validation_flags.csv`에 남긴다(재무 항등식, 수요예측 수량/경쟁률 대비 공모주식수, 가격제한폭 범위, 공모가 일치, 투자설명서 접수일 <= 상장일, 종목코드 중복). 실행: `python -m ipo_ml.validate_outputs`
- `ipo_ml/price_band.py`: 정정 전 원본 증권신고서에서 최초 희망공모가 밴드를 뽑아 공모가 수정률(price revision)을 만든다(`price_band.csv`). 실행: `python -m ipo_ml.price_band`
- `ipo_ml/basic_features.py`: 수집 자료로 바로 계산하는 변수(공모주식 비율, 상장까지 기간, 밴드 내 위치, 직전 90일 IPO 평균 수익률, 기술업종 더미, ROA·영업이익 변동성)를 만든다(`ipo_basic_features.csv`). 실행: `python -m ipo_ml.basic_features`
- `ipo_ml/subscription.py`·`tradable.py`·`price_demand.py`·`vc.py`: 실적보고서·투자설명서에서 일반청약 경쟁률·기관 배정 비율, 상장일 유통가능 물량 비율, 밴드 상단 이상 신청 비율, VC 더미를 만든다(`docs/methodology.md` 4.3·4.5·5.4~5.6절).
- `ipo_ml/market_index.py`: FinanceDataReader로 KOSPI·KOSDAQ 지수를 받아 저장하고 상장 전 12개월 수익률을 만든다(`market_returns.csv`).
- `ipo_ml/ipo_history.py`: 1999~2025년 신규상장 이력(`ipo_history.csv`)과 시장 과열도(`market_heat.csv`)를 만든다.
- `ipo_ml/firm_age.py`: DART 기업개황 설립일로 업력을 만든다(`firm_age.csv`).
- `ipo_ml/modeling.py`: OLS·Elastic Net·랜덤포레스트·XGBoost·SVR·kNN·앙상블로 회귀·손실 분류·3구간 분류를 시간 순서 방식과 무작위 분할 방식으로 평가한다(pandas·scikit-learn·xgboost 필요, `docs/methodology.md` 14절).
- `ipo_ml/importance.py`: 시간 순서 방식 XGBoost의 표본 외 SHAP, 순열 중요도, 시드 안정성과 그림(`docs/methodology.md` 15절).
- `ipo_ml/robustness.py`: 표본·변수를 바꾼 5가지 변형으로 핵심 모형을 다시 추정한다(`docs/methodology.md` 16절).
- `ipo_ml/mars.py`·`ipo_ml/r/mars.R`: 원논문의 MARS를 R `earth` 패키지로 같은 분할·전처리·지표로 적합한다(R과 `install.packages("earth")` 필요, `docs/methodology.md` 14.4절).
- `ipo_ml/strategy.py`: 손실 예측으로 청약을 거를 때 피한 손실·놓친 수익·순효과(원논문 Table 8 대응, 18절). 묶음 A·P(청약 전: B − 일반청약 경쟁률)·B를 각각 `python -m ipo_ml.strategy A|P|B`로 돌린다.
- `ipo_ml/paper_figures.py`: 논문 그림(`docs/figures/`)과 표(연도별 수익률, 변수군별 SHAP 비중)를 다시 만든다(19절).
- `ipo_ml/significance.py`: 저장된 표본 외 예측값으로 모형 간·변수 묶음 간 Diebold–Mariano 검정(회귀 제곱오차, 분류 Brier)과 DeLong AUC 검정을 한다(`docs/methodology.md` 17절).
- `ipo_ml/build_dataset.py`: 모형용 파일을 종목코드로 합쳐 IPO당 1행 `ipo_dataset.csv`를 만든다(열 정의는 `docs/methodology.md` 10절). 실행: `python -m ipo_ml.build_dataset`
- `ipo_ml/lockup.py`: 최종 투자설명서의 의무보유 확약 신청내역에서 확약률(신청 기준)을 만들고 원문 비율과 대조한다(`lockup.csv`). 실행: `python -m ipo_ml.lockup`
- `notebooks/01_validate_ipo_master.ipynb`: KIND 조회를 공통 캐시 클라이언트로 연결

## 로컬 환경 준비

저장소에는 코드와 파서 테스트용 샘플(`data/raw/sample/`)만 올라간다. 아래 항목은 각자 로컬에서 준비한다.

1. **Python 3.12 가상환경**: 수집·변수 모듈과 그 테스트는 표준 라이브러리만 사용한다. 지수 다운로드(`market_index`), 모형(`modeling`)과 노트북에는 `requirements.txt`의 패키지(pandas, FinanceDataReader, scikit-learn, xgboost)가 필요하다.

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

2. **OpenDART API 키**: [opendart.fss.or.kr](https://opendart.fss.or.kr)에서 각자 발급받는다. `.env.example`을 `.env`로 복사하고 `DART_API_KEY=` 뒤에 키를 넣는다. `.env`는 `.gitignore`에 포함되어 있다. 키는 커밋하거나 채팅·이슈에 붙여넣지 않는다.

3. **원논문·참고 논문 PDF**: 저작권 문제로 저장소에 올리지 않는다(`*.pdf` 무시). 필요하면 각자 프로젝트 루트에 둔다.

4. **수집 데이터**: `data/raw/{source}/` 캐시, `data/logs/`, `data/interim/`은 git에서 제외된다. 수집 코드를 각자 실행하면 생성된다. 캐시가 다르면 결과가 달라질 수 있으므로, 공유가 필요한 산출물은 별도로 전달한다.

5. **노트북 작업 디렉터리**: 노트북은 `from ipo_ml ...`를 사용하므로 프로젝트 루트가 import 경로에 있어야 한다. VS Code에서는 설정 `jupyter.notebookFileRoot`를 `${workspaceFolder}`로 지정한다.

테스트는 프로젝트 가상환경에서 실행한다.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

수집 순서는 `kind_listings` → `dart_filings` → `kind_prices` → `build_sample` → `validate_outputs` → `financials` → `price_band` → `lockup` → `ipo_history` → `basic_features` → `subscription` → `tradable` → `price_demand` → `vc` → `market_index` → `firm_age` → `build_dataset` → `modeling` → `mars` → `robustness` → `importance` → `significance` → `strategy` → `paper_figures`이다. 현재 유니버스 970건, 결측 제거 후 모형 표본 942건이다. 변수 계산식·출처·시점 규칙·원논문과의 차이는 [docs/methodology.md](docs/methodology.md)에 정리한다(논문 방법론 작성용).

재무 변수 선택 규칙(`ipo_ml/financials.py`, 모든 값은 상장 전 마지막 투자설명서 요약재무에서 온다):
- 기준: 연간 손익이 있는 기준 중 최신 재무상태표 시점이 더 최근인 연결/별도를 쓴다(같으면 손익 연도가 최근인 기준, 그것도 같으면 연결). 한 IPO 안에서는 한 기준만 쓴다(`fin_basis`).
- 분할 신설 등으로 한 회계연도가 두 기간으로 나뉘면 이어지는 두 기간(합 12개월)을 더해 연간으로 본다(`fy_combined`).
- 재무 시점 점검: `stale_financials`=1은 원문 표기를 못 읽어 최신 열이 빠진 종목이다(25건, `docs/methodology.md` 11절).
- 시점 값(자산·부채·자본, 접두어 `bs_`): 투자설명서의 가장 최근 시점(반기말·분기말 포함, `bs_period_end`).
- 기간 값(매출·영업이익·순이익, 접두어 `fy_`): 마지막 연간(12개월) 회계연도 t-1(`fy_year`). 반기·분기 실적은 기간 길이가 회사마다 달라 쓰지 않는다.
- 성장률은 연간끼리(t-1 / t-2), ROA는 같은 연도끼리(t-1 순이익 / t-1 연말 자산), 부채비율은 최신 시점(자본이 음수면 결측, `negative_equity`=1).
- 연도 없이 기수만 있는 문서는 투자설명서 제출일로 연도를 정하고 `year_inferred`=1로 표시한다(연도가 있는 문서로 검증한 정확도 98.7%).
- 투자설명서 제출일보다 뒤에 끝나는 기간으로 파싱되면 오류로 보고 버린다.

요약재무(`dart_summary_financials.csv`)를 표준화할 때 지켜야 할 점:
- 같은 공시·기준·기간·항목이 여러 표에 있으면 `table_index`가 가장 작은 본 표를 쓴다. 뒤의 표는 K-GAAP 비교표, 회계기준 전환 조정표, 피합병법인 표 등이다.
- 단위가 원문에 없는 종목(15개)은 값이 NaN이고 `raw`만 있다. 공모금액 등과 규모를 비교해 단위를 검증한 뒤 쓴다.
- `validation_flags.csv`의 재무 항등식 플래그(15개 종목)는 원문 숫자 오타라 해당 기간 값은 결측으로 본다. 원논문의 정확한 알고리즘 목록·기준모형·변수 정의를 확인한 뒤 한국 표본용 스키마와 실험 절차를 확정한다.