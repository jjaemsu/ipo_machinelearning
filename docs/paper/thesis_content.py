"""졸업논문 본문(build_thesis.py가 읽는 내용 모듈). 수치·표는 산출물 CSV에서 직접 읽어 손으로 옮기지 않는다.

실행: python docs/paper/build_thesis.py 졸업논문_양식.docx docs/paper/thesis_content.py docs/졸업논문_IPO첫날수익률예측.docx
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT))

from ipo_ml.modeling import FEATURE_SETS, load_dataset  # noqa: E402
from ipo_ml.importance import LABELS  # noqa: E402

MODELS_DIR = PROJECT / "data/processed/models"
FIG = PROJECT / "docs/figures"

# ---------- 참고문헌(인용 순서대로 번호를 매긴다) ----------
REFERENCES = {
    "colak": "G. Colak, M. Fu, and I. Hasan. Predicting IPO first-day returns: Evidence from machine learning analyses. Journal of Banking and Finance, 178, 107500, 2025. doi: 10.1016/j.jbankfin.2025.107500",
    "rock": "K. Rock. Why new issues are underpriced. Journal of Financial Economics, 15(1-2), pp. 187-212, 1986. doi: 10.1016/0304-405X(86)90054-1",
    "bs": "L. M. Benveniste and P. A. Spindt. How investment bankers determine the offer price and allocation of new issues. Journal of Financial Economics, 24(2), pp. 343-361, 1989. doi: 10.1016/0304-405X(89)90051-2",
    "hanley": "K. W. Hanley. The underpricing of initial public offerings and the partial adjustment phenomenon. Journal of Financial Economics, 34(2), pp. 231-250, 1993. doi: 10.1016/0304-405X(93)90019-8",
    "lr2004": "T. Loughran and J. Ritter. Why has IPO underpricing changed over time? Financial Management, 33(3), pp. 5-37, 2004.",
    "ls2002": "M. Lowry and G. W. Schwert. IPO market cycles: Bubbles or sequential learning? Journal of Finance, 57(3), pp. 1171-1200, 2002. doi: 10.1111/1540-6261.00458",
    "yung": "C. Yung, G. Çolak, and W. Wang. Cycles in the IPO market. Journal of Financial Economics, 89(1), pp. 192-208, 2008. doi: 10.1016/j.jfineco.2007.06.007",
    "choi": "최연지. 머신러닝 알고리즘을 활용한 신규공모주 수익률 예측. 연세대학교 일반대학원 산업공학과 석사학위논문, 2021.",
    "bae": "배재권. 머신러닝 알고리즘 기반의 공모주 시초가격 예측모형에 관한 연구. 로고스경영연구, 21(2), pp. 249-268, 2023.",
    "zou": "H. Zou and T. Hastie. Regularization and variable selection via the elastic net. Journal of the Royal Statistical Society: Series B, 67(2), pp. 301-320, 2005. doi: 10.1111/j.1467-9868.2005.00503.x",
    "friedman": "J. H. Friedman. Multivariate adaptive regression splines. Annals of Statistics, 19(1), pp. 1-67, 1991. doi: 10.1214/aos/1176347963",
    "breiman": "L. Breiman. Random forests. Machine Learning, 45(1), pp. 5-32, 2001. doi: 10.1023/A:1010933404324",
    "chen": "T. Chen and C. Guestrin. XGBoost: A scalable tree boosting system. Proceedings of the 22nd ACM SIGKDD International Conference on Knowledge Discovery and Data Mining, pp. 785-794, 2016. doi: 10.1145/2939672.2939785",
    "lundberg": "S. M. Lundberg, G. Erion, H. Chen, A. DeGrave, J. M. Prutkin, B. Nair, R. Katz, J. Himmelfarb, N. Bansal, and S.-I. Lee. From local explanations to global understanding with explainable AI for trees. Nature Machine Intelligence, 2(1), pp. 56-67, 2020. doi: 10.1038/s42256-019-0138-9",
    "dm": "F. X. Diebold and R. S. Mariano. Comparing predictive accuracy. Journal of Business and Economic Statistics, 13(3), pp. 253-263, 1995. doi: 10.1080/07350015.1995.10524599",
    "nw": "W. K. Newey and K. D. West. A simple, positive semi-definite, heteroskedasticity and autocorrelation consistent covariance matrix. Econometrica, 55(3), pp. 703-708, 1987. doi: 10.2307/1913610",
    "hln": "D. Harvey, S. Leybourne, and P. Newbold. Testing the equality of prediction mean squared errors. International Journal of Forecasting, 13(2), pp. 281-291, 1997. doi: 10.1016/S0169-2070(96)00719-4",
    "delong": "E. R. DeLong, D. M. DeLong, and D. L. Clarke-Pearson. Comparing the areas under two or more correlated receiver operating characteristic curves: A nonparametric approach. Biometrics, 44(3), pp. 837-845, 1988. doi: 10.2307/2531595",
    "sunxu": "X. Sun and W. Xu. Fast implementation of DeLong's algorithm for comparing the areas under correlated receiver operating characteristic curves. IEEE Signal Processing Letters, 21(11), pp. 1389-1393, 2014. doi: 10.1109/LSP.2014.2337313",
    "ct": "J. Y. Campbell and S. B. Thompson. Predicting excess stock returns out of sample: Can anything beat the historical average? Review of Financial Studies, 21(4), pp. 1509-1531, 2008. doi: 10.1093/rfs/hhm055",
    "cg2001": "F. Cornelli and D. Goldreich. Bookbuilding and strategic allocation. Journal of Finance, 56(6), pp. 2337-2369, 2001. doi: 10.1111/0022-1082.00407",
    "jj2004": "T. Jenkinson and H. Jones. Bids and allocations in European IPO bookbuilding. Journal of Finance, 59(5), pp. 2309-2338, 2004. doi: 10.1111/j.1540-6261.2004.00700.x",
    "welch": "I. Welch. Sequential sales, learning, and cascades. Journal of Finance, 47(2), pp. 695-732, 1992. doi: 10.1111/j.1540-6261.1992.tb04406.x",
    "derrien": "F. Derrien. IPO pricing in \"hot\" market conditions: Who leaves money on the table? Journal of Finance, 60(1), pp. 487-521, 2005. doi: 10.1111/j.1540-6261.2005.00736.x",
    "lns2006": "A. Ljungqvist, V. Nanda, and R. Singh. Hot markets, investor sentiment, and IPO pricing. Journal of Business, 79(4), pp. 1667-1702, 2006. doi: 10.1086/503644",
    "cw2007": "T. E. Clark and K. D. West. Approximately normal tests for equal predictive accuracy in nested models. Journal of Econometrics, 138(1), pp. 291-311, 2007. doi: 10.1016/j.jeconom.2006.05.023",
    "fsc2020": "금융위원회. 기업공개(IPO)시 일반청약자의 공모주 배정기회가 확대됩니다(보도자료). 2020.11.18. https://www.fsc.go.kr/no010101/74611",
    "fsc2021": "금융위원회. 기업공개(IPO) 공모주 청약시 중복배정이 제한됩니다(보도자료). 2021.6.15. https://www.fsc.go.kr/no010101/76078",
    "fsc2023": "금융위원회. IPO시 허수성 청약을 방지하기 위해 기관투자자의 주금납입능력을 확인합니다(보도자료). 2023.4.26. https://www.fsc.go.kr/no010101/79873",
    "krx": "한국거래소. 기준가격(시장제도 안내: 신규상장종목의 기준가격과 가격제한폭). https://regulation.krx.co.kr/contents/RGL/03/03010100/RGL03010100T6.jsp (2026.11.9 접속)",
    "cm1990": "R. Carter and S. Manaster. Initial public offerings and underwriter reputation. Journal of Finance, 45(4), pp. 1045-1067, 1990. doi: 10.1111/j.1540-6261.1990.tb02426.x",
}
_order: list[str] = []


def C(*keys: str) -> str:
    """인용 번호 '[n]' 또는 '[n, m]'. 처음 인용될 때 번호가 정해진다."""
    numbers = []
    for key in keys:
        if key not in _order:
            _order.append(key)
        numbers.append(str(_order.index(key) + 1))
    return "[" + ", ".join(numbers) + "]"


def f3(value: float) -> str:
    return "—" if value is None or (isinstance(value, float) and np.isnan(value)) else f"{value:.3f}".replace("-", "−")


def fci(value: float) -> str:
    """신뢰구간 경계: 0에 아주 가까우면 부호가 보이도록 소수 넷째 자리까지."""
    return f"{value:.4f}".replace("-", "−") if abs(value) < 0.0005 else f3(value)


def f2(value: float) -> str:
    return "—" if value is None or (isinstance(value, float) and np.isnan(value)) else f"{value:.2f}".replace("-", "−")


DATA = load_dataset()
RET = DATA["first_day_return"]

TITLE_KO = "머신러닝을 활용한 한국 IPO 상장 첫날 수익률 예측: 공모 과정 수요 정보의 역할"
TITLE_EN = "Predicting First-Day IPO Returns in Korea with Machine Learning: The Role of Demand Information from the Offering Process"
KEYWORDS_KO = "IPO, 상장 첫날 수익률, 머신러닝, XGBoost, SHAP, 수요예측, 의무보유확약"
KEYWORDS_EN = "IPO, First-day return, Machine learning, XGBoost, SHAP, Bookbuilding, Lock-up commitment"
FRONT_REPLACE = {"@gmail.com": "@hufs.ac.kr"}  # 소속 이메일(저자가 Word에서 고친 값, 2026-11-09)
# 요약은 결과가 나온 뒤 results_blocks와 함께 채운다(아래 ABSTRACT_KO, ABSTRACT_EN)

BLOCKS: list[tuple] = []
add = BLOCKS.append


def intro_blocks() -> None:
    add(("h1", "1. 서론"))
    add(("h2", "1.1. 연구 배경 및 필요성"))
    add(("p", f"신규상장 주식의 상장 첫날 수익률은 공모가격이 기업가치를 얼마나 반영했는지 보여 주는 지표이며, 공모가가 낮게 정해지는 저평가(underpricing) 현상을 중심으로 오랫동안 연구되었다{C('rock', 'bs', 'hanley', 'lr2004')}. "
                f"한국 공모주 시장은 첫날 수익률의 평균과 변동성이 모두 크다. 본 연구 표본에서 2010~2025년 평균 첫날 수익률은 {RET.mean() * 100:.1f}%, 표준편차는 {RET.std() * 100:.1f}%이며, 연도별 평균은 25%에서 77%까지 움직인다. "
                f"2023년 6월 26일부터는 상장일 가격제한폭이 공모가의 60~400%로 넓어졌고{C('krx', 'bae')}, 첫날 수익률이 가질 수 있는 범위도 커졌다."))
    add(("p", f"최근 머신러닝 기법으로 IPO 첫날 수익률을 예측하려는 연구가 늘고 있다. Colak 등{C('colak')}은 미국 IPO 4,980건(1985~2016년)에 863개의 상장 전 변수를 사용하여 여섯 가지 머신러닝 기법과 OLS·로지스틱 회귀(로짓)를 비교하고, 기존 변수 16개만 쓴 모형에서도 XGBoost가 표본 외 R² 0.804, 손실 분류 AUC 0.960으로 가장 우수하다고 보고하였다. "
                f"국내에서도 최연지{C('choi')}, 배재권{C('bae')} 등이 머신러닝으로 공모주 수익률을 예측하였다. 그러나 해외 연구의 변수 체계가 제도가 다른 한국 시장에서도 같은 예측력을 갖는지, 그리고 머신러닝의 우위가 미래 정보를 차단한 표본 외 평가와 통계적 검정을 거쳐도 유지되는지는 충분히 검토되지 않았다."))
    add(("p", f"특히 한국은 미국과 달리 기관투자자 수요예측 결과(경쟁률, 신청 가격 분포, 의무보유확약)와 일반투자자 청약 경쟁률이 상장 전에 공시된다. 수요예측의 기관 주문 자료로 수요와 공모가·배정의 관계를 분석한 해외 연구도 있으나{C('cg2001', 'jj2004')}, 그 자료는 주관사가 연구 목적으로 제공한 내부 자료로서 투자자는 상장 전에 볼 수 없었다. 미국 연구가 주관사 평판이나 공모가 수정률처럼 수요를 간접적으로 반영하는 변수에 의존하는 것과 달리, 한국에서는 수요 정보가 상장 전에 모든 투자자에게 공개된다. 따라서 공개된 수요 정보가 첫날 수익률 예측에서 하는 역할을 밝히는 것은 머신러닝 예측의 실무적 가치를 판단하는 데 중요하다."))

    add(("h2", "1.2. 연구 목적 및 연구 문제"))
    add(("p", f"본 연구의 목적은 Colak 등{C('colak')}의 머신러닝 예측 체계를 2010~2025년 유가증권시장(KOSPI)·코스닥시장(KOSDAQ) 신규상장 {len(DATA)}건에 적용하여, 원논문의 변수 체계와 한국 공모 제도 정보의 예측력을 같은 평가 틀에서 비교하는 것이다. 연구 문제는 다음과 같다."))
    add(("li", "1. 원논문이 기존 연구에서 가져온 변수(established variables, 이하 기존 변수)를 한국 자료로 구성하면 첫날 수익률의 크기와 손실 여부를 어느 정도 예측할 수 있는가?"))
    add(("li", "2. 수요예측 경쟁률, 일반청약 경쟁률, 의무보유확약률처럼 한국 공모 과정에서 공시되는 수요 정보는 예측력을 얼마나 더하는가?"))
    add(("li", "3. 머신러닝 모형의 우위는 시간 순서 표본 외 평가와 모형 간 유의성 검정에서도 유지되는가?"))
    add(("li", "4. 예측에 크게 기여하는 변수는 무엇이며, 그 관계는 비선형적인가?"))
    add(("li", "5. 손실 예측 모형은 공모주 투자에서 경제적으로 의미 있는 차이를 만드는가?"))

    add(("h2", "1.3. 관련 연구"))
    add(("h3", "1.3.1. IPO 저평가 이론"))
    add(("p", f"Rock{C('rock')}은 정보가 없는 투자자가 겪는 승자의 저주(winner's curse)를 보상하기 위해 공모가가 낮게 정해진다고 설명하였다. Benveniste와 Spindt{C('bs')}는 수요예측 과정에서 기관투자자가 사적 정보를 드러내도록 유도하는 대가로 저평가가 발생한다고 보았고, Hanley{C('hanley')}는 수요가 강해 공모가가 희망가격 범위 위로 수정된 IPO일수록 첫날 수익률이 높다는 부분조정 현상을 보였다. "
                f"Lowry와 Schwert{C('ls2002')}, Yung 등{C('yung')}은 IPO 시장의 과열 주기가 첫날 수익률과 관련됨을 보였고, Loughran과 Ritter{C('lr2004')}는 미국의 저평가 수준이 시기에 따라 크게 달라졌으며, 그 변화가 기업 위험 구성의 변화보다는 발행 기업이 저평가를 받아들이는 태도와 주관사 행태의 변화로 더 잘 설명됨을 보였다."))
    add(("p", f"수요 정보를 직접 다룬 연구로, Cornelli와 Goldreich{C('cg2001')}, Jenkinson과 Jones{C('jj2004')}는 주관사의 기관 주문 자료로 수요예측 참여 기관의 신청 내용과 배정의 관계를 분석하였다. 개인투자자 수요에 대해서는, Welch{C('welch')}가 뒤의 투자자가 앞선 투자자의 청약을 보고 따라가는 정보 연쇄(information cascade)를 모형화하였고, Derrien{C('derrien')}은 개인투자자의 수요가 강할수록 공모가와 첫날 수익률이 함께 높아짐을 보였으며, Ljungqvist 등{C('lns2006')}은 과열 시장에서 낙관적 투자자의 수요가 IPO 가격 결정에 미치는 영향을 모형화하였다."))
    add(("h3", "1.3.2. 머신러닝을 이용한 IPO 수익률 예측"))
    add(("p", f"Colak 등{C('colak')}은 정보 비대칭, 신호, 부분조정, 시장 타이밍, 주관사 대리인 문제 등 선행 이론에서 나온 기존 변수 16개와 Compustat 회계 신호 847개를 결합하고, MARS, Elastic Net, 랜덤포레스트, XGBoost, 서포트 벡터 머신(SVM), kNN을 OLS·로짓과 비교하였다. "
                "주요 성능표는 층화 무작위 80/20 분할과 5-fold 교차검증으로 계산되었고, 변수 중요도에서는 공모가 수정률, 주관사 대리인 변수(Underwriter Agency Measure), 공모주식 비율이 1~3위였다. 또한 2000~2016년 롤링 예측으로 손실 IPO를 피하고 수익 IPO를 포착하는 경제적 가치를 평가하였다."))
    add(("p", f"국내 연구로 최연지{C('choi')}는 2004~2021년 KOSPI·KOSDAQ 신규상장 1,165건에 랜덤포레스트, XGBoost, 심층신경망을 적용하여 머신러닝이 OLS보다 예측 정확도가 높음을 보였다. 배재권{C('bae')}은 2019~2021년 코스닥 상장 기업을 대상으로 유통가능물량, 일반청약 경쟁률, 의무보유확약 비율이 시초가의 주요 결정 요인임을 보고하였다. 수요 정보가 중요하다는 점은 이처럼 국내 연구에서도 보고되었으므로, 본 연구의 차이는 그 정보의 기여를 비교하는 방식에 있다. 첫째, 2023년 제도 변경 이후를 포함한 최근 기간(2010~2025년)을 대상으로 한다. 둘째, 해외 연구의 변수 체계와 한국 공모 제도 변수를 같은 표본, 같은 모형에서 직접 비교한다. 셋째, 예측 연도 이전 자료로만 학습하는 시간 순서 표본 외 평가를 주된 평가로 쓴다. 넷째, 모형 간·변수 묶음 간 차이를 같은 종목의 예측 오차를 짝지어 비교하는 대응(paired) 검정으로 판단한다."))
    add(("h3", "1.3.3. 한국 공모 제도의 특징"))
    add(("p", "한국의 공모 절차는 증권신고서 제출, 희망공모가 범위(밴드) 제시, 기관투자자 대상 수요예측, 공모가 확정, 일반투자자 청약, 상장의 순서로 진행된다. 이 과정에서 수요예측 참여 기관 수와 신청 수량·경쟁률, 신청 가격의 분포, 의무보유확약(기관이 배정받은 주식을 상장 후 15일~6개월 동안 팔지 않겠다는 약속) 신청 수량, 일반청약 경쟁률, 상장 직후 매도 가능한 유통가능 물량이 최종 투자설명서와 증권발행실적보고서로 상장 전에 공시된다. 상장일 가격제한폭은 2023년 6월 26일 이전에는 첫날 수익률 기준 −37%~+160%, 이후에는 −40%~+300%이다" + C("krx", "bae", "choi") + "."))
    add(("p", f"표본 기간에는 공모 배정과 수요예측 제도도 몇 차례 바뀌었다. 2020년 11월 발표된 방안에 따라 같은 해 12월 증권신고서 제출분부터 일반청약 물량의 절반 이상을 최소 증거금 이상을 낸 청약자에게 똑같이 나누는 균등배정이 도입되었고{C('fsc2020')}, 2021년 6월 20일 이후 증권신고서 제출분부터는 여러 증권사를 통한 중복 청약의 중복 배정이 제한되었다{C('fsc2021')}. "
                f"2023년 7월부터는 수요예측 참여 기관의 주금납입능력 확인, 의무보유확약 물량의 우선배정, 수요예측 기간 연장이 적용되었다{C('fsc2023')}. 이러한 변화는 일반청약 경쟁률과 확약률의 분포와 의미를 바꿀 수 있다. 특히 확약 물량을 우선 배정하면 확약에는 배정을 더 받는다는 보상이 따른다. 본 연구는 가격제한 제도 더미 외에 이 변화들을 별도 변수로 통제하지 않았다(4.3절)."))
    add(("h3", "1.3.4. 본 연구의 위치"))
    add(("p", "본 연구는 원논문의 연구 질문과 분석 구성(손실 분류와 수익률 회귀, 일곱 가지 모형 비교, Diebold–Mariano 검정, 변수 중요도와 SHAP 의존성 그림(dependence plot), 투자 전략 시뮬레이션)을 그대로 따르되, 세 가지를 달리한다. 첫째, 원논문의 '새 변수'인 회계 신호 대신 한국 공모 과정의 수요 정보를 추가 변수로 사용한다. 둘째, 주된 평가를 미래 정보가 섞이지 않는 시간 순서 방식으로 하고, 원논문과 같은 무작위 분할은 비교용으로 함께 보고한다. 셋째, 원논문의 기관 보유 변수와 시장 과열도에 포함된 상장 후 정보를 상장 전 정보로 대체한다."))

    add(("h2", "1.4. 연구 범위 및 논문 구성"))
    add(("p", "본 연구는 2010~2025년 KOSPI·KOSDAQ 신규상장 주권을 대상으로 하며, 모든 설명변수를 상장일 이전에 접수된 공시 원문(증권신고서, 최종 투자설명서, 증권발행실적보고서)에서 직접 추출하였다. 2장에서는 자료, 변수, 모형과 평가 방법을 설명하고 예측 성능, 유의성 검정, 변수 중요도, 투자 전략, 강건성 결과를 제시한다. 3장에서는 원논문과의 차이와 결과의 의미를 논의하고, 4장에서 결론과 한계, 향후 연구 방향을 정리한다."))


def describe(columns: list[str]) -> list[list[str]]:
    rows = []
    for column in columns:
        values = DATA[column].dropna()
        label = "첫날 수익률" if column == "first_day_return" else LABELS.get(column, column)
        rows.append([label, f"{len(values)}", f3(values.mean()), f3(values.std()), f3(values.min()), f3(values.median()), f3(values.max())])
    return rows


def data_blocks() -> None:
    add(("h1", "2. 연구 방법 및 결과"))
    add(("h2", "2.1. 자료"))
    add(("h3", "2.1.1. 표본"))
    add(("p", f"한국거래소 상장공시시스템(KIND)의 신규상장기업현황에서 2010년 1월 1일부터 2025년 12월 31일까지 KOSPI·KOSDAQ에 신규상장한 주권을 모집단으로 하였다. 코넥스, 이전상장·재상장, 리츠·선박투자회사 등 펀드형 증권, 외국기업, 기업인수목적회사(SPAC), 공모 없는 상장을 제외하여 970건의 유니버스를 구성하였고, 수요예측 참여내역(21건)이나 요약재무정보(4건), 첫날 수익률(3건)이 없는 28건을 제외한 {len(DATA)}건(KOSDAQ {int(DATA['kosdaq'].sum())}건, KOSPI {int((1 - DATA['kosdaq']).sum())}건)을 최종 표본으로 하였다(표 1)."))
    add(("cap", "표 1.", "표본 구성."))
    add(("table", ["단계", "기준", "건수"], [
        ["모집단", "KIND 신규상장기업현황, 2010.1.1~2025.12.31, KOSPI·KOSDAQ 신규상장", "—"],
        ["제외", "코넥스, 이전상장·재상장, 펀드형 증권(리츠·선박투자회사·인프라펀드 등), 외국기업, SPAC, 부동산 업종, 공모 없는 상장", "—"],
        ["유니버스", "신규상장 주권, 국내 기업", "970"],
        ["결측 제외", "수요예측 참여내역 없음 21, 요약재무 없음 4, 첫날 수익률 없음 3", "−28"],
        ["최종 표본", f"KOSDAQ {int(DATA['kosdaq'].sum())}, KOSPI {int((1 - DATA['kosdaq']).sum())}", f"{len(DATA)}"],
    ], [1.3, 6.5, 1], {"left": [0, 1]}))
    add(("note", "주: SPAC은 회사명에 '스팩', '기업인수목적', 'SPAC'이 있거나 금융업이면서 이름이 'N호'로 끝나는 경우로 판정하였다."))

    yearly = pd.read_csv(PROJECT / "data/processed/paper/yearly_returns.csv", dtype={"year": str})
    loss_share = (yearly["zero_pct"] + yearly["negative_pct"])[yearly["year"] != "전체"]
    add(("p", f"표 2는 원논문 Table 1에 대응하는 연도별 분포이다. 첫날 수익률이 0% 이하인 IPO의 비율은 연도에 따라 {loss_share.min():.0f}~{loss_share.max():.0f}%이며, 평균 수익률은 2020~2021년, 2023년, 2025년에 60%를 넘는다. 첫날 가격 상승분 합계(공모금액 × 첫날 수익률)는 공모주식 전부를 공모가에 받아 첫날 종가에 팔았을 때의 금액으로, 원논문의 money left on the table에 해당한다."))
    add(("cap", "표 2.", "연도별 표본과 첫날 수익률."))
    add(("table", ["연도", "건수", "0% 초과(%)", "0% 이하(%)", "평균(%)", "중앙값(%)", "상승분 합계(억원)"],
         [[r.year, f"{r.n}", f"{r.positive_pct:.1f}", f"{r.zero_pct + r.negative_pct:.1f}", f"{r.mean_return_pct:.1f}",
           f"{r.median_return_pct:.1f}", f"{r.money_left_eok:,.0f}"] for r in yearly.itertuples()],
         [1, 0.8, 1.2, 1.2, 1, 1, 1.6], {"left": [0], "bold_rows": [len(yearly) - 1]}))
    add(("fig", str(FIG / "fig1_sample.png"), 16.0))
    add(("figcap", "그림 1.", "연도별 표본 수와 평균 첫날 수익률."))

    add(("h3", "2.1.2. 목표변수"))
    add(("p", "목표변수는 공모가 대비 상장일 종가 수익률이다."))
    add(("eq", "R = (상장일 종가 / 확정 공모가) − 1"))
    loss = int((RET <= 0).sum())
    add(("p", f"상장일 종가와 확정 공모가는 KIND 공모가 대비 주가정보에서 얻었고, 액면분할 등으로 주가가 수정된 종목은 KIND의 상장일 종가 등락률을 사용하였다. {len(DATA)}건 모두 가격제한폭 안에 있다. 평균은 {RET.mean():.3f}, 중앙값은 {RET.median():.3f}, 표준편차는 {RET.std():.3f}이다. 손실 IPO는 첫날 수익률이 0% 이하인 경우로 정의하며 {loss}건({loss / len(DATA) * 100:.1f}%)이다. 원논문은 음(−)의 수익률만 손실로 보았으나, 본 표본에서 수익률이 정확히 0인 종목은 {int((RET == 0).sum())}건뿐이라 결과에 영향이 없다."))

    add(("h3", "2.1.3. 설명변수"))
    add(("p", f"설명변수는 세 묶음으로 구성하였다(표 3). 묶음 A는 원논문의 기존 변수 16개 중 12개를 한국 자료로 구성한 것으로, 이하 원논문 변수라 부른다(원논문의 16개 전체는 기존 변수라 부른다). 나머지 4개 가운데 광고비는 투자설명서 요약재무에 나오지 않고, 주관사 평판은 Carter–Manaster{C('cm1990')} 순위 같은 공인 순위가 한국에 없어 구성하지 않았다. 소송위험(투자설명서 위험요소의 텍스트 분석)과 주관사 대리인 변수는 본 연구 범위에서 제외하였다. 원논문에서 주관사 대리인 변수의 중요도가 2위였으므로 그 영향은 3장과 4.3절에서 논의한다. 묶음 B는 A에 한국 공모 과정의 수요 정보와 통제변수를 합한 9개를 더한 것이고, 묶음 C는 B에 재무 변수 9개를 더한 것이다."))
    add(("p", "원논문과 정의가 다른 주요 변수는 다음과 같다. 첫째, 원논문의 기관 보유(Institutional Holdings)는 상장 후 첫 분기 말의 13F 기관 보유 비율로서 상장 뒤에야 알 수 있는 정보이다. 본 연구는 같은 개념(기관이 상장 후에도 주식을 보유하는가)을 상장 전에 공시되는 의무보유확약률로 측정하였다. 다만 두 변수는 성격이 다르다. 13F 보유는 배정과 거래가 끝난 뒤의 보유 결과인 반면, 확약률은 기관이 배정 우대를 기대하며 수요예측에서 제시하는 약속의 비율이어서 수요의 강도를 나타내는 성격도 있다. 이 때문에 묶음 A에도 수요예측에서 나오는 정보(확약률, 공모가 수정률)가 일부 포함된다. 둘째, 원논문의 시장 과열도는 해당 분기의 IPO 건수로 계산하여 그 종목보다 늦게 상장한 IPO까지 포함하므로, 본 연구는 상장일 직전 90일의 IPO 건수를 과거 40개 90일 구간의 평균으로 나누어 계산하였다. 셋째, ROA 변동성과 현금흐름 변동성은 요약재무가 보통 3개 연도만 제공하므로 연간 값의 표준편차로 계산하고, 영업현금흐름 대신 영업이익을 사용하였다."))
    add(("cap", "표 3.", "설명변수의 정의와 자료 출처."))
    add(("table", ["묶음", "변수", "정의", "출처"], [
        ["A", "공모가 수정률", "(확정 공모가 − 최초 밴드 중간값) / 최초 밴드 중간값", "원본 증권신고서, KIND"],
        ["A", "공모주식 비율", "공모주식수 / 상장주식수", "KIND"],
        ["A", "의무보유확약률", "확약 신청수량 / 수요예측 총 신청수량(기관 보유의 대체)", "최종 투자설명서"],
        ["A", "업력", "상장연도 − 설립연도", "DART 기업개황"],
        ["A", "VC 더미", "벤처금융 보유 주식이 있으면 1", "최종 투자설명서"],
        ["A", "기술업종 더미", f"Loughran–Ritter{C('lr2004')} 기술업종에 대응하는 KSIC 업종이면 1", "KIND 업종"],
        ["A", "ROA 변동성", "연간 순이익/총자산의 표준편차", "요약재무"],
        ["A", "영업이익 변동성", "연간 영업이익/총자산의 표준편차(현금흐름 변동성 대체)", "요약재무"],
        ["A", "상장까지 기간", "상장일 − 원본 증권신고서 접수일(일)", "DART 공시목록"],
        ["A", "KOSPI·KOSDAQ 12개월 수익률", "상장 전 거래일까지 12개월 지수 수익률(각각)", "FinanceDataReader"],
        ["A", "시장 과열도", "직전 90일 IPO 건수 / 과거 40개 구간 평균", "KIND(1999~)"],
        ["B", "기관 경쟁률(log)", "log(1 + 수요예측 경쟁률)", "최종 투자설명서"],
        ["B", "일반청약 경쟁률(log)", "log(1 + 일반청약 수량 / 최초 배정 수량)", "증권발행실적보고서"],
        ["B", "기관 배정 비율", "기관 최초 배정 수량 / 공모주식수", "증권발행실적보고서"],
        ["B", "밴드 상단 이상 신청 비율", "밴드 상단 이상(가격 미제시 포함) 신청수량 / 총 신청수량", "최종 투자설명서"],
        ["B", "유통가능 물량 비율", "상장 직후 유통가능 주식수 / 상장주식수", "최종 투자설명서"],
        ["B", "직전 90일 IPO 수익률", "상장일 직전 90일 상장 종목의 평균 첫날 수익률", "KIND"],
        ["B", "공모 규모(log)", "log(공모금액)", "KIND"],
        ["B", "KOSDAQ 더미, 가격제한 제도 더미", "KOSDAQ 상장이면 1, 2023.6.26 이후 상장이면 1", "KIND"],
        ["C", "재무 변수 9개", "자산 규모(log), 매출 성장률, ROA, 영업이익률, 부채비율, 유동비율, 적자 더미, 자본잠식 더미, 금융업 더미", "요약재무, KIND 업종"],
    ], [0.6, 2.6, 4.8, 2.0], {"left": [1, 2, 3]}))
    add(("note", "주: 묶음 A는 12개, B는 21개, C는 30개 변수이다. 최초 밴드는 수요예측 전 정정되지 않은 원본 증권신고서의 희망공모가 범위이다. 재무 변수의 연간 손익은 마지막 결산연도, 재무상태 값은 가장 최근 시점이다."))

    add(("h3", "2.1.4. 시점 규칙과 자료 검증"))
    add(("p", "모든 설명변수는 상장일 장 시작 전에 공개된 정보만 사용한다. 투자설명서는 접수일이 상장일 이전인 마지막 투자설명서를 사용하였고, 과거 IPO를 집계하는 변수는 해당 종목보다 먼저 상장한 종목만, 지수 수익률은 상장일 전 거래일 종가까지 사용하였다. 재무 변수는 최신 재무상태표 시점과 결산일이 투자설명서 제출일보다 앞서는지 전수 검사하였다. 공시 원문의 표기 오류에 대비하여 확약률은 계산값이 원문에 적힌 비율과 일치할 때, 일반청약 경쟁률은 청약금액이 청약수량 × 공모가와 일치할 때만 사용하였다. 재무 원문의 기간 표기를 해석하지 못한 25건은 재무 변수를 결측으로 두었다."))

    add(("h3", "2.1.5. 기술통계"))
    add(("p", "표 4는 목표변수와 묶음 B 변수의 기술통계이다. 공모가 수정률과 시장 과열도의 분포는 원논문(평균 0.00과 1.14, 표준편차 0.19와 0.48)과 비슷하다. 상장까지 기간은 원논문(평균 86일)보다 짧고 편차가 작은데, 증권신고서 효력 발생과 수요예측 일정이 정형화되어 있기 때문으로 보인다. 확약률은 확약 내역이 공시되기 시작한 2014년 무렵 이전에 결측이고, 유통가능 물량 비율은 표기 방식이 일정하지 않아 일부 종목에서만 추출되었다."))
    add(("cap", "표 4.", "기술통계."))
    add(("table", ["변수", "N", "평균", "표준편차", "최소", "중앙값", "최대"],
         describe(["first_day_return"] + FEATURE_SETS["B"]), [3.2, 0.8, 1, 1, 1, 1, 1], {"left": [0]}))


def method_blocks() -> None:
    add(("h2", "2.2. 예측 모형과 평가 방법"))
    add(("h3", "2.2.1. 예측 과제"))
    add(("p", "원논문과 같이 두 과제를 수행한다. 수익률의 크기를 예측하는 회귀와, 손실 IPO(R ≤ 0)를 판별하는 이진 분류이다. 보조 과제로 수익률을 0% 이하, 0% 초과~50% 이하, 50% 초과로 나누는 3구간 분류를 수행한다. 3구간의 경계는 처음에 100%로 정했으나, 초기 학습 기간(2010~2016년)에 100% 초과 사례가 32건뿐이고 2023년 가격제한폭 확대 전후로 그 의미가 달라져 50%로 바꾸었다. 100% 경계 결과는 강건성 분석에 함께 보고한다."))
    add(("h3", "2.2.2. 평가 방식"))
    add(("p", "주된 평가는 학습 기간을 해마다 늘려 가는 시간 순서 방식(expanding window)이다. 예측 연도 t = 2017, …, 2025마다 2010년부터 t−3년까지를 학습 구간, t−2~t−1년을 검증 구간으로 두고, 하이퍼파라미터 후보를 학습 구간에 적합한 뒤 검증 구간 성능으로 고른다. 고른 값으로 2010년부터 t−1년까지 전체에 다시 적합하여 t년 IPO를 예측한다(표 5). 예측 연도와 그 이후 IPO는 학습, 검증, 전처리 기준 어디에도 쓰지 않는다. 원논문의 롤링 예측은 최소 10년 학습과 5년 검증을 사용하였으나, 본 연구는 표본 기간이 16년이므로 학습 최소 5년, 검증 2년으로 줄여 9개 연도 602건의 표본 외 예측을 확보하였다."))
    add(("cap", "표 5.", "시간 순서 평가 구조."))
    add(("table", ["예측 연도 t", "학습", "검증(하이퍼파라미터 선택)", "최종 적합"], [
        ["2017", "2010~2014", "2015~2016", "2010~2016"],
        ["2018", "2010~2015", "2016~2017", "2010~2017"],
        ["…", "2010~t−3", "t−2~t−1", "2010~t−1"],
        ["2025", "2010~2022", "2023~2024", "2010~2024"],
    ], [1.4, 2, 2.6, 2], {"left": []}))
    add(("p", f"원논문의 주요 성능표와 비교하기 위해 무작위 분할 방식도 수행하였다. 수익률 층(0% 이하, 0~100%, 100% 초과)으로 층화한 80/20 분할(평가 189건)에서 학습 자료의 5-fold 교차검증으로 하이퍼파라미터를 고른다. 이 방식은 연도를 섞어 미래 IPO로 과거 IPO를 예측하는 정보 누수(look-ahead bias)가 있으므로 비교용으로만 사용하고, 결론은 시간 순서 방식으로 낸다."))
    add(("h3", "2.2.3. 모형"))
    add(("p", f"원논문과 같이 OLS(분류는 로지스틱 회귀, 이하 로짓), Elastic Net{C('zou')}, MARS{C('friedman')}, 서포트 벡터 머신(SVM)의 회귀·분류(SVR·SVC, RBF 커널), kNN, 랜덤포레스트{C('breiman')}, XGBoost{C('chen')}의 일곱 가지 모형을 비교한다. "
                f"랜덤포레스트와 XGBoost 예측의 단순 평균도 계산하였으나, 주 결과(시간 순서, 묶음 B)에서 XGBoost보다 회귀 R²는 {V('time', 'reg', 'B', 'xgb', 'r2') - V('time', 'reg', 'B', 'ens', 'r2'):.3f} 낮고 손실 AUC는 {V('time', 'bin', 'B', 'ens', 'auc') - V('time', 'bin', 'B', 'xgb', 'auc'):.3f} 높아 차이가 작고 5% 수준에서 유의하지 않으므로"
                f"(회귀 DM {pv(pair('time', 'reg', 'B', 'xgb', 'ens').dm_p)}, AUC DeLong {pv(pair('time', 'bin', 'B', 'xgb', 'ens').delong_p)}) 보고하지 않는다. 원논문도 두 모형의 가중 결합이 XGBoost 단독보다 정확도가 낮아 최종 모형으로 쓰지 않았다(원논문 각주 10). "
                f" MARS는 현재 관리되는 파이썬 패키지가 없어 R의 earth 패키지로 같은 분할·전처리·선택 기준을 적용하였다. 하이퍼파라미터는 모형마다 탐색 공간에서 무작위로 20개 조합을 뽑아(MARS는 21개 조합 전부) 회귀는 검증 MSE, 손실 분류는 검증 AUC, 3구간 분류는 검증 로그손실 기준으로 고른다(표 6). 분류 모형에는 클래스 가중치를 주지 않는다."))
    add(("cap", "표 6.", "모형별 하이퍼파라미터 탐색 공간."))
    add(("table", ["모형", "탐색 공간"], [
        ["OLS·로짓", "없음(로짓은 사실상 규제 없음)"],
        ["Elastic Net", "alpha(회귀) 10⁻⁴~10¹, C(분류) 10⁻³~10², 각각 로그 간격 12개 값; l1_ratio {0.1, 0.3, 0.5, 0.7, 0.9, 1.0}"],
        ["MARS", "degree(상호작용 차수) {1, 2, 3} × nprune(가지치기 후 최대 항 수) {3, 5, 10, 15, 20, 30, 제한 없음}"],
        ["SVR·SVC", "C: 10⁻²~10² 로그 간격 12개 값, gamma {scale, 10⁻³~1 로그 간격 6개 값}, (SVR) epsilon {0.01, 0.05, 0.1, 0.2}"],
        ["kNN", "n_neighbors {5, 10, 15, 20, 30, 50}, weights {uniform, distance}"],
        ["랜덤포레스트", "n_estimators {300, 500}, max_depth {None, 3, 5, 8, 12}, min_samples_leaf {1, 3, 5, 10}, max_features {sqrt, 0.3, 0.5, 1.0}"],
        ["XGBoost", "n_estimators {100, 200, 300, 500}, max_depth {2~6}, learning_rate {0.01, 0.03, 0.05, 0.1}, subsample {0.6, 0.8, 1.0}, colsample_bytree {0.5, 0.7, 1.0}, min_child_weight {1, 3, 5, 10}, reg_lambda {0.1, 1, 10}"],
    ], [1.6, 8], {"left": [0, 1]}))
    add(("note", "주: 설정값 이름은 scikit-learn, XGBoost, R earth 패키지의 인자 이름이다. max_depth의 None은 깊이 제한이 없다는 뜻이다."))
    add(("h3", "2.2.4. 전처리"))
    add(("p", "트리 모형에는 변환하지 않은 값과 결측을 그대로 넣는다. 그 밖의 모형에는 학습 자료에서만 기준을 정해 검증·예측 자료에 적용하는 세 단계 전처리를 한다. 결측은 학습 자료에서 같은 KIND 업종(5건 이상)의 중앙값, 없으면 전체 중앙값으로 대체하고, 학습 자료의 1%·99% 분위수로 윈저라이징(winsorizing)한 뒤 표준화한다. 0/1 더미는 윈저라이징하지 않는다. 원논문은 산업 중앙값을 전체 표본으로 계산하였으나, 본 연구는 정보 누수를 막기 위해 학습 자료로만 계산하였다."))
    add(("h3", "2.2.5. 성능 지표"))
    add(("p", f"회귀는 표본 외 R²로 평가하고, 학습 구간 평균을 예측값으로 쓰는 기준 대비 R²{C('ct')}를 함께 계산한다(표 7 주). 손실 분류는 AUC를 주 지표로 하고, 혼동행렬과 정밀도·재현율·F1을 보고한다. 원논문은 손실을 놓치지 않는 재현율을 강조하였는데(원논문 각주 9), 손실 비율이 26%인 표본에서 0.5 기준을 쓰면 재현율이 낮게 나온다. 그래서 손실 판정 기준값을 검증 자료에서 균형 정확도(balanced accuracy, 재현율과 특이도의 평균)를 최대로 하는 값으로 정하고, 평가 자료는 기준값 선택에 쓰지 않았다. 3구간 분류는 균형 정확도로 평가하며, 무작위로 고를 때의 기댓값은 0.333이다. 원논문처럼 표본 내 성능도 함께 계산하여 과적합 정도를 확인한다."))
    add(("h3", "2.2.6. 변수 중요도"))
    add(("p", f"변수 중요도는 SHAP{C('lundberg')}으로 측정한다. 예측 연도마다 선택된 하이퍼파라미터로 XGBoost를 다시 적합하고 그해 IPO의 SHAP 값을 TreeSHAP으로 계산하여 602건을 모으므로, 중요도는 표본 외 예측을 설명한다. 평균 |SHAP|을 중요도로, 변수 값과 SHAP 값의 관계를 SHAP 의존성 그림으로 본다(원논문 Fig. 2 대응). 보조로 원논문과 같은 순열 중요도(permutation importance)를 계산하고, 원논문의 MCR 구간 대신 난수 시드 5개로 다시 적합하여 순위의 안정성을 확인한다. 또한 변수군별 평균 |SHAP|의 비중을 계산하여 원논문의 '기존 변수 60%, 새 변수 40%' 분석에 대응시킨다."))
    add(("h3", "2.2.7. 유의성 검정"))
    add(("p", f"두 모형 또는 두 변수 묶음의 예측력 차이는 Diebold–Mariano 검정{C('dm')}으로 평가한다. 손실 함수는 회귀에서 제곱오차, 손실 분류에서 Brier 점수이다. 종목 i의 손실 차이를 d = L(A) − L(B)라 할 때 검정통계량은 다음과 같다."))
    add(("eq", "DM = mean(d) / √(V / n) × √((n − 1) / n)"))
    add(("p", f"V는 종목을 상장일 순으로 정렬해 계산한 Newey–West 장기 분산(long-run variance){C('nw')}(Bartlett 가중치, 시차 ⌊n^(1/3)⌋)으로 같은 시기 상장 종목의 오차가 함께 움직이는 점을 반영하며, √((n−1)/n)은 소표본 보정{C('hln')}이다. t(n−1) 분포로 양측 p값을 구하고, 통계량이 음수이면 A의 손실이 작다. AUC 차이는 DeLong 검정{C('delong', 'sunxu')}으로 추가 확인하고 차이의 95% 신뢰구간을 함께 보고한다. 원논문은 회귀의 모형 간 비교에만 DM 검정을 적용하였다."))
    add(("p", f"변수 묶음 간 비교(B 대 A, C 대 B, B 대 P)는 한 묶음이 다른 묶음을 포함하는 중첩 비교이다. 중첩 모형에서는 귀무가설 아래 DM 통계량이 표준 분포를 따르지 않으며, 대체로 귀무가설을 덜 기각하는 쪽으로 치우친다{C('cw2007')}. 따라서 묶음 간 차이가 유의하다는 결과는 보수적인 판단이지만, 유의하지 않다는 결과는 검정력이 낮은 탓일 수 있다. "
                "또한 Newey–West 분산은 상장일이 가까운 종목 사이의 의존만 반영하므로, 같은 해 상장 종목 전체가 공유하는 오차는 덜 반영될 수 있다. 이를 확인하기 위해 회귀에서 OLS보다 유의하게 나은 유일한 비교(XGBoost 대 OLS)에 대해 시차를 바꾼 결과, 상장 월·연도 단위 블록 부트스트랩, 연도별 부호 검정을 보조 분석(2.7.1절)으로 보고한다."))
    add(("h3", "2.2.8. 투자 전략 평가"))
    add(("p", "원논문 Table 8과 같이 시간 순서 방식의 손실 분류 예측으로 손실이 예상되는 IPO를 피하는 전략을 평가한다. 각 IPO의 금액은 공모금액 × 첫날 수익률(공모주식 전부를 받아 첫날 종가에 판다는 가정의 상한값)이다. 원논문 지표인 피한 손실과 포착한 수익의 비율에 더해, 청약한 종목의 평균 첫날 수익률(종목마다 같은 비중을 둔 단순 평균)을 함께 보고한다."))
    add(("p", "청약 여부는 일반청약이 끝나기 전에 정해야 하는데, 일반청약 경쟁률은 청약이 마감된 뒤에 공시된다. 그래서 묶음 B에서 일반청약 경쟁률을 뺀 청약 전 묶음 P(20개)를 따로 추정하여 실제로 실행할 수 있는 전략의 결과로 보고하고, 묶음 B의 결과는 상장 전에 알 수 있는 모든 정보를 쓴 상한으로 함께 제시한다. 다만 일반청약이 여러 날에 걸쳐 진행되면 뒤의 날 청약자는 앞선 청약 상황을 참고할 수 있으므로, 묶음 B는 부분적으로 실행 가능한 상한이다. 원논문이 전통 모형으로 비교한 기존 변수 로짓에 대응하여 묶음 A의 로짓도 보고한다."))


# ---------- 결과 읽기 ----------
REG_MODELS = [("ols", "OLS"), ("enet", "Elastic Net"), ("mars", "MARS"), ("svr", "SVR"), ("knn", "kNN"),
              ("rf", "랜덤포레스트"), ("xgb", "XGBoost")]
CLS_MODELS = [("logit", "로짓"), ("enet", "Elastic Net"), ("mars", "MARS"), ("svr", "SVC"), ("knn", "kNN"),
              ("rf", "랜덤포레스트"), ("xgb", "XGBoost")]
SEVEN = {"reg": ["ols", "enet", "mars", "svr", "knn", "rf", "xgb"], "bin": ["logit", "enet", "mars", "svr", "knn", "rf", "xgb"]}
SEVEN["tri"] = SEVEN["bin"]
SCHEMES = [("time", s) for s in "ABC"] + [("random", s) for s in "ABC"]
SCHEMES_P = [("time", s) for s in "ABCP"] + [("random", s) for s in "ABC"]  # 표 7·9: 청약 전 묶음 P(시간 순서만) 포함


def results(scheme: str, task: str, feature_set: str, kind: str = "metrics") -> pd.DataFrame:
    """모형별 지표(MARS 포함). kind='metrics'는 표본 외 pooled, 'insample'은 표본 내 창 평균."""
    frames = [pd.read_csv(MODELS_DIR / f"{scheme}_{task}_{feature_set}_{kind}.csv")]
    mars = MODELS_DIR / "mars" / f"{scheme}_{task}_{feature_set}_{kind}.csv"
    if mars.exists():
        frames.append(pd.read_csv(mars))
    table = pd.concat(frames, ignore_index=True)
    return table[table["window"].astype(str) == ("pooled" if kind == "metrics" else "mean")].set_index("model")


def V(scheme: str, task: str, feature_set: str, model: str, column: str, kind: str = "metrics") -> float:
    return float(results(scheme, task, feature_set, kind).loc[model, column])


def grid_rows(task: str, column: str, models: list[tuple[str, str]], cells=SCHEMES) -> list[list[str]]:
    """모형 x (방식, 묶음) 표. 열마다 가장 좋은 값을 굵게."""
    keys = [key for key, _ in models]  # 굵은 글씨는 표에 보이는 모형 중 최댓값
    values = {cell: results(cell[0], task, cell[1])[column].reindex(keys) for cell in cells}
    rows = []
    for key, label in models:
        row = [label]
        for cell, series in values.items():
            value = series.get(key, np.nan)
            text = f3(value)
            row.append(f"**{text}**" if np.isclose(value, series.max()) else text)
        rows.append(row)
    return rows


def span(task: str, scheme: str, feature_set: str, column: str) -> str:
    values = results(scheme, task, feature_set)[column].reindex(SEVEN[task])
    return f"{values.min():.2f}~{values.max():.2f}"


# 원논문 기존 변수(established) 결과(무작위 분할). R²: Table 5 Panel A, AUC: Table 4 Panel A·B. (표본 내, 표본 외)
PAPER_R2 = {"ols": (0.280, 0.251), "enet": (0.280, 0.251), "mars": (0.382, 0.322), "svr": (0.476, 0.363),
            "knn": (0.709, 0.256), "rf": (0.915, 0.385), "xgb": (0.811, 0.804)}
PAPER_AUC = {"logit": (0.639, 0.650), "enet": (0.637, 0.656), "mars": (0.721, 0.724), "svr": (0.872, 0.595),
             "knn": (0.979, 0.611), "rf": (1.000, 0.719), "xgb": (0.957, 0.960)}


def performance_blocks() -> None:
    add(("h2", "2.3. 예측 성능"))
    add(("h3", "2.3.1. 수익률 회귀"))
    xa, xb, xc = (V("time", "reg", s, "xgb", "r2") for s in "ABC")
    oa, ob = V("time", "reg", "A", "ols", "r2"), V("time", "reg", "B", "ols", "r2")
    add(("p", f"표 7은 회귀의 표본 외 R²이다. 시간 순서 방식에서 원논문 변수만 쓴 묶음 A로는 OLS가 {f3(oa)}로 가장 높고, XGBoost({f3(xa)})와 랜덤포레스트({f3(V('time', 'reg', 'A', 'rf', 'r2'))})는 OLS보다 낮다. "
                f"한국 공모 과정 정보를 더한 묶음 B에서는 모든 모형의 R²가 오르며, XGBoost가 {f3(xb)}로 가장 높고 MARS({f3(V('time', 'reg', 'B', 'mars', 'r2'))}), 랜덤포레스트({f3(V('time', 'reg', 'B', 'rf', 'r2'))}), SVR({f3(V('time', 'reg', 'B', 'svr', 'r2'))})이 뒤를 잇는다. OLS는 {f3(ob)}이다. "
                f"재무 변수를 더한 묶음 C에서는 XGBoost가 {f3(xc)}로 조금 오를 뿐 나머지 모형은 같거나 낮아진다. 무작위 분할의 R²는 모든 모형과 묶음에서 시간 순서 방식보다 높다. 같은 시기의 IPO가 학습과 평가에 함께 들어가 그 시기의 시장 분위기를 미리 학습하기 때문으로 보인다."))
    add(("cap", "표 7.", "수익률 회귀의 표본 외 R²."))
    add(("table", ["모형", "시간 A", "시간 B", "시간 C", "시간 P", "무작위 A", "무작위 B", "무작위 C"],
         grid_rows("reg", "r2", REG_MODELS, SCHEMES_P), [2.2, 1, 1, 1, 1, 1, 1, 1], {"left": [0]}))
    add(("note", "주: 시간 순서는 2017~2025년 602건, 무작위 분할은 189건의 표본 외 예측이다. 굵은 글씨는 열의 최댓값이다. "
                 "시간 P는 묶음 B에서 일반청약 경쟁률을 뺀 청약 전 묶음(2.2.8절)이며, 시간 순서 방식으로만 추정하였다. "
                 "R²는 1 − (예측 오차 제곱합 / 평가 표본 평균 기준 제곱합)으로, 평가 표본의 평균을 기준으로 한다. "
                 f"예측 시점에 알 수 있는 학습 구간 평균을 기준으로 하면{C('ct')} 시간 순서 묶음 B의 R²는 XGBoost {f3(V('time', 'reg', 'B', 'xgb', 'r2_vs_train_mean'))}, OLS {f3(V('time', 'reg', 'B', 'ols', 'r2_vs_train_mean'))}로 조금 높다. "
                 f"무작위 분할 묶음 A의 MARS({f3(V('random', 'reg', 'A', 'mars', 'r2'))})는 교차검증으로 고른 3차 상호작용 항이 드문 변수 조합의 몇 종목에서 극단적인 예측을 낸 결과이다."))
    by_year = pd.read_csv(MODELS_DIR / "time_reg_B_metrics.csv")
    by_year = by_year[by_year["window"] != "pooled"]
    by_year["window"] = by_year["window"].astype(str)
    yr = by_year.pivot_table(index="window", columns="model", values="r2")
    add(("p", f"그림 2는 묶음 B의 연도별 표본 외 R²이다. XGBoost는 9개 연도 중 {int((yr['xgb'] > yr['ols']).sum())}개 연도에서 OLS보다 높다. "
                f"2022년에는 모든 모형의 R²가 0.6 안팎으로 가장 높지만, 2023년에는 모든 모형의 R²가 음수(OLS {f3(yr.loc['2023', 'ols'])}, XGBoost {f3(yr.loc['2023', 'xgb'])})로, 그해 평균 수익률을 모든 종목에 똑같이 예측하는 것보다도 오차가 크다. 3.4절에서 그 원인을 논의한다."))
    add(("fig", str(FIG / "fig2_yearly_r2.png"), 14.0))
    add(("figcap", "그림 2.", "연도별 표본 외 R²(시간 순서, 묶음 B)."))

    add(("p", "원논문은 표본 내 성능을 함께 보고하여 과적합 정도를 보였다. 표 8은 원논문과 같은 무작위 분할에서 표본 내·외 R²를 비교한 것이다. "
                f"원논문에서 랜덤포레스트(0.915 → 0.385)와 kNN(0.709 → 0.256)은 표본 내외 차이가 크고 XGBoost만 0.811 → 0.804로 차이가 거의 없다. 본 연구에서는 랜덤포레스트({f3(V('random', 'reg', 'B', 'rf', 'r2', 'insample'))} → {f3(V('random', 'reg', 'B', 'rf', 'r2'))})와 XGBoost({f3(V('random', 'reg', 'B', 'xgb', 'r2', 'insample'))} → {f3(V('random', 'reg', 'B', 'xgb', 'r2'))})가 모두 표본 내외 차이가 크고, 선형 모형, MARS, SVR은 차이가 작다. "
                f"시간 순서 방식(묶음 B)에서도 예측 연도별 표본 내 R²의 평균은 OLS {f3(V('time', 'reg', 'B', 'ols', 'r2', 'insample'))}, 랜덤포레스트 {f3(V('time', 'reg', 'B', 'rf', 'r2', 'insample'))}, XGBoost {f3(V('time', 'reg', 'B', 'xgb', 'r2', 'insample'))}로 같은 양상이다. 본 연구의 XGBoost는 원논문의 랜덤포레스트와 비슷한 과적합 양상을 보이며, 원논문 XGBoost처럼 표본 내외 성능이 같은 결과는 나타나지 않는다."))
    rows = []
    for key, label in REG_MODELS:
        paper = PAPER_R2[key]
        rows.append([label, f3(paper[0]), f3(paper[1])] + [f3(V("random", "reg", s, key, "r2", kind)) for s in "AB" for kind in ("insample", "metrics")])
    add(("cap", "표 8.", "표본 내·표본 외 R²(무작위 분할)."))
    add(("table", ["모형", "원논문 표본 내", "원논문 표본 외", "A 표본 내", "A 표본 외", "B 표본 내", "B 표본 외"],
         rows, [2.2, 1.2, 1.2, 1, 1, 1, 1], {"left": [0]}))
    add(("note", "주: 원논문은 기존 변수 16개(Table 5 Panel A)이고, 본 연구는 학습 자료 753건의 표본 내 R²와 평가 자료 189건의 표본 외 R²이다. kNN의 표본 내 R² 1.000은 거리 가중 이웃이 자기 자신을 맞히기 때문이다."))

    add(("h3", "2.3.2. 손실 분류"))
    add(("p", f"표 9는 손실 분류의 표본 외 AUC이다. 시간 순서 방식에서 묶음 A의 AUC는 {span('bin', 'time', 'A', 'auc')}이고 MARS({f3(V('time', 'bin', 'A', 'mars', 'auc'))})가 가장 높다. "
                f"묶음 B에서는 {span('bin', 'time', 'B', 'auc')}로 크게 오르며, 랜덤포레스트({f3(V('time', 'bin', 'B', 'rf', 'auc'))}), XGBoost({f3(V('time', 'bin', 'B', 'xgb', 'auc'))})가 높지만 로짓({f3(V('time', 'bin', 'B', 'logit', 'auc'))})과의 차이는 0.02 이내이다. 묶음 C는 B보다 나아지지 않는다."))
    add(("cap", "표 9.", "손실 분류의 표본 외 AUC."))
    add(("table", ["모형", "시간 A", "시간 B", "시간 C", "시간 P", "무작위 A", "무작위 B", "무작위 C"],
         grid_rows("bin", "auc", CLS_MODELS, SCHEMES_P), [2.2, 1, 1, 1, 1, 1, 1, 1], {"left": [0]}))
    add(("note", "주: 시간 P는 청약 전 묶음이다(표 7 주)."))
    detail = results("time", "bin", "B").reindex(SEVEN["bin"])
    preds = pd.concat([pd.read_csv(MODELS_DIR / "time_bin_B_predictions.csv"), pd.read_csv(MODELS_DIR / "mars/time_bin_B_predictions.csv")])
    cuts = preds.groupby("model")["threshold"].mean().reindex(SEVEN["bin"])
    rows = [[label, f3(detail.loc[key, "auc"]), f3(detail.loc[key, "brier"]), f2(cuts[key]), f3(detail.loc[key, "accuracy_t"]),
             f3(detail.loc[key, "balanced_accuracy_t"]), f3(detail.loc[key, "precision_t"]), f3(detail.loc[key, "recall_t"]),
             f3(detail.loc[key, "f1_loss_t"]), f3(detail.loc[key, "recall"])] for key, label in CLS_MODELS]
    n_loss = int(detail.loc["xgb", "tp_t"] + detail.loc["xgb", "fn_t"])
    flagged = int(detail.loc["xgb", "tp_t"] + detail.loc["xgb", "fp_t"])
    add(("p", f"표 10은 시간 순서 방식, 묶음 B의 손실 분류 결과를 혼동행렬 지표로 나타낸 것이다. 602건 중 손실 IPO는 {n_loss}건({n_loss / 602 * 100:.1f}%)이다. 0.5 기준으로 판정하면 정확도는 {detail['accuracy'].min():.2f}~{detail['accuracy'].max():.2f}이지만 재현율은 {detail['recall'].min():.2f}~{detail['recall'].max():.2f}에 그친다. "
                f"검증 구간에서 정한 기준값(연도 평균 {cuts.min():.2f}~{cuts.max():.2f})을 쓰면 재현율이 {detail['recall_t'].min():.2f}~{detail['recall_t'].max():.2f}, 균형 정확도가 {detail['balanced_accuracy_t'].min():.2f}~{detail['balanced_accuracy_t'].max():.2f}가 된다. XGBoost는 손실 IPO {n_loss}건 중 {int(detail.loc['xgb', 'tp_t'])}건을 찾아내고, 손실로 예측한 {flagged}건 중 {detail.loc['xgb', 'precision_t'] * 100:.0f}%가 실제 손실이다. "
                "원논문(기존 변수, 표본 외)의 로짓은 재현율 0.637, 정밀도 0.228이고 XGBoost는 재현율 0.929, 정밀도 0.602이다. 본 연구 모형의 정밀도는 원논문 로짓의 두 배를 넘지만 원논문 XGBoost에는 미치지 못한다. 다만 정밀도는 손실 비율에 따라 달라지므로(원논문 표본 외 17%, 본 연구 24%) 두 연구를 직접 비교하는 데에는 한계가 있다."))
    add(("cap", "표 10.", "손실 분류의 판정 결과(시간 순서, 묶음 B)."))
    add(("table", ["모형", "AUC", "Brier", "기준값", "정확도", "균형 정확도", "정밀도", "재현율", "F1", "재현율(0.5)"],
         rows, [2.2, 0.9, 0.9, 0.9, 0.9, 1.1, 0.9, 0.9, 0.9, 1.1], {"left": [0], "size": 16}))
    add(("note", "주: 기준값은 예측 연도마다 검증 구간에서 균형 정확도를 최대로 하는 손실 확률 기준이며, 표에는 9개 연도의 평균을 적었다. 정확도부터 F1까지는 이 기준으로 판정한 값이고, 재현율(0.5)은 0.5 기준의 재현율이다. 정밀도·재현율·F1은 손실 IPO를 양성으로 계산하였다."))

    add(("h3", "2.3.3. 3구간 분류"))
    add(("p", f"표 11은 3구간 분류(0% 이하, 0~50%, 50% 초과)의 균형 정확도이다. 무작위로 고를 때의 기댓값은 0.333이다. 시간 순서 방식에서 묶음 A는 {span('tri', 'time', 'A', 'balanced_accuracy')}, 묶음 B는 {span('tri', 'time', 'B', 'balanced_accuracy')}이며 XGBoost({f3(V('time', 'tri', 'B', 'xgb', 'balanced_accuracy'))})와 MARS({f3(V('time', 'tri', 'B', 'mars', 'balanced_accuracy'))})가 0.6 수준으로 가장 높다. "
                "수익률 크기의 구간을 맞히는 것은 손실 여부를 맞히는 것보다 어렵다. 그러나 묶음 B의 정보가 성능을 크게 높이고 재무 변수(C)는 더하지 못한다는 점은 회귀·손실 분류와 같다."))
    add(("cap", "표 11.", "3구간 분류의 표본 외 균형 정확도."))
    add(("table", ["모형", "시간 A", "시간 B", "시간 C", "무작위 A", "무작위 B", "무작위 C"],
         grid_rows("tri", "balanced_accuracy", CLS_MODELS), [2.2, 1, 1, 1, 1, 1, 1], {"left": [0]}))

    add(("h3", "2.3.4. 원논문과의 비교"))
    ra = results("random", "reg", "A")["r2"].reindex(SEVEN["reg"])
    ba = results("random", "bin", "A")["auc"].reindex(SEVEN["bin"])
    rb = results("random", "reg", "B")["r2"].reindex(SEVEN["reg"])
    bb = results("random", "bin", "B")["auc"].reindex(SEVEN["bin"])
    others_r2 = [v for k, (_, v) in PAPER_R2.items() if k != "xgb"]
    others_auc = [v for k, (_, v) in PAPER_AUC.items() if k != "xgb"]
    add(("p", f"그림 3은 원논문의 기존 변수 결과와 본 연구 묶음 A·B의 무작위 분할 결과를 모형별로 나란히 놓은 것이다. 원논문 XGBoost(R² 0.804, AUC 0.960)를 빼면, 원논문 모형의 표본 외 R²는 {min(others_r2):.2f}~{max(others_r2):.2f}, AUC는 {min(others_auc):.2f}~{max(others_auc):.2f}이다. "
                f"본 연구 묶음 A는 R² {ra.drop('mars').min():.2f}~{ra.max():.2f}(MARS 제외), AUC {ba.min():.2f}~{ba.max():.2f}로 원논문과 비슷하거나 높고, 묶음 B는 R² {rb.min():.2f}~{rb.max():.2f}, AUC {bb.min():.2f}~{bb.max():.2f}이다. "
                "두 연구의 가장 큰 차이는 XGBoost 한 모형이 다른 모형을 크게 앞서는지 여부이다. 본 연구에서 XGBoost는 어느 묶음에서도 다른 모형과 비슷한 수준이다."))
    add(("fig", str(FIG / "fig_paper_compare.png"), 16.0))
    add(("figcap", "그림 3.", "원논문과 본 연구의 모형별 표본 외 성능(무작위 분할)."))
    add(("note", "주: 원논문 수치는 기존 변수 16개로 추정한 Table 5 Panel A(R²)와 Table 4 Panel B(AUC)이다. 원논문과 본 연구는 표본 규모(4,980건과 942건), 시장, 기간, 변수 구성이 다르므로 수치를 직접 비교하는 데에는 한계가 있다."))



SIG_DIR = PROJECT / "data/processed/significance"
IMP_DIR = PROJECT / "data/processed/importance"
STRAT_DIR = PROJECT / "data/processed/strategy"
ROB_DIR = PROJECT / "data/processed/robustness"
PAPER_DIR = PROJECT / "data/processed/paper"
PAIRWISE = pd.read_csv(SIG_DIR / "pairwise.csv")
ACROSS = pd.read_csv(SIG_DIR / "feature_sets.csv")
ROBUST = pd.read_csv(ROB_DIR / "robustness_summary.csv")
# 모의 심사 R1에 따른 DM 검정 의존 구조 민감도(docs/paper/ars/11_r1_sensitivity/run_dm_sensitivity.py의 산출물)
SENS_DIR = PROJECT / "docs/paper/ars/11_r1_sensitivity"
SENS_LAG = pd.read_csv(SENS_DIR / "dm_lag_sensitivity.csv")
SENS_BOOT = pd.read_csv(SENS_DIR / "dm_block_bootstrap.csv")
SENS_YEAR = pd.read_csv(SENS_DIR / "dm_by_year.csv")


def stars(p: float) -> str:
    return "" if not np.isfinite(p) else "\\*\\*\\*" if p < 0.01 else "\\*\\*" if p < 0.05 else "\\*" if p < 0.1 else ""


def pair(scheme: str, task: str, feature_set: str, a: str, b: str) -> pd.Series:
    rows = PAIRWISE[(PAIRWISE.scheme == scheme) & (PAIRWISE.task == task) & (PAIRWISE.set == feature_set)
                    & (PAIRWISE.model_a == a) & (PAIRWISE.model_b == b)]
    return rows.iloc[0]


def across(scheme: str, task: str, model: str, set_a: str, set_b: str) -> pd.Series | None:
    rows = ACROSS[(ACROSS.scheme == scheme) & (ACROSS.task == task) & (ACROSS.model == model)
                  & (ACROSS.set_a == set_a) & (ACROSS.set_b == set_b)]
    return rows.iloc[0] if len(rows) else None


def cell(value: float, p: float) -> str:
    return f"{f2(value)}{stars(p)}"


def pv(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def dm_better(scheme: str, task: str, feature_set: str, model: str, reference: str) -> tuple[float, float]:
    """DM 통계량을 '양수면 model이 reference보다 손실이 작다'로 맞춘 값과 p값."""
    row = pair(scheme, task, feature_set, reference, model)
    return float(row.dm_stat), float(row.dm_p)


def delong_better(scheme: str, task: str, feature_set: str, model: str, reference: str) -> tuple[float, float]:
    row = pair(scheme, task, feature_set, model, reference)
    return float(row.delong_z), float(row.delong_p)


def auc_diff_ci(model: str, reference: str = "logit") -> tuple[float, float, float]:
    """시간 순서 묶음 B 손실 분류의 AUC 차이(model − reference)와 DeLong 95% 신뢰구간. 표준오차 = 차이 / z."""
    row = pair("time", "bin", "B", model, reference)
    diff = float(row.auc_a - row.auc_b)
    se = abs(diff / row.delong_z)
    return diff, diff - 1.96 * se, diff + 1.96 * se


def sens(model: str) -> dict:
    """R1 민감도: 시차별 DM, 월·연도 블록 부트스트랩, 연도별 부호 검정, 2020·2024년 비중."""
    lag = SENS_LAG[SENS_LAG.model == model].set_index("lag")
    boot = SENS_BOOT[SENS_BOOT.model == model].set_index("blocking")
    year = SENS_YEAR[SENS_YEAR.model == model].set_index("year")
    total = (year["mean_d"] * year["n"]).sum()
    two = (year.loc[[2020, 2024], "mean_d"] * year.loc[[2020, 2024], "n"]).sum()
    return {"lag": lag, "boot": boot, "better": int(year["years_model_better"].iloc[0]), "years": int(year["n_years"].iloc[0]),
            "sign_p": float(year["sign_test_p"].iloc[0]), "share_2020_2024": two / total}


def significance_tables() -> dict:
    """본문에서 쓰는 표 행."""
    out = {}
    # 표 12: 회귀 DM 행렬(원논문 Table 5 Panel B 대응). 양수면 열 모형이 행 모형보다 낫다.
    order = ["ols", "enet", "mars", "svr", "knn", "rf", "xgb"]
    label = dict(REG_MODELS)
    rows = []
    for i, a in enumerate(order[:-1]):
        row = [label[a]]
        for b in order[1:]:
            if order.index(b) <= i:
                row.append("")
            else:
                r = pair("time", "reg", "B", a, b)
                row.append(cell(r.dm_stat, r.dm_p))
        rows.append(row)
    out["reg_matrix"] = ([""] + [label[b] for b in order[1:]], rows)
    # 표 13: 손실 분류, 로짓·XGBoost 기준(양수면 해당 모형이 낫다)
    detail = results("time", "bin", "B")
    rows = []
    for key, name in CLS_MODELS:
        row = [name, f3(detail.loc[key, "auc"]), f3(detail.loc[key, "brier"])]
        for reference in ("logit", "xgb"):
            if key == reference:
                row += ["—", "—"] + (["—"] if reference == "logit" else [])
            else:
                z, p = delong_better("time", "bin", "B", key, reference)
                d, q = dm_better("time", "bin", "B", key, reference)
                row += [cell(z, p), cell(d, q)]
                if reference == "logit":
                    diff, lo, hi = auc_diff_ci(key)
                    row.append(f"{f3(diff)} [{fci(lo)}, {fci(hi)}]")
        rows.append(row)
    out["bin_table"] = rows
    # 표 14: 변수 묶음 간. 양수면 앞 묶음이 낫다(DM은 부호를 뒤집는다).
    rows = []
    for key, name in REG_MODELS:
        cls_key = "logit" if key == "ols" else key
        row = ["OLS·로짓" if key == "ols" else name]
        for task, model, set_a, set_b, kind in (("reg", key, "B", "A", "dm"), ("reg", key, "C", "B", "dm"), ("reg", key, "B", "P", "dm"),
                                                  ("bin", cls_key, "B", "A", "delong"), ("bin", cls_key, "C", "B", "delong"), ("bin", cls_key, "B", "P", "delong"),
                                                  ("bin", cls_key, "B", "A", "dm"), ("bin", cls_key, "C", "B", "dm")):
            r = across("time", task, model, set_a, set_b)
            if r is None:
                row.append("—")
            elif kind == "dm":
                row.append(cell(-r.dm_stat, r.dm_p))
            else:
                row.append(cell(r.delong_z, r.delong_p))
        rows.append(row)
    out["set_table"] = rows
    return out


def significance_blocks() -> None:
    add(("h2", "2.4. 유의성 검정"))
    tables = significance_tables()
    xo = pair("time", "reg", "B", "ols", "xgb")
    xc = pair("time", "reg", "C", "ols", "xgb")
    xr = pair("time", "reg", "B", "rf", "xgb")
    add(("p", f"표 12는 묶음 B 회귀 모형의 쌍별 Diebold–Mariano 검정으로, 원논문 Table 5 Panel B와 같은 형식이다. OLS보다 5% 수준에서 유의하게 오차가 작은 모형은 XGBoost(DM {f2(xo.dm_stat)}, {pv(xo.dm_p)})뿐이고, MARS, 랜덤포레스트, SVR, Elastic Net은 OLS와 유의한 차이가 없다. "
                f"XGBoost와 랜덤포레스트(DM {f2(xr.dm_stat)}, {pv(xr.dm_p)}), MARS, SVR 사이의 차이도 유의하지 않으며, kNN은 다른 모든 모형보다 유의하게 오차가 크다. 묶음 C에서도 OLS보다 유의하게 나은 모형은 XGBoost({pv(xc.dm_p)})뿐이다. "
                "원논문은 전체 변수 묶음에서 SVR과 kNN을 뺀 모든 머신러닝 모형이 OLS보다 유의하게 우수하고 XGBoost가 다른 모든 모형보다 유의하게 우수하다고 보고하였으나, 본 연구에서 모형 간 격차는 그보다 훨씬 작다. "
                f"또한 XGBoost의 OLS 대비 우위는 종목 단위 검정에서 유의하지만, 오차를 상장 연도 단위로 묶은 블록 부트스트랩에서는 5% 수준에서 유의하지 않다(XGBoost {pv(sens('xgb')['boot'].loc['year', 'boot_p'])}, 2.7.1절)."))
    add(("cap", "표 12.", "회귀 모형 간 Diebold–Mariano 검정(시간 순서, 묶음 B)."))
    header, rows = tables["reg_matrix"]
    add(("table", header, rows, [1.9] + [1.1] * 6, {"left": [0], "size": 16}))
    add(("note", "주: 602건의 제곱오차로 계산한 DM 통계량이다. 양수이면 열 모형이 행 모형보다 오차가 작다(원논문 Table 5 Panel B와 같은 방향). \\*\\*\\* 1%, \\*\\* 5%, \\* 10% 수준에서 유의하다."))
    zx = delong_better("time", "bin", "B", "xgb", "logit")
    zs = delong_better("time", "bin", "B", "svr", "logit")
    better = [m for m in SEVEN["bin"] if m != "logit"
              and any(s > 0 and p < 0.1 for s, p in (delong_better("time", "bin", "B", m, "logit"), dm_better("time", "bin", "B", m, "logit")))]
    assert not better, better  # 아래 문장("10% 수준에서도 없다")의 전제
    add(("p", f"손실 분류(표 13)에서는 로짓보다 AUC나 Brier 점수가 유의하게 나은 모형이 10% 수준에서도 없다. XGBoost(DeLong z {f2(zx[0])}, {pv(zx[1])}), 랜덤포레스트, MARS의 AUC는 로짓과 구별되지 않는다. "
                f"반대로 SVC(AUC, {pv(zs[1])})와 kNN은 로짓보다 유의하게 나쁘다. XGBoost를 기준으로 보아도 5% 수준에서 유의하게 나쁜 모형은 kNN뿐이다. "
                f"XGBoost와 로짓의 AUC 차이는 {f3(auc_diff_ci('xgb')[0])}(95% 신뢰구간 {f3(auc_diff_ci('xgb')[1])}~{f3(auc_diff_ci('xgb')[2])})로, 손실 분류에서 두 모형은 통계적으로 구별되지 않았다. 다만 구간이 넓어 상한({f3(auc_diff_ci('xgb')[2])})에 가까운 차이도 배제할 수는 없으므로, 두 모형의 성능이 같다고 결론지을 수는 없다."))
    add(("cap", "표 13.", "손실 분류 모형 간 검정(시간 순서, 묶음 B)."))
    add(("table", ["모형", "AUC", "Brier", "DeLong(대 로짓)", "DM(대 로짓)", "AUC 차이(대 로짓) [95% 구간]", "DeLong(대 XGB)", "DM(대 XGB)"],
         tables["bin_table"], [2.0, 0.8, 0.8, 1.2, 1.1, 2.4, 1.2, 1.1], {"left": [0], "size": 16}))
    add(("note", "주: DeLong은 AUC 차이의 z 통계량, DM은 Brier 점수 차이의 통계량이다. 모두 양수이면 해당 행의 모형이 기준 모형(로짓 또는 XGBoost)보다 낫다. AUC 차이의 95% 구간은 DeLong 표준오차로 계산하였다. 유의 수준 표시는 표 12와 같다."))
    add(("p", "표 14는 같은 모형에서 변수 묶음만 바꾼 비교이다. 묶음 B는 A보다 7개 모형 모두에서 회귀 오차, 손실 AUC, Brier 점수가 유의하게 낫다(MARS의 Brier 점수만 5% 수준, 나머지는 1% 수준). "
                "묶음 C는 B보다 유의하게 나아지는 모형이 없고, 회귀에서는 OLS, 랜덤포레스트, SVR의 오차가 오히려 5% 수준에서 유의하게 커지며, 손실 분류에서는 로짓과 SVC의 AUC가 유의하게 낮아진다. 재무 변수 9개는 수요 정보가 있는 상태에서 예측력을 더하지 못하고, 일부 모형에서는 잡음으로 작용한다."))
    add(("cap", "표 14.", "변수 묶음 간 검정(시간 순서, 같은 모형)."))
    add(("table", ["모형", "회귀 B 대 A", "회귀 C 대 B", "회귀 B 대 P", "손실 AUC B 대 A", "손실 AUC C 대 B", "손실 AUC B 대 P", "손실 Brier B 대 A", "손실 Brier C 대 B"],
         tables["set_table"], [2.0, 1.0, 1.0, 1.0, 1.1, 1.1, 1.1, 1.1, 1.1], {"left": [0], "size": 16}))
    add(("note", "주: 회귀와 손실 Brier는 DM 통계량, 손실 AUC는 DeLong z이며, 양수이면 앞의 묶음이 낫다. P는 B에서 일반청약 경쟁률을 뺀 청약 전 묶음이므로, B 대 P는 일반청약 경쟁률의 추가 기여를 나타낸다. 유의 수준 표시는 표 12와 같다."))


def importance_rows(task: str, feature_set: str, top: int = 10) -> list[list[str]]:
    table = pd.read_csv(IMP_DIR / f"{task}_{feature_set}_summary.csv").head(top)
    rows = []
    for r in table.itertuples():
        direction = "+" if r.direction_corr > 0.2 else "−" if r.direction_corr < -0.2 else "±"
        rows.append([f"{r.rank}", r.label, f3(r.mean_abs_shap), direction, f3(r.perm_drop_xgb)])
    return rows


def importance_blocks() -> None:
    add(("h2", "2.5. 변수 중요도"))
    reg_summary = pd.read_csv(IMP_DIR / "reg_B_summary.csv")
    bin_summary = pd.read_csv(IMP_DIR / "bin_B_summary.csv")
    stability = pd.concat([pd.read_csv(IMP_DIR / f"{t}_{s}_stability.csv") for t in ("reg", "bin") for s in ("B", "C")])
    rank_pr = lambda table: int(table.loc[table.feature == "price_revision", "rank"].iloc[0])  # noqa: E731
    add(("p", "표 15는 XGBoost의 표본 외 SHAP 중요도 상위 10개이다. 회귀와 손실 분류 모두 일반청약 경쟁률, 밴드 상단 이상 신청 비율, 확약률, 공모 규모, 기관 경쟁률이 1~5위이며, 재무 변수를 더한 묶음 C에서도 상위 5개의 순서가 유지된다. "
                "방향을 보면 수요 지표(경쟁률, 상단 이상 신청, 확약)가 클수록 예측 수익률이 높고 손실 확률이 낮으며, 공모 규모와 유통가능 물량이 클수록 예측 수익률이 낮다. "
                f"순열 중요도에서도 같은 변수가 상위에 있고, 난수 시드 5개로 다시 적합한 순위는 기본 결과와 스피어만 상관 {stability['spearman_vs_42'].min():.2f} 이상, 상위 10개 중 {int(stability['top10_overlap'].min())}개 이상이 일치한다. "
                f"원논문에서 중요도 1위였던 공모가 수정률은 회귀 {rank_pr(reg_summary)}위, 손실 분류 {rank_pr(bin_summary)}위이다."))
    reg, cls = importance_rows("reg", "B"), importance_rows("bin", "B")
    rows = [a + b[1:] for a, b in zip(reg, cls)]
    add(("cap", "표 15.", "SHAP 변수 중요도 상위 10개(시간 순서, 묶음 B, XGBoost)."))
    add(("table", ["순위", "회귀: 변수", "평균 |SHAP|", "방향", "순열", "손실 분류: 변수", "평균 |SHAP|", "방향", "순열"],
         rows, [0.6, 2.6, 1.0, 0.6, 0.8, 2.6, 1.0, 0.6, 0.8], {"left": [1, 5], "size": 16}))
    add(("note", "주: 평균 |SHAP|은 602건 표본 외 예측의 평균 절댓값(회귀는 수익률 단위, 손실 분류는 로그오즈 단위)이다. 방향은 변수 값과 SHAP 값의 상관이 0.2보다 크면 +, −0.2보다 작으면 −, 그 사이면 ±이다. 손실 분류에서 +는 손실 확률을 높인다는 뜻이다. 순열은 변수를 섞었을 때 표본 외 R²(회귀) 또는 AUC(손실 분류)의 감소이다."))
    add(("p", "그림 4는 회귀 상위 6개 변수의 SHAP 의존성 그림이다. 관계는 대부분 변수 값이 특정 임계값(threshold)을 넘을 때 효과가 급격히 커지는 형태이다. 일반청약 경쟁률은 로그값 6(약 400:1) 아래에서는 예측 수익률을 거의 바꾸지 않다가 6~7.3(약 400:1~1,500:1) 구간에서 급격히 높이고, 그 위에서는 다시 평평해진다. "
                "밴드 상단 이상 신청 비율은 0.99 미만에서는 영향이 거의 없고, 신청 물량의 거의 전부가 밴드 상단 이상일 때만 예측 수익률을 높인다. 공모 규모는 약 160억 원 아래의 소형 공모에서 수익률을 높이고 약 265억 원 위에서는 영향이 일정하며, 확약률은 0.15를 넘으면서 거의 선형으로 수익률을 높인다. "
                "기관 경쟁률은 로그값 5~6.5(약 150:1~650:1) 구간에서, 유통가능 물량 비율은 0.2~0.37 구간에서 영향이 크다. "
                "원논문은 공모주식 비율이 0.2보다 작을 때 첫날 수익률을 높인다고 보고하였는데(원논문 Fig. 2), 본 연구에서는 상장 직후 유통가능 물량 비율이 낮을 때 같은 방향의 효과가 나타난다. 손실 분류의 의존성 그림은 같은 변수에서 방향만 반대인 임계값 형태를 보이며, 이에 더해 기관 배정 비율이 높을수록 손실 확률이 거의 선형으로 높아진다."))
    add(("fig", str(FIG / "fig_shap_dependence_reg_B.png"), 16.0))
    add(("figcap", "그림 4.", "상위 6개 변수의 SHAP 의존성 그림(회귀, 묶음 B)."))
    add(("note", "주: 점은 종목별 변수 값(가로)과 SHAP 값(세로)이며, 선은 변수 값 순으로 정렬해 표본의 15%를 창으로 한 이동평균이다. 일반청약 경쟁률, 기관 경쟁률, 공모 규모는 로그값이다."))
    share = pd.read_csv(PAPER_DIR / "shap_group_share.csv")
    s = lambda basis, group, task, fs="B": share[(share.basis == basis) & (share.group == group) & (share.task == task) & (share.set == fs)]["share"].iloc[0] * 100  # noqa: E731
    demand = "공모 과정 수요 정보"
    set_a, set_b = "묶음 A(원논문 변수)", "묶음 B 추가분(한국 확장)"
    add(("p", f"표 16은 변수군별 중요도 비중이다. 정보 성격 기준으로 공모 과정 수요 정보 6개가 회귀 {s('정보 성격', demand, 'reg'):.0f}%, 손실 분류 {s('정보 성격', demand, 'bin'):.0f}%를 차지하고, 시장 상황·타이밍과 공급·공모 구조가 각각 15% 안팎이다. 기업 특성은 회귀 {s('정보 성격', '기업 특성', 'reg'):.0f}%, 손실 분류 {s('정보 성격', '기업 특성', 'bin'):.0f}%에 그친다. "
                f"묶음 기준으로는 한국 확장 변수(B 추가분)가 {s('묶음', set_b, 'bin'):.0f}~{s('묶음', set_b, 'reg'):.0f}%, 원논문 변수(A)가 {s('묶음', set_a, 'reg'):.0f}~{s('묶음', set_a, 'bin'):.0f}%이다. 원논문은 863개 변수 XGBoost의 불순도(impurity) 기반 중요도 기준으로 기존 변수가 예측력의 약 60%,새로 추가한 회계 신호가 40%를 차지한다고 보고하였는데, 본 연구에서는 추가한 한국 수요 정보가 더 큰 비중을 차지한다. "
                "다만 묶음 A에도 수요예측에서 나오는 확약률과 공모가 수정률이 들어 있어, 묶음 기준 비중은 수요 정보의 역할을 작게 보여 준다."))
    rows = []
    for basis in ("묶음", "정보 성격"):
        for group in share[share.basis == basis]["group"].unique():
            part = share[(share.basis == basis) & (share.group == group)].set_index(["task", "set"])["share"]
            rows.append([basis, group] + [f"{part.get((t, fs), np.nan) * 100:.1f}" if (t, fs) in part.index else "—"
                                          for t, fs in (("reg", "B"), ("bin", "B"), ("reg", "C"), ("bin", "C"))])
    add(("cap", "표 16.", "변수군별 SHAP 중요도 비중(%)."))
    add(("table", ["기준", "변수군", "회귀 B", "손실 B", "회귀 C", "손실 C"], rows, [1.2, 3.2, 1, 1, 1, 1], {"left": [0, 1]}))
    add(("note", "주: 변수군에 속한 변수의 평균 |SHAP| 합을 전체 합으로 나눈 값이다. 묶음 기준은 변수 묶음(A·B·C)의 정의를, 정보 성격 기준은 정보가 나오는 단계를 따른다. 공모 과정 수요 정보는 공모가 수정률, 확약률, 기관 경쟁률, 일반청약 경쟁률, 밴드 상단 이상 신청 비율, 기관 배정 비율이다."))


def strategy_table() -> tuple[list[list[str]], dict]:
    rows, values = [], {}
    for feature_set, label in (("A", "A"), ("P", "P(청약 전)"), ("B", "B")):
        table = pd.read_csv(STRAT_DIR / f"strategy_{feature_set}_summary.csv")
        table = table[table.rule == "validation"].set_index("model")
        if not rows:
            first = table.iloc[0]
            values["all"] = first
            rows.append(["—", "전부 청약", f"{int(first.n)}", "0.0", "100.0", f"{first.mean_ret_all * 100:.1f}"])
        for key, name in (("logit", "로짓"), ("xgb", "XGBoost"), ("mars", "MARS")):
            if feature_set == "A" and key != "logit":
                continue
            r = table.loc[key]
            values[(feature_set, key)] = r
            rows.append([label, name, f"{int(r.n - r.n_flagged)}", f"{r.avoided_share * 100:.1f}",
                         f"{r.captured_share * 100:.1f}", f"{r.mean_ret_subscribed * 100:.1f}"])
    return rows, values


def strategy_blocks() -> None:
    add(("h2", "2.6. 투자 전략"))
    rows, v = strategy_table()
    main = [v[("P", k)] for k in ("logit", "xgb")]
    lo = lambda col: min(r[col] for r in main) * 100  # noqa: E731
    hi = lambda col: max(r[col] for r in main) * 100  # noqa: E731
    a, px, pm = v[("A", "logit")], v[("P", "xgb")], v[("P", "mars")]
    bx, bm = v[("B", "xgb")], v[("B", "mars")]
    add(("p", "표 17은 시간 순서 방식의 손실 분류 예측으로 손실이 예상되는 IPO에 청약하지 않는 전략의 결과이다. 원논문 Table 8의 지표인 피한 손실 비율(손실 IPO의 손실 금액 중 손실로 예측하여 피한 비율)과 포착 수익 비율(수익 IPO의 수익 금액 중 청약하여 얻은 비율)에 더해, 청약한 종목의 평균 첫날 수익률을 보고한다. 평균 수익률은 종목마다 같은 비중을 둔 단순 평균으로, 종목마다 같은 금액을 청약할 때의 종목당 수익률에 해당한다. "
                f"청약 전 묶음 P를 쓴 로짓과 XGBoost는 손실 금액의 {lo('avoided_share'):.0f}~{hi('avoided_share'):.0f}%를 피하면서 수익 금액의 {lo('captured_share'):.0f}~{hi('captured_share'):.0f}%를 포착하고, 청약한 종목의 평균 수익률은 전부 청약할 때의 {v['all'].mean_ret_all * 100:.1f}%에서 {lo('mean_ret_subscribed'):.1f}~{hi('mean_ret_subscribed'):.1f}%로 높아진다. "
                f"원논문의 전통 모형에 대응하는 묶음 A의 로짓은 더 많은 종목({int(a.n_flagged)}건)을 거르고도 손실 금액의 {a.avoided_share * 100:.0f}%만 피하며, 청약 종목의 평균 수익률도 {a.mean_ret_subscribed * 100:.1f}%로 묶음 P의 로짓·XGBoost({lo('mean_ret_subscribed'):.1f}~{hi('mean_ret_subscribed'):.1f}%)보다 약간 낮다."))
    add(("cap", "표 17.", "손실 예측에 따른 청약 회피 전략(시간 순서, 2017~2025년)."))
    add(("table", ["묶음", "모형", "청약 건수", "피한 손실 %", "포착 수익 %", "청약 종목 평균 수익률 %"],
         rows, [1.6, 1.6, 1.2, 1.3, 1.3, 2.0], {"left": [0, 1], "size": 16}))
    add(("note", f"주: 2017~2025년 602건(손실 IPO {int(v['all'].n_loss)}건)이다. 청약 건수는 손실로 예측하지 않은 종목 수이고, 판정 기준값은 표 10과 같다. 피한 손실 %와 포착 수익 %는 공모금액 × 첫날 수익률(공모주식 전부를 배정받아 상장일 종가에 판다고 가정한 상한값) 기준이다. 손실 IPO의 손실 합계는 {v['all'].total_loss:,.0f}억 원, 수익 IPO의 수익 합계는 {v['all'].total_gain:,.0f}억 원이다."))
    add(("p", f"원논문은 기존 변수의 로짓에서 전체 변수의 XGBoost로 바꾸면 피한 손실 비율이 44.3%에서 96.5%로, 포착 수익 비율이 82.3%에서 95.7%로 높아진다고 보고하였다. 본 연구에서도 묶음 A의 로짓에서 묶음 P의 XGBoost로 바꾸면 피한 손실 비율이 {a.avoided_share * 100:.1f}%에서 {px.avoided_share * 100:.1f}%로 높아지고 포착 수익 비율은 {a.captured_share * 100:.1f}%에서 {px.captured_share * 100:.1f}%로 비슷하게 유지된다. "
                f"일반청약 경쟁률을 포함한 묶음 B의 로짓도 P와 비슷한 결과를 보여, 청약 전에 알 수 있는 정보만으로 대부분의 성과를 얻을 수 있다. 다만 묶음 P의 MARS와 묶음 B의 XGBoost·MARS는 공모 규모가 매우 큰 소수 종목을 손실로 잘못 분류하여 포착 수익 비율이 {pm.captured_share * 100:.0f}%, {bx.captured_share * 100:.0f}%, {bm.captured_share * 100:.0f}%로 낮다. "
                "이처럼 금액 기준 비율은 공모 규모가 큰 몇 종목에 크게 좌우되므로, 전략의 실질적 효과는 청약 종목의 평균 수익률로 판단하는 것이 적절하다. "
                f"그런데 이 평균 수익률로 보면 묶음 A의 로짓({a.mean_ret_subscribed * 100:.1f}%)과 묶음 P의 로짓·XGBoost({lo('mean_ret_subscribed'):.1f}~{hi('mean_ret_subscribed'):.1f}%)의 차이는 {round(lo('mean_ret_subscribed'), 1) - round(a.mean_ret_subscribed * 100, 1):.1f}~{round(hi('mean_ret_subscribed'), 1) - round(a.mean_ret_subscribed * 100, 1):.1f}%포인트로 작다. "
                "전부 청약할 때보다 평균 수익률이 크게 높아지는 효과는 원논문 변수(수요예측에서 나오는 확약률과 공모가 수정률 포함)만으로도 대부분 얻어지며, 한국 수요 정보의 추가 효과는 주로 손실 금액을 피하는 데서 나타난다. 또한 이 결과는 공모주식 전부를 배정받거나 종목마다 같은 금액을 청약한다는 가정에 따른 것이다. 실제 일반청약에서는 경쟁률이 높을수록 배정 물량이 줄어들므로, 투자자가 실현하는 수익은 이보다 작다(4.3절)."))


VARIANT_LABELS = [("base", "기본"), ("no_stale", "재무 미해석 25건 제외"), ("no_financial", "금융업 제외"),
                  ("band_position", "공모가 수정률 → 밴드 내 위치"), ("kosdaq_only", "KOSDAQ만"),
                  ("no_hot", "2020~2021년 제외"), ("tuning200", "탐색 확대(RF 160, XGB 200)"),
                  ("period_pre_reform", "기본 모형, 제도 변경 전 상장"), ("period_post_reform", "기본 모형, 제도 변경 후 상장")]


def robustness_rows(task: str, feature_set: str = "B") -> list[list[str]]:
    metric = "r2" if task == "reg" else "auc"
    first = "ols" if task == "reg" else "logit"
    part = ROBUST[(ROBUST.task == task) & (ROBUST.set == feature_set)]
    rows = []
    for variant, label in VARIANT_LABELS:
        sub = part[part.variant == variant].set_index("model")
        if sub.empty:
            continue
        row = [label, f"{int(sub['n'].max())}"]
        for model in (first, "rf", "xgb"):
            if model not in sub.index:
                row.append("—")
                continue
            value, same = sub.loc[model, metric], sub.loc[model, "base_same"]
            show_same = variant != "base" and np.isfinite(same)
            row.append(f"{f3(value)} ({f3(same)})" if show_same else f3(value))
        rows.append(row)
    return rows


def rob(task: str, variant: str, model: str, column: str | None = None) -> float:
    metric = column or ("r2" if task == "reg" else "auc")
    row = ROBUST[(ROBUST.task == task) & (ROBUST.set == "B") & (ROBUST.variant == variant) & (ROBUST.model == model)]
    return float(row[metric].iloc[0])


def sensitivity_rows() -> list[list[str]]:
    """표 20: XGBoost 대 OLS(회귀, 시간 순서, 묶음 B) 검정의 의존 구조 민감도."""
    xs = sens("xgb")
    rows = []
    for lag in (0, 8, 15, 30, 60, 75):
        label = f"DM, 시차 {lag}" + (" (표 12 기본값)" if lag == 8 else "")
        rows.append([label, f"{f2(xs['lag'].loc[lag, 'dm_stat'])}", pv(xs['lag'].loc[lag, 'dm_p']), "—"])
    for blocking, label in (("month", "블록 부트스트랩, 상장 월"), ("year", "블록 부트스트랩, 상장 연도")):
        boot = xs["boot"].loc[blocking]
        rows.append([f"{label} ({int(boot['n_blocks'])}개 블록)", "—", pv(boot["boot_p"]), f"[{fci(boot['ci95_low'])}, {fci(boot['ci95_high'])}]"])
    rows.append(["연도별 부호 검정", f"{xs['better']}/{xs['years']}개 연도", pv(xs["sign_p"]), "—"])
    return rows


def robustness_blocks() -> None:
    add(("h2", "2.7. 강건성 분석"))
    four = ROBUST[(ROBUST.set == "B") & (ROBUST.model != "ens") & ROBUST.variant.isin(["no_stale", "no_financial", "band_position", "kosdaq_only"])]
    diff_r2 = (four[four.task == "reg"]["r2"] - four[four.task == "reg"]["base_same"]).abs().max()
    diff_auc = (four[four.task == "bin"]["auc"] - four[four.task == "bin"]["base_same"]).abs().max()
    add(("p", "표 18과 표 19는 표본과 변수를 바꾸어 묶음 B의 핵심 모형을 다시 추정한 결과이다. 변형마다 하이퍼파라미터를 다시 고르고, 표본을 줄인 변형은 같은 평가 종목에 대한 기본 모형의 값(괄호)과 비교한다. "
                f"재무 원문을 해석하지 못한 25건 제외, 금융업 제외, 공모가 수정률 대신 밴드 내 위치 사용, KOSDAQ 상장만 사용한 경우 모두 괄호 안 값과의 차이가 R² {diff_r2:.3f}, AUC {diff_auc:.3f} 이내이다. "
                f"2020~2021년 과열기를 학습과 평가에서 모두 뺀 경우에는 R²가 조금 낮아지는데(XGBoost {f3(rob('reg', 'no_hot', 'xgb'))}, 같은 종목의 기본 모형 {f3(rob('reg', 'no_hot', 'xgb', 'base_same'))}), 첫날 수익률의 변동이 큰 시기가 학습 자료에서 빠졌기 때문으로 보인다. AUC는 거의 같다."))
    add(("cap", "표 18.", "강건성 분석: 회귀의 표본 외 R²(시간 순서, 묶음 B)."))
    add(("table", ["변형", "평가 건수", "OLS", "랜덤포레스트", "XGBoost"], robustness_rows("reg"),
         [3.4, 1, 1.8, 1.8, 1.8], {"left": [0], "size": 16}))
    add(("cap", "표 19.", "강건성 분석: 손실 분류의 표본 외 AUC(시간 순서, 묶음 B)."))
    add(("table", ["변형", "평가 건수", "로짓", "랜덤포레스트", "XGBoost"], robustness_rows("bin"),
         [3.4, 1, 1.8, 1.8, 1.8], {"left": [0], "size": 16}))
    add(("note", "주: 괄호 안은 같은 평가 종목에 대한 기본 모형의 값이다. 표본을 줄인 변형은 평가 종목도 달라지므로 괄호 안 값과 비교한다. 탐색 확대는 랜덤포레스트·XGBoost만 다시 추정하였다. 제도 변경 전·후는 기본 모형의 예측을 2023년 6월 26일 전후 상장 종목으로 나누어 계산한 값이다. 2020~2021년 제외 변형의 검증 구간은 빈 연도를 건너뛴 최근 2개 연도이다."))
    tri = ROBUST[(ROBUST.task == "tri") & (ROBUST.model == "xgb")].set_index("variant")["balanced_accuracy"]
    add(("p", f"하이퍼파라미터 후보 수를 늘린 경우(랜덤포레스트 160개 조합 전부, XGBoost 200개)에도 성능은 오르지 않고 오히려 조금 낮아진다(XGBoost R² {f3(rob('reg', 'tuning200', 'xgb'))} 대 {f3(rob('reg', 'base', 'xgb'))}, AUC {f3(rob('bin', 'tuning200', 'xgb'))} 대 {f3(rob('bin', 'base', 'xgb'))}). 후보를 많이 시험할수록 2년 검증 구간에 우연히 잘 맞는 조합이 선택될 가능성이 커지기 때문으로 보인다. "
                f"기간별로 보면 기본 모형의 R²는 가격제한폭 확대 전 상장에서 {f3(rob('reg', 'period_pre_reform', 'xgb'))}, 확대 후 상장에서 {f3(rob('reg', 'period_post_reform', 'xgb'))}(XGBoost)로 낮아지지만, AUC는 {f3(rob('bin', 'period_pre_reform', 'xgb'))}와 {f3(rob('bin', 'period_post_reform', 'xgb'))}로 비슷하다. "
                f"3구간 분류의 경계를 처음 설정한 100%로 바꾸면 XGBoost의 균형 정확도가 {f3(tri['tri100'])}로 50% 경계({f3(tri['base'])})보다 낮다."))
    add(("h3", "2.7.1. 보조 분석: 유의성 검정의 의존 구조"))
    xs = sens("xgb")
    lag_p = xs["lag"]["dm_p"]
    add(("p", f"표 20은 회귀에서 XGBoost가 OLS보다 유의하게 낫다는 표 12의 결과가 오차의 의존 구조 가정에 얼마나 민감한지 확인한 것이다. 저장된 표본 외 예측값을 그대로 쓰고 검정 방식만 바꾸었다. "
                f"Newey–West 시차를 0, 8, 15, 30, 60, 75로 바꾸어도 p값은 {lag_p.min():.3f}~{lag_p.max():.3f}로 5% 수준에서 유의하고, 상장 월 단위로 묶은 블록 부트스트랩에서도 유의하다({pv(xs['boot'].loc['month', 'boot_p'])}). "
                f"그러나 상장 연도 단위로 묶으면 {pv(xs['boot'].loc['year', 'boot_p'])}로 5% 수준에서 유의하지 않다. 연도별로는 9개 연도 중 {xs['better']}개 연도에서 OLS보다 오차가 작았으나(부호 검정 {pv(xs['sign_p'])}), OLS 대비 오차 감소분의 {xs['share_2020_2024'] * 100:.0f}%가 2020년과 2024년 두 해에서 나왔다. "
                "연도 블록은 9개뿐이어서 이 검정은 대략적인 근사이지만, 같은 해 상장 종목이 오차를 공유한다고 보면 머신러닝의 회귀 우위는 통계적으로 확실하다고 하기 어렵다."))
    add(("cap", "표 20.", "회귀 XGBoost 대 OLS 검정의 의존 구조 민감도(시간 순서, 묶음 B)."))
    add(("table", ["검정 방식", "통계량", "p값", "평균 차이 95% 구간"], sensitivity_rows(),
         [4.0, 1.8, 1.8, 2.8], {"left": [0], "size": 16}))
    add(("note", "주: 통계량은 DM 검정에서는 DM 통계량(양수이면 XGBoost의 오차가 OLS보다 작다), 부호 검정에서는 XGBoost의 오차가 더 작은 연도 수이다. 블록 부트스트랩은 OLS 대비 제곱오차 감소분의 평균을 블록 단위로 복원 추출한 것(10,000회)이며, 구간은 그 평균의 95% 백분위 구간이다. 부호 검정은 연도 평균 제곱오차가 OLS보다 작은 연도 수에 대한 양측 이항 검정이다."))

def year_2023() -> dict:
    """2023년 과소 예측(시간 순서, 묶음 B, XGBoost)."""
    from sklearn.metrics import r2_score

    predictions = pd.read_csv(MODELS_DIR / "time_reg_B_predictions.csv", dtype={"stock_code": str})
    dates = DATA.set_index("stock_code")["listing_date"]
    xgb = predictions[predictions["model"] == "xgb"].copy()
    xgb["date"] = dates.loc[xgb["stock_code"]].to_numpy()
    y23, y22 = xgb[xgb["year"] == 2023], xgb[xgb["year"] == 2022]
    first, second = y23[y23["date"] < "2023-06-26"], y23[y23["date"] >= "2023-06-26"]
    return {"actual": y23["y"].mean(), "predicted": y23["prediction"].mean(), "actual_2022": y22["y"].mean(),
            "n1": len(first), "r1": r2_score(first["y"], first["prediction"]),
            "n2": len(second), "r2": r2_score(second["y"], second["prediction"])}


def discussion_blocks() -> None:
    add(("h1", "3. 논의"))
    add(("h2", "3.1. 원논문 결과와의 차이"))
    add(("p", f"원논문의 가장 두드러진 결과인 XGBoost의 표본 외 R² 0.804와 AUC 0.960(기존 변수 16개 기준)은 한국 자료에 같은 틀을 적용한 본 연구에서는 나타나지 않았다. 원논문의 기존 변수에 대응하는 묶음 A에서 XGBoost는 다른 모형과 비슷하거나 낮았고(표 7, 표 9), 한국 수요 정보를 더한 묶음 B에서도 R²는 {f3(V('time', 'reg', 'B', 'xgb', 'r2'))}(시간 순서)~{f3(V('random', 'reg', 'B', 'xgb', 'r2'))}(무작위 분할), AUC는 {f3(V('time', 'bin', 'B', 'xgb', 'auc'))}~{f3(V('random', 'bin', 'B', 'xgb', 'auc'))} 수준이었다. "
                "원논문 XGBoost는 표본 내 R²(0.811)와 표본 외 R²(0.804)가 거의 같지만, 원논문의 랜덤포레스트·kNN과 본 연구의 XGBoost는 표본 내외 차이가 크다(표 8). 원논문 XGBoost를 제외하면 두 연구의 모형별 성능은 비슷한 범위에 있어(그림 3), 두 연구의 차이는 XGBoost 한 모형에 집중되어 있다."))
    add(("p", "이 차이의 원인은 원논문의 자료 없이 확정할 수 없으나 네 가지 후보를 들 수 있다. 첫째, 원논문의 기관 보유 변수는 상장 후 첫 분기 말의 기관 보유 비율로, 예측 시점에는 알 수 없는 상장 후 정보를 포함한다. 본 연구는 같은 개념을 상장 전에 공시되는 확약률로 측정하였다. 둘째, 한국은 상장일 가격제한폭이 있고 공모가 결정과 배정 제도가 미국과 다르다. 셋째, 본 연구의 표본은 942건으로 원논문(4,980건)의 5분의 1 수준이어서, 유연한 모형이 학습할 수 있는 정보가 적다. "
                "넷째, 본 연구의 원논문 변수(묶음 A)에는 원논문의 기존 변수 가운데 중요도 2위인 주관사 대리인 변수와 주관사 평판, 광고비, 소송위험이 빠져 있어(2.1.3절), 원논문의 변수 체계가 그대로 옮겨지지 않았다. 따라서 차이의 일부는 시장의 차이가 아니라 본 연구 설계의 차이에서 왔을 수 있다. 원인이 무엇이든, 본 연구의 결과는 머신러닝 모형의 성능이 평가 방식과 변수의 시점 규칙에 따라 크게 달라질 수 있음을 보여 준다."))

    add(("h2", "3.2. 공모 과정 수요 정보의 역할"))
    xp, xb_ = V("time", "reg", "P", "xgb", "r2"), V("time", "reg", "B", "xgb", "r2")
    ap, ab_ = V("time", "bin", "P", "xgb", "auc"), V("time", "bin", "B", "xgb", "auc")
    add(("p", "한국 공모 과정의 수요 정보는 첫날 수익률 예측에 가장 크게 기여한다. 묶음 B는 A보다 모든 모형에서 유의하게 낫고(표 14), SHAP 상위 5개 변수 가운데 공모 규모를 뺀 4개가 수요예측과 청약의 결과이며(표 15), 수요 정보가 중요도의 60% 이상을 차지한다(표 16). 다만 수요 정보는 나오는 시점에 따라 성격이 다르므로 나누어 해석할 필요가 있다."))
    add(("p", f"확약률, 기관 경쟁률, 밴드 상단 이상 신청 비율은 공모가가 정해지기 전 수요예측에서 나온다. 이 변수들의 예측력은 정보 수집 이론과 부분조정 현상{C('bs', 'hanley')}, 즉 수요예측에서 드러난 기관의 사적 정보가 공모가에 일부만 반영되고 나머지가 첫날 수익률로 나타난다는 설명과 일치한다. "
                "특히 의무보유확약은 기관이 배정받은 주식을 일정 기간 팔지 않겠다는, 가격 하락의 위험을 지는 약속이므로 단순한 낙관보다 기업에 대한 사적 정보를 반영한다는 해석과 더 잘 맞는다. 다만 확약에는 배정을 더 받는다는 보상도 따르므로(1.3.3절) 확약률을 순수한 정보 신호라고 단정할 수는 없다. "
                "원논문에서 1위였던 공모가 수정률이 본 연구에서 중위권(회귀 7위, 손실 분류 10위)에 머문 것도 같은 맥락에서 해석할 수 있다. 미국에서는 공모가 수정률이 관측되지 않는 수요를 대신 반영하지만, 한국에서는 수정의 원인인 수요 자체(경쟁률, 신청 가격 분포, 확약)가 공시되므로 모형이 그 정보를 직접 쓴다."))
    add(("p", "반면 중요도 1위인 일반청약 경쟁률은 공모가가 확정된 뒤에 형성되므로, 주관사가 이 정보를 공모가에 덜 반영했다는 부분조정 해석은 적용되지 않는다. 개인투자자는 청약 전에 공시되는 수요예측 결과(기관 경쟁률, 확약률)를 보고 청약 여부를 정하므로, 일반청약 경쟁률은 기관이 드러낸 정보를 상당 부분 다시 담은 변수로 볼 수 있다. "
                f"이는 뒤의 투자자가 앞선 투자자의 행동을 보고 따라가는 정보 연쇄{C('welch')}와 같은 구조이다. 실제로 일반청약 경쟁률만 뺀 청약 전 묶음 P의 성능은 B와 큰 차이가 없다(XGBoost 회귀 R² {f3(xp)} 대 {f3(xb_)}, 손실 AUC {f3(ap)} 대 {f3(ab_)}, 표 7, 표 9). P와 B의 차이는 회귀에서 SVR을 빼면 유의하지 않고, 손실 분류의 AUC에서는 로짓 등 일부 모형에서만 B가 유의하게 낫다(표 14). "
                "SHAP은 여러 변수가 함께 담은 정보의 기여를 그중 한 변수에 몰아줄 수 있으므로, 일반청약 경쟁률이 1위라는 결과가 이 변수만의 고유한 정보가 크다는 뜻은 아니다. "
                f"한편 일반청약 경쟁률에는 개인투자자의 관심과 낙관도 담긴다{C('derrien', 'lns2006')}. 청약에 몰린 투자자의 열기가 상장일 매수로 이어진다는 해석도 결과와 맞으며, 본 연구의 자료로는 두 해석을 구분할 수 없다."))
    add(("p", "다만 두 가지 단서가 있다. 첫째, 원논문에서 중요도 2위였던 주관사 대리인 변수를 쓰지 않았다. 주관사 정보가 있었다면 묶음 A의 성능이 높아져 B와 A의 격차가 줄었을 수 있으므로, 이 격차는 수요 정보 기여의 상한으로 보아야 한다. 둘째, 묶음 A에도 확약률과 공모가 수정률이라는 수요예측 정보가 들어 있어, 묶음 기준 비교는 원논문 변수와 한국 수요 정보를 완전히 분리하지 못한다. 표 16에서 정보 성격 기준의 비중을 함께 제시한 이유이다."))

    add(("h2", "3.3. 머신러닝 우위의 크기"))
    gap = round(V("time", "reg", "B", "xgb", "r2"), 3) - round(V("time", "reg", "B", "ols", "r2"), 3)  # 표 7의 반올림 값으로 계산
    xs = sens("xgb")
    add(("p", f"머신러닝 모형의 우위는 있더라도 작고 고르지 않다. 회귀에서 XGBoost는 OLS보다 오차가 작았으나 R² 차이는 {gap:.3f}이고(묶음 B, 표 7), 이 차이는 종목 단위 검정에서는 5% 수준에서 유의하지만 상장 연도 단위로 묶은 검정에서는 유의하지 않다(표 12, 표 20). "
                f"XGBoost는 9개 연도 중 {xs['better']}개 연도에서 OLS보다 나았으나, 오차 감소분의 {xs['share_2020_2024'] * 100:.0f}%가 2020년과 2024년 두 해에서 나왔다. 랜덤포레스트, MARS, SVR은 OLS와 구별되지 않았다. 손실 분류에서는 어떤 모형도 로짓보다 유의하게 낫지 않았고(표 13), 원논문 변수만 쓴 묶음 A에서는 오히려 OLS의 R²가 가장 높았다. "
                f"트리 모형의 표본 내 R²는 0.7을 넘지만 표본 외 R²는 0.35 안팎이어서(표 8), 942건 규모에서는 유연성이 과적합으로 이어지기 쉽다. 하이퍼파라미터 후보를 10배로 늘려도 성능이 오르지 않은 것(표 18, 표 19)도 같은 맥락이다."))
    add(("p", "SHAP 의존성 그림(그림 4)은 주요 변수의 효과가 특정 구간에 몰린 임계값 형태임을 보여 준다. 머신러닝의 작은 우위가 이러한 비선형성에서 나왔을 가능성이 있으나, 선형 모형에 구간 더미나 스플라인 항을 넣어 비교하지는 않았으므로 확인된 것은 아니다. 경쟁률처럼 분포가 한쪽으로 치우친 변수를 로그로 변환하면 선형 모형도 이 관계의 상당 부분을 근사할 수 있어 격차가 작게 나타났을 수 있다. "
                "실무적으로 손실 여부를 가리는 목적에서는 해석이 쉬운 로짓과 머신러닝 모형이 통계적으로 구별되지 않았고, 수익률의 크기를 예측하는 데에서는 XGBoost가 작은 이점을 보였으나 그 이점은 연도에 따라 고르지 않았다."))

    add(("h2", "3.4. 2023년 예측 실패와 시장 수준의 변화"))
    y = year_2023()
    add(("p", f"2023년에는 모든 모형의 R²가 음수였다(그림 2). 2023년 평균 첫날 수익률은 {y['actual'] * 100:.1f}%로 2022년({y['actual_2022'] * 100:.1f}%)의 두 배를 넘었지만, XGBoost의 예측 평균은 {y['predicted'] * 100:.1f}%에 그쳐 수익률 수준 자체를 낮게 예측하였다. "
                f"가격제한폭이 넓어지기 전인 상반기 상장 {y['n1']}건에서도 R²가 {f2(y['r1'])}로 하반기 {y['n2']}건의 {f2(y['r2'])}보다 낮았다. 두 구간의 표본이 작아 단정할 수는 없으나, 이 결과는 실패가 가격제한폭 변경만으로 생긴 것은 아니며 2022년 침체 이후 시장 전체의 반등이 함께 작용했을 가능성을 시사한다. 또한 하반기에는 가격제한폭 확대와 같은 해 7월부터 적용된 수요예측 제도 변경(1.3.3절)이 겹쳐 있어, 두 제도 변화의 영향을 나누어 볼 수 없다."))
    add(("p", f"기간별 성능(표 18, 표 19)도 같은 모습을 보인다. 가격제한폭 확대 이후 R²는 낮아졌지만 AUC는 유지되었다. 상장 전 정보는 같은 시기 종목들 사이의 상대적 순위(어느 종목이 더 오르고 어느 종목이 손실을 볼지)는 꾸준히 맞히지만, 시장 전체의 수익률 수준이 바뀌는 것은 맞히지 못한다. 손실 분류와 순위 기반 지표가 회귀보다 안정적인 이유이며, 시장 수준의 변화를 반영하는 방법은 향후 과제로 남는다."))

    add(("h2", "3.5. 종합적 논의"))
    add(("p", f"연구 문제별로 정리하면 다음과 같다. 연구 문제 1에 대해, 원논문의 기존 변수를 한국 자료로 구성한 묶음 A는 시간 순서 방식에서 R² {span('reg', 'time', 'A', 'r2')}, 손실 AUC {span('bin', 'time', 'A', 'auc')}로 일정한 예측력이 있으나 원논문의 XGBoost 수준에는 미치지 못한다. "
                f"연구 문제 2에 대해, 수요 정보를 더하면 XGBoost의 R²가 {f3(V('time', 'reg', 'A', 'xgb', 'r2'))}에서 {f3(V('time', 'reg', 'B', 'xgb', 'r2'))}로, 로짓의 AUC가 {f3(V('time', 'bin', 'A', 'logit', 'auc'))}에서 {f3(V('time', 'bin', 'B', 'logit', 'auc'))}로 높아지며 이 개선은 모든 모형에서 유의하다. "
                "연구 문제 3에 대해, 머신러닝의 우위는 회귀에서 XGBoost에 한해 작게 나타나지만 상장 연도 단위로 묶은 검정에서는 유의하지 않고, 손실 분류에서는 나타나지 않는다. 연구 문제 4에 대해, 일반청약 경쟁률, 밴드 상단 이상 신청 비율, 확약률, 공모 규모, 기관 경쟁률이 예측에 가장 크게 기여하며 관계는 임계값 형태의 비선형이다. "
                "연구 문제 5에 대해, 청약 전 정보로 만든 손실 예측은 전량 배정 가정의 상한 기준으로 손실 금액의 대부분을 피하면서 수익의 대부분을 유지하고, 청약 종목의 평균 수익률을 높인다. 다만 평균 수익률을 높이는 효과의 대부분은 원논문 변수만으로도 얻어진다."))
    add(("p", "종합하면, 한국 IPO의 첫날 수익률 예측에는 공모 과정에서 드러나는 투자자 수요 정보가 가장 크게 기여하며, 이 정보가 있으면 비교적 단순한 모형으로도 상당한 예측이 가능하다. 다만 기관의 수요에는 기업에 대한 판단이 담겨 있으므로, 수요 변수의 기여가 크다는 결과가 기업 특성이 첫날 수익률과 무관하다는 뜻은 아니다. 반면 머신러닝 모형이 기존 모형을 크게 앞선다는 원논문의 결론은 시간 순서 평가와 통계적 검정을 거친 한국 자료에서는 제한적으로만 확인된다."))


def conclusion_blocks() -> None:
    add(("h1", "4. 결론 및 토론"))
    add(("h2", "4.1. 연구 결과 요약"))
    rows, v = strategy_table()
    px = v[("P", "xgb")]
    add(("p", f"본 연구는 2010~2025년 KOSPI·KOSDAQ 신규상장 {len(DATA)}건에 Colak 등{C('colak')}의 머신러닝 예측 체계를 적용하여, 원논문 변수와 한국 공모 과정의 수요 정보가 상장 첫날 수익률을 얼마나 예측하는지를 시간 순서 표본 외 평가와 유의성 검정으로 비교하였다. "
                f"원논문 변수만으로는 예측력이 제한적이었고(시간 순서 R² {f3(V('time', 'reg', 'A', 'ols', 'r2'))} 이하), 수요예측과 청약 정보를 더하면 XGBoost의 R²가 {f3(V('time', 'reg', 'B', 'xgb', 'r2'))}, 손실 AUC가 {f3(V('time', 'bin', 'B', 'xgb', 'auc'))}로 높아졌다. 이 개선은 모든 모형에서 유의하였으나 요약재무에서 만든 재무 변수 9개의 추가 기여는 없었다. "
                "회귀에서 XGBoost는 OLS보다 오차가 작았으나 그 차이는 작고, 상장 연도 단위로 묶은 검정에서는 5% 수준에서 유의하지 않았다. 손실 분류에서는 로짓과 구별되지 않았다. 일반청약 경쟁률, 밴드 상단 이상 신청 비율, 확약률이 예측에 가장 크게 기여하였다. "
                f"공모주식 전부를 배정받는다는 상한 가정에서, 청약 전에 알 수 있는 정보만으로도 손실 금액의 {px.avoided_share * 100:.0f}%를 피하고 종목마다 같은 금액을 청약한 종목의 평균 첫날 수익률을 {v['all'].mean_ret_all * 100:.1f}%에서 {px.mean_ret_subscribed * 100:.1f}%로 높일 수 있었다. 한국 자료에 같은 틀을 적용했을 때 원논문 XGBoost 수준의 성능은 나타나지 않았다."))
    add(("h2", "4.2. 연구의 의의"))
    add(("p", "본 연구의 의의는 세 가지이다. 첫째, 원논문의 분석 틀(일곱 가지 모형, 손실 분류와 회귀, 유의성 검정, 변수 중요도, 투자 전략)을 유지한 채 한국 공모 과정에서 상장 전에 공개되는 수요 정보의 예측 기여를 정량화하였다. "
                "둘째, 미래 정보를 차단한 시간 순서 평가, 같은 종목에 대한 대응 검정, 표본 내외 비교로 머신러닝 우위의 크기를 보수적으로 평가하고, 무작위 분할 평가가 성능을 높게 보여 줄 수 있음을 보였다. "
                "셋째, 모든 변수를 상장 전 공시 원문에서 직접 추출하고 청약 시점에 알 수 있는 정보만으로 만든 예측의 성과를 제시하여, 공모주 투자 판단에 활용할 수 있는 근거를 마련하였다."))
    add(("h2", "4.3. 연구의 한계"))
    for text in LIMITATIONS:
        add(("p", text))
    add(("h2", "4.4. 향후 연구 방향"))
    add(("p", "향후 연구에서는 첫째, 과거 주관 실적이나 주관 IPO의 사후 성과로 한국 주관사의 평판·대리인 변수를 구성하여 원논문의 기존 변수 체계를 완전하게 재현하고, 수요 정보의 추가 기여를 다시 평가할 필요가 있다. "
                "둘째, 원논문의 회계 신호에 대응하도록 증권신고서의 재무제표 원문과 위험요소·사업 내용 텍스트에서 변수를 추출하여 재무·텍스트 정보의 예측력을 검토할 수 있다. "
                "셋째, 가격제한폭 확대 이후 표본이 쌓이면 제도 변경 후 구간만으로 학습한 모형을 평가하고, 시장 수준의 변화를 반영하는 방법(예: 직전 IPO 수익률의 가중치 조정, 확률 보정)을 비교할 수 있다. "
                "넷째, 실제 배정 규칙(균등·비례 배정)과 청약증거금의 기회비용을 반영하여 개인 투자자가 실현할 수 있는 청약 전략의 성과를 평가하는 것도 의미가 있다. "
                "다섯째, 기관 경쟁률이나 확약률의 기준값만으로 청약 여부를 정하는 단순 규칙과 머신러닝 전략을 같은 시간 순서 틀에서 비교하면, 실무에서 머신러닝이 더하는 가치를 더 분명히 알 수 있다. "
                "여섯째, 본 연구가 쓴 변수는 모두 공개 정보이므로, 이를 활용하는 투자자가 늘면 그 행동이 경쟁률과 첫날 가격에 먼저 반영되어 예측력이 달라질 수 있다. 최근 연도의 성능 추이를 계속 점검할 필요가 있다."))
    add(("ack", "본 연구의 분석 코드 작성과 원고 정리에는 생성형 AI 도구(Anthropic Claude)를 활용하였으며, 분석 설계와 결과 해석, 최종 원고의 책임은 저자에게 있다.", "생성형 AI 활용: "))


LIMITATIONS = [
    "1. 원논문의 기존 변수 가운데 주관사 대리인 변수와 주관사 평판, 광고비, 소송위험을 사용하지 않았다. 특히 주관사 대리인 변수는 원논문에서 변수 중요도 2위였다. 주관사 정보는 수요예측 결과와 관련될 수 있으므로, 이 변수들이 묶음 A에 있었다면 A의 성능이 높아져 묶음 B와 A의 격차가 줄었을 수 있다. 따라서 본 연구의 B와 A의 격차는 수요 정보의 추가 기여에 대한 상한으로 해석해야 한다.",
    f"2. 일부 원논문 변수는 다른 정보로 대체하였다. 기관 보유는 의무보유확약률로 측정하였는데, 확약률은 공시가 본격화된 2014년 무렵 이전에 결측이어서 전체의 {DATA['lockup_ratio'].notna().mean() * 100:.0f}%만 관측된다. 현금흐름 변동성은 영업이익 변동성으로 대체하였고, 두 변동성 변수는 2~3개 연간 관측치로 계산하였다. 업력은 법인 설립일 기준이라 지주회사나 분할 신설법인의 실제 영업 기간보다 짧을 수 있다.",
    f"3. 공시 원문의 양식 차이로 유통가능 물량 비율은 {DATA['tradable_ratio'].notna().mean() * 100:.0f}%의 종목에서만 추출되었고, 밴드 상단 이상 신청 비율은 2018~2024년 공시 양식에서 '상위 75% 초과~100%' 구간 전체를 상단 신청으로 보는 근사이다.",
    "4. 재무 변수는 요약재무에서 만든 9개로, 원논문의 Compustat 회계 신호 847개와 규모가 다르다. 재무 변수의 추가 기여가 없다는 결론은 이 9개 요약 변수에 한정된다.",
    "5. 일부 분석 설정은 초기 결과를 본 뒤 정하였다. 3구간 분류의 경계를 100%에서 50%로 바꾸었고, MARS의 최대 항 수 후보에 3을 추가하였으며, 랜덤포레스트와 XGBoost 예측의 평균은 결과를 본 뒤 함께 보고하기로 하였다가 XGBoost와 차이가 없어 보고하지 않기로 하였다(2.2.3절). 3구간 경계의 영향을 보이기 위해 100% 경계 결과를 강건성 분석에 함께 보고하였다.",
    "6. 모형 쌍별 유의성 검정의 p값은 다중 비교를 보정하지 않은 값이다. 해석은 머신러닝 모형 대 OLS·로짓, 변수 묶음 간 비교처럼 미리 정한 비교를 중심으로 하였다. 또한 종목 단위 DM 검정은 같은 해 상장 종목이 공유하는 오차를 일부만 반영하며, 오차를 상장 연도 단위로 묶으면 XGBoost 대 OLS의 회귀 우위는 5% 수준에서 유의하지 않다(표 20).",
    "7. 트리 모형은 결측을 그대로 쓰고 그 밖의 모형은 업종 중앙값으로 대체하였으며, 결측 여부를 나타내는 변수는 넣지 않았다. 확약률이나 유통가능 물량 비율처럼 결측이 공시 시기와 양식에 따라 생기는 변수에서는 모형 간 비교에 결측 처리 방식의 차이가 섞일 수 있다.",
    "8. 하이퍼파라미터는 모형마다 무작위로 뽑은 20개 조합에서 골랐고, 주 결과는 한 번의 추출에 따른 것이다. 탐색을 넓히면 성능이 오히려 조금 낮아졌으므로(표 18, 표 19) 조합 추출에 따른 성능 변동이 모형 간 차이와 비슷한 크기일 수 있으나, 그 변동 폭은 따로 보고하지 않았다.",
    "9. 표본 기간 중 일반청약 배정 방식과 수요예측 제도가 바뀌었으나(1.3.3절), 가격제한 제도 더미 외에는 이 변화를 별도 변수로 통제하지 않았다.",
    "10. 투자 전략의 금액은 공모주식 전부를 배정받아 상장일 종가에 판다고 가정한 상한값이며, 금액 기준 비율은 공모 규모가 큰 소수 종목에 크게 좌우된다. 평균 수익률은 종목마다 같은 금액을 청약한다고 가정한 값이다. 실제 개인 투자자의 배정 물량, 균등배정 제도, 청약증거금의 기회비용, 거래비용은 반영하지 않았다.",
    "11. 시간 순서 평가의 표본은 9개 연도 602건이며, 가격제한폭이 확대된 2023년 6월 이후 표본은 짧다. 또한 원논문과 표본 규모, 시장, 기간, 변수 구성이 달라 두 연구의 수치를 직접 비교하는 데에는 한계가 있다.",
    "12. SHAP 중요도와 의존성 그림은 모형의 예측에 대한 각 변수의 기여를 나타낼 뿐, 변수가 첫날 수익률에 미치는 인과 효과를 뜻하지 않는다. 여러 변수가 같은 정보를 함께 담을 때 SHAP은 그 기여를 일부 변수에 몰아줄 수 있다.",
]

def abstracts() -> tuple[str, str]:
    _, v = strategy_table()
    px = v[("P", "xgb")]
    a_max = results("time", "reg", "A")["r2"].reindex(SEVEN["reg"]).max()
    xb, ab = V("time", "reg", "B", "xgb", "r2"), V("time", "bin", "B", "xgb", "auc")
    avoided, before, after = px.avoided_share * 100, v["all"].mean_ret_all * 100, px.mean_ret_subscribed * 100
    ko = (f"공모주의 상장 첫날 수익률은 평균과 변동성이 모두 커서, 이를 정확히 예측하는 것이 투자 판단에 중요하다. 본 연구는 Colak 등(2025)의 머신러닝 예측 체계를 2010~2025년 KOSPI·KOSDAQ 신규상장 {len(DATA)}건에 적용하여, 원논문 변수와 한국 공모 과정에서 상장 전에 공개되는 수요 정보(수요예측 경쟁률, 일반청약 경쟁률, 의무보유확약률 등)의 예측력을 비교하였다. "
          "모든 변수는 상장 전 공시 원문에서 추출하였고, 예측 연도 이전 자료로만 학습하는 시간 순서 방식(2017~2025년 602건)으로 OLS·로지스틱 회귀, Elastic Net, MARS, 서포트 벡터 머신, kNN, 랜덤포레스트, XGBoost를 평가하였다. "
          f"시간 순서 평가에서 원논문 변수만으로는 표본 외 R²가 {a_max:.3f} 이하였으나, 수요 정보를 더하면 XGBoost의 R²가 {xb:.3f}, 손실 분류 AUC가 {ab:.3f}로 높아졌고 이 개선은 모든 모형에서 유의하였다. 요약재무에서 만든 재무 변수 9개는 예측력을 더하지 못하였다. "
          "회귀에서 XGBoost는 OLS보다 오차가 작았으나 그 차이는 작고 상장 연도 단위로 묶은 검정에서는 유의하지 않았으며, 손실 분류에서는 로지스틱 회귀와 구별되지 않았다. SHAP 분석에서는 일반청약 경쟁률, 밴드 상단 이상 신청 비율, 확약률의 예측 기여가 가장 컸고 그 관계는 특정 값을 넘을 때 효과가 급격히 커지는 임계값(threshold) 형태였다. "
          f"공모주식 전부를 배정받고 종목마다 같은 금액을 청약한다는 상한 가정에서, 청약 전에 알 수 있는 정보만으로도 손실 금액의 {avoided:.0f}%를 피하고 청약 종목의 평균 첫날 수익률을 {before:.1f}%에서 {after:.1f}%로 높일 수 있었다. 한국 자료에 같은 틀을 적용했을 때 원논문 XGBoost 수준의 성능은 나타나지 않았다.")
    en = ("First-day returns of Korean IPOs are large and volatile. "
          f"This study applies the machine-learning framework of Colak et al. (2025) to {len(DATA)} IPOs listed on KOSPI and KOSDAQ in 2010–2025 and compares the original predictors with demand information made public before listing in the Korean offering process, such as bookbuilding and retail subscription ratios and lock-up commitments. "
          "All predictors were extracted from pre-listing filings, and seven models, from OLS and logistic regression to XGBoost, were evaluated with a time-ordered out-of-sample design (602 IPOs, 2017–2025). "
          f"In the time-ordered evaluation, the original predictors yield an R² of at most {a_max:.3f}, whereas adding demand information raises the R² of XGBoost to {xb:.3f} and its loss-detection AUC to {ab:.3f}; the improvement is significant for every model, and nine summary financial variables add nothing. "
          "XGBoost beats OLS only modestly, and not significantly in a block bootstrap by listing year; in loss detection it is indistinguishable from logistic regression. "
          "Retail subscription, bids at or above the top of the price range, and lock-up commitments contribute most to the predictions, with threshold-shaped effects. "
          f"Under upper-bound assumptions of full allocation and an equal amount per IPO, a loss filter using only pre-subscription information avoids {avoided:.0f}% of the loss amount and raises the average first-day return of subscribed IPOs from {before:.1f}% to {after:.1f}%. "
          "The XGBoost performance reported in the original study does not appear when the same framework is applied to Korean data.")
    return ko, en


intro_blocks()
data_blocks()
method_blocks()
performance_blocks()
significance_blocks()
importance_blocks()
strategy_blocks()
robustness_blocks()
discussion_blocks()
conclusion_blocks()

# 숫자 뒤 조사: 자동으로 넣은 수치의 마지막 숫자 발음에 맞춘다(0·3·6은 받침, 1·7·8은 ㄹ받침, 2·4·5·9는 받침 없음).
_BATCHIM, _RIEUL = set("013678"), set("178")
_PARTICLE = re.compile(r"(\d)(이었다|였다|으로|로|이|가|은|는|을|를|과|와)(?=[\s,.)\]])")


def fix_particles(text: str) -> str:
    def choose(match: re.Match) -> str:
        digit, particle = match.group(1), match.group(2)
        has = digit in _BATCHIM
        if particle in ("으로", "로"):
            return digit + ("로" if (not has or digit in _RIEUL) else "으로")
        pairs = {("이", "가"): has, ("은", "는"): has, ("을", "를"): has, ("과", "와"): has, ("이었다", "였다"): has}
        for (with_batchim, without), flag in pairs.items():
            if particle in (with_batchim, without):
                return digit + (with_batchim if flag else without)
        return match.group(0)
    return _PARTICLE.sub(choose, text)


_TEXT_KINDS = {"p", "li", "note", "cap", "figcap", "ack"}
BLOCKS[:] = [tuple(fix_particles(x) if (i > 0 and isinstance(x, str) and block[0] in _TEXT_KINDS) else x
                   for i, x in enumerate(block)) for block in BLOCKS]
ABSTRACT_KO, ABSTRACT_EN = abstracts()
ABSTRACT_KO = fix_particles(ABSTRACT_KO)


def reference_blocks() -> None:
    add(("refhead", "참고 문헌"))
    for number, key in enumerate(_order, start=1):
        add(("ref", f"[{number}] {REFERENCES[key]}"))


reference_blocks()
