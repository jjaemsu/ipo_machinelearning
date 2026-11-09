contract_role: methodology

## Dimension Scores

### D1: methodology_rigor
score: warn
trigger: "a headline comparison is reported without sensitivity to the dependence or variance choices behind its p-value"

### D2: domain_accuracy
score: not_assessed

### D3: argumentative_coherence
score: warn
trigger: "a conclusion goes beyond what the reported statistics license, such as reading non-significance as equivalence or predictive importance as explanation"

### D4: cross_disciplinary_relevance
score: not_assessed

### D5: writing_and_structure
score: not_assessed

### D6: venue_fit_and_contribution
score: not_assessed

## Review Body

평가 설계의 골격은 이 크기의 연구로서는 드물게 단단하다. 예측 연도마다 학습·검증·최종 적합을 분리하고, 결측 대체 기준·윈저라이즈 분위수·표준화·손실 판정 기준값까지 모두 학습 또는 검증 구간에서만 정한다. 시장 과열도와 기관 보유처럼 원논문 변수에 섞여 있던 상장 후 정보를 상장 전 정보로 바꾼 것도 맞는 방향이다. 미래 정보가 섞였다고 볼 근거는 찾지 못했으므로 D1은 block이 아니다. 무작위 분할 결과를 함께 실어 시간 순서 평가보다 R²가 체계적으로 높게 나온다는 점을 보인 것은 이 논문의 방법론적 기여 가운데 하나다.

D1을 warn으로 매긴 이유는 세 결론 가운데 하나, "머신러닝은 회귀에서 OLS보다 작지만 유의하게 낫다"가 기대는 검정의 근거가 약하기 때문이다. 이 결론은 표 12의 두 값(XGBoost DM 2.13, p = 0.033; 앙상블 2.11, p = 0.035)에 기대며, 두 p값은 상장일 순으로 늘어놓은 602건에 시차 ⌊602^(1/3)⌋ = 8의 Newey–West 분산을 적용해 얻었다. 그런데 3.4절이 보여 주듯 오차에는 연도 단위의 공통 성분이 있다. 2023년에는 모든 모형이 수익률 수준을 함께 낮게 예측했다. 연간 60~75건이 상장되므로 시차 8은 몇 주 분량의 의존만 덮는다. 손실 차이 d에서 공통 성분이 상당 부분 상쇄될 수는 있지만, 상쇄되는지는 확인되지 않았다. 시차를 늘리거나 월·연 단위 블록 부트스트랩으로 바꾸면 이 두 p값이 5% 경계를 넘을 수 있고, 그러면 요약과 4.1절의 결론 하나가 바뀐다. 연도별 비교도 같은 쪽을 가리킨다. 본문은 XGBoost가 9개 연도 중 7개에서 OLS보다 높다고 쓰는데, 이를 연도 단위 부호 검정으로 보면 양측 p ≈ 0.18이다(2 × 46/512, 내가 직접 계산한 값이며 영수증 범위 밖이라 사람이 다시 계산해야 한다). DM 검정의 전제와 손실 차이의 의존 구조를 점검해야 한다는 요구는 Diebold(2015)의 정리에 근거한다.

두 번째 쟁점은 변수 묶음 비교의 검정 선택이다. B 대 A, C 대 B, P 대 B, K3 대 B는 한 묶음이 다른 묶음을 포함하는 중첩 비교다. 중첩 모형에서는 귀무가설 아래 DM 통계량이 표준 분포를 따르지 않는다(Clark & McCracken 2001; Clark & West 2007). 확장 창 추정이므로 Giacomini–White(2006)의 고정·롤링 창 논리로 정당화하기도 어렵다. 다만 이 왜곡은 대체로 귀무를 덜 기각하는 쪽이다. B 대 A의 통계량이 3~7이므로 "수요 정보 추가가 모든 모형에서 유의하다"는 결론은 살아남는다. 영향을 받는 쪽은 "C는 B보다 나아지지 않는다", "P와 B는 차이가 없다", "K3와 B는 구별되지 않는다"처럼 유의하지 않음에 기대는 결론이다. 그래서 이 항목은 Minor로 둔다.

D3을 warn으로 매긴 이유는 유의하지 않음을 같음으로 읽은 두 문장 때문이다. 2.4절의 "손실 여부를 가리는 데에는 로짓으로도 충분하다"와 3.3절의 "해석이 쉬운 로지스틱 회귀로도 충분하고"는 XGBoost 대 로짓 DeLong z 0.84에서 나왔다. 손실 IPO가 147건인 표본에서 AUC 차이 0.012를 검출할 검정력은 낮다. 차이의 신뢰구간이 없으므로 "같다"와 "구별할 만큼 자료가 없다"를 나눌 수 없다. 3.3절의 "머신러닝의 우위는 이러한 비선형성을 포착하는 데서 나온다"도 검정되지 않은 기제 주장이다. 확인하려면 SHAP 임계값 근처에 구간 선형 항을 넣은 OLS나 GAM을 OLS·XGBoost와 나란히 비교하면 된다. 두 문제 모두 주요 결과를 뒤집지는 않으므로 block이 아니다.

그 밖의 문제는 모두 Minor다. 표 7의 "표본 외 R²"가 어떤 기준(평가 표본 평균인지, 학습 구간 평균인지)으로 계산되었는지 표에 적혀 있지 않다. 트리 모형은 결측을 원값 그대로 쓰고 다른 모형은 업종 중앙값으로 대체하므로, 결측이 공시 양식과 시기를 드러내는 변수(확약률, 유통가능 물량)에서는 모형 비교에 결측 처리 방식의 차이가 섞인다. 하이퍼파라미터 탐색을 넓히면 성능이 오히려 떨어지는데, 이는 2년 검증 구간의 선택 잡음이 크다는 뜻이다. 그런데 주 성능표에는 그 변동 폭이 없다. 앙상블은 결과를 본 뒤 함께 보고하기로 한 모형인데 요약의 AUC 대표값으로 쓰였다. 투자 전략 지표에는 불확실성 표시가 없다.

산술 점검: 본문의 DM 통계량과 p값은 t(601) 양측 기준으로 모두 반올림 범위 안에서 맞는다(AR1~AR4). DeLong z 두 건은 꼬리 규약이 적혀 있지 않아 규정상 판정할 수 없지만, 양측으로 보면 모두 일치한다(AR5, AR6). 표본 수 산술(970 − 28 = 942, 연도별 합 942, 2017~2025년 합 602, 147/602 = 24.4%, 113/147 = 0.769, 113/219 = 0.516)도 맞는다. 이것들은 영수증 절차 밖이므로 모형이 계산한 값으로만 적는다.

### S1: 전처리·기준값·튜닝이 모두 학습 또는 검증 구간 안에서만 정해진다

원논문이 전체 표본으로 계산한 산업 중앙값까지 학습 자료 기준으로 바꾸었고, 손실 판정 기준값도 테스트 자료를 쓰지 않고 검증 구간에서 정했다. 시간 순서 예측에서 가장 흔한 누수 경로를 명시적으로 막았다.

**Evidence Anchor**: text: §2.2.4 "원논문은 산업 중앙값을 전체 표본으로 계산하였으나, 본 연구는 정보 누수를 막기 위해 학습 자료로만 계산하였다"

### S2: 무작위 분할과 시간 순서 평가를 나란히 보고해 평가 방식의 낙관 편향을 보인다

모든 모형과 묶음에서 무작위 분할 R²가 시간 순서 R²보다 높다는 결과는 원논문 비교에 필요한 맥락이다. 평가 방식 자체가 결론을 바꿀 수 있음을 수치로 보여 준다.

**Evidence Anchor**: table: 표 7 시간 A·B·C 열과 무작위 A·B·C 열

### S3: 강건성 분석이 같은 평가 종목의 기본 모형 값과 짝지어 비교된다

표본을 줄인 변형마다 같은 종목에 대한 기본 모형 값을 괄호로 함께 적어, 표본 구성 변화와 모형 변화를 섞지 않았다.

**Evidence Anchor**: table: 표 18·표 19 괄호 안 기본 모형 값

### S4: 사후적 선택과 다중 비교 미보정을 스스로 공개한다

3구간 경계 변경, MARS 후보 추가, 보조 묶음의 사후 구성, p값 미보정을 한계에 명시했다. 독자가 증거의 무게를 직접 조정할 수 있다.

**Evidence Anchor**: text: §4.3 "모형 쌍별 유의성 검정의 p값은 다중 비교를 보정하지 않은 값이다"

### W1: "ML이 OLS보다 유의하게 낫다"는 결론이 의존 구조 가정에 대한 민감도 없이 제시된다

**Problem**: 회귀에서 OLS보다 유의하게 나은 모형은 XGBoost(p = 0.033)와 앙상블(p = 0.035) 둘뿐이다. 두 p값은 상장일 순 정렬과 시차 8의 Newey–West 분산에 기댄다. 연도 단위 공통 오차(3.4절의 2023년)를 이 분산이 반영하는지 확인되지 않았다.
**Evidence Anchor**: text: §2.2.7 "종목을 상장일 순으로 정렬해 계산한 Newey–West 장기 분산"
**Why it matters**: 요약과 4.1절은 이 결과를 세 결론 가운데 하나로 내세운다. 5% 경계에 붙은 p값이므로 분산 추정 방식을 바꾸면 결론이 달라질 수 있다. DM 검정은 손실 차이의 의존 구조를 올바르게 반영할 때만 타당하다(Diebold 2015).
**Suggestion**: 시차를 몇 가지로 바꾼 결과(예: 8, 30, 75), 월·연 단위 블록 부트스트랩, 연도별 DM 통계량의 부호와 크기를 부록 표로 보고한다. 결과가 흔들리면 요약 문장을 "XGBoost가 OLS보다 작은 우위를 보였으나 통계적 확실성은 제한적"으로 고친다.
**Severity**: Major
**Confidence**: 4 — 핵심 전문: 표본 외 예측 검정

### W2: 중첩 묶음 비교에 DM 검정을 적용한 근거가 없다

**Problem**: B⊃A, C⊃B, B⊃P, B⊃K3는 중첩 비교인데 모두 같은 DM 검정을 썼다. 중첩 모형에서 DM 통계량은 귀무가설 아래 표준 분포를 따르지 않는다.
**Evidence Anchor**: text: §2.2.7 "두 모형 또는 두 변수 묶음의 예측력 차이는 Diebold–Mariano 검정[16]으로 평가한다"
**Why it matters**: 왜곡은 대체로 보수적이어서 B 대 A의 유의성은 영향이 작다. 그러나 "C·P·K3는 B와 다르지 않다"처럼 유의하지 않음에 기대는 결론은 검정력 부족과 구별되지 않는다.
**Suggestion**: 중첩 비교에는 Clark–West 조정 MSPE 검정을 함께 보고하거나, 확장 창에서 DM을 쓰는 이유와 왜곡 방향을 2.2.7절에 적는다.
**Severity**: Minor
**Confidence**: 4 — 핵심 전문: 중첩 모형 예측 비교

### W3: 손실 분류에서 유의하지 않은 차이를 "로짓으로도 충분하다"로 읽는다

**Problem**: XGBoost와 로짓의 AUC 차이(0.012, DeLong z 0.84)는 유의하지 않을 뿐이며, 같다는 근거는 아니다. 차이의 신뢰구간이나 동등성 한계가 없다.
**Evidence Anchor**: text: §2.4 "손실 여부를 가리는 데에는 로짓으로도 충분하다는 뜻이다"
**Why it matters**: 이 문장은 3.3절의 실무 권고로 이어진다. 손실 147건 표본의 검정력으로는 실무적으로 의미 있는 AUC 차이(예: 0.02~0.03)도 놓칠 수 있다.
**Suggestion**: AUC 차이의 95% 신뢰구간(DeLong 또는 부트스트랩)을 표 13에 추가하고, 표현을 "로짓과 통계적으로 구별되지 않았다"로 낮춘다.
**Severity**: Minor
**Confidence**: 4 — 핵심 전문: 분류 성능 비교

### W4: 비선형성 기제 주장이 검정되지 않았다

**Problem**: 머신러닝 우위의 원천이 임계값형 비선형성이라는 해석과 로그 변환이 이를 근사한다는 해석 모두 비교 실험 없이 제시된다.
**Evidence Anchor**: text: §3.3 "머신러닝의 우위는 이러한 비선형성을 포착하는 데서 나온다고 볼 수 있다"
**Why it matters**: 연구 문제 4(비선형성)의 답이 SHAP 그림 해석에만 기댄다. 선형 모형이 같은 비선형성을 간단한 항으로 따라잡는다면 3.3절의 설명은 바뀐다.
**Suggestion**: SHAP 임계값(예: 일반청약 경쟁률 로그 6, 밴드 상단 이상 0.95) 근처에 구간 선형 항을 넣은 OLS나 GAM을 묶음 B에서 추정해 OLS·XGBoost와 DM으로 비교한다.
**Severity**: Minor
**Confidence**: 3 — 핵심 전문이나 결과 방향은 예측 불가

### W5: 표 7의 표본 외 R² 기준이 명시되지 않았다

**Problem**: 2.2.5절은 표본 외 R²와 "학습 구간 평균 기준 R²"를 함께 계산한다고 하지만, 표 7과 그림 2가 어느 쪽인지 적혀 있지 않다. 그림 2의 설명은 그해 평균을 기준으로 쓴 것처럼 읽힌다.
**Evidence Anchor**: text: §2.2.5 "학습 구간 평균을 예측값으로 쓰는 기준 대비 R²[14], RMSE, MAE를 함께 계산한다"
**Why it matters**: 평가 표본 평균을 기준으로 쓰면 사전에는 알 수 없는 기준과 비교하는 것이므로, 원논문 R²나 Campbell–Thompson R²와 의미가 다르다. 계산했다고 한 RMSE·MAE도 표에 없다.
**Suggestion**: 표 7 주에 기준을 명시하고, Campbell–Thompson R²와 RMSE·MAE를 부록 표로 보고한다.
**Severity**: Minor
**Confidence**: 4 — 직접 확인한 서술 불일치

### W6: 트리 모형과 다른 모형의 결측 처리가 달라 모형 비교에 결측 정보가 섞인다

**Problem**: 확약률(689/942), 밴드 상단 이상 신청 비율(814/942), 유통가능 물량 비율(651/942)의 결측은 공시 시기와 양식에 따라 생긴다. 트리 모형은 결측 자체를 분할에 쓸 수 있지만, 선형·SVR·kNN은 결측 표시 없이 업종 중앙값으로 대체된다.
**Evidence Anchor**: table: 표 4 N 열의 확약률·밴드 상단 이상 신청 비율·유통가능 물량 비율
**Why it matters**: ML 대 OLS의 작은 차이 일부가 모형 유연성이 아니라 결측 표시의 정보에서 나올 수 있다.
**Suggestion**: 선형 모형에 결측 지시 변수를 추가한 변형, 또는 트리 모형도 같은 대체값을 쓰는 변형을 강건성 분석에 넣는다.
**Severity**: Minor
**Confidence**: 3 — 결측 패턴은 표 4와 2.1.5절 서술에서 추론

### W7: 튜닝 선택의 변동 폭이 주 성능표에 없다

**Problem**: 탐색을 넓히자 XGBoost R²가 0.364에서 0.347로, AUC가 0.855에서 0.838로 떨어졌다. 2년 검증 구간의 선택 잡음이 모형 간 차이와 같은 크기라는 뜻인데, 주 결과는 한 번의 무작위 추출로만 보고된다.
**Evidence Anchor**: table: 표 18·표 19 탐색 확대 행
**Why it matters**: 표 7·표 9에서 모형 간 차이(0.01~0.04)가 튜닝 무작위성의 범위 안에 있을 수 있다.
**Suggestion**: 하이퍼파라미터 추출 시드를 몇 개 바꿔 주 성능의 범위를 보고한다. SHAP에는 이미 시드 5개를 쓰고 있으니 같은 틀을 성능에도 적용하면 된다.
**Severity**: Minor
**Confidence**: 4 — 표 18·19의 수치에서 직접 확인

### W8: 결과를 본 뒤 추가한 앙상블이 요약의 대표값으로 쓰인다

**Problem**: 앙상블은 두 모형 성능이 비슷하다는 결과를 본 뒤 보고하기로 했다고 적혀 있다. 그런데 요약은 손실 판별 AUC 대표값으로 앙상블(0.861)을, 회귀 대표값으로 XGBoost(0.364)를 쓴다. 지표마다 가장 좋은 모형을 고른 셈이다.
**Evidence Anchor**: text: §2.2.3 "본 연구에서는 두 모형의 성능이 비슷하여 함께 보고한다"
**Why it matters**: 차이는 작지만, ML 우위가 작다는 결론과 지표별 최댓값을 대표로 쓰는 요약이 서로 다른 인상을 준다.
**Suggestion**: 요약의 대표 모형을 하나로 정하거나, 사후 추가임을 4.3절 5번에 함께 적는다.
**Severity**: Minor
**Confidence**: 4 — 본문 서술에서 직접 확인

### W9: 투자 전략 지표에 불확실성이 없다

**Problem**: 표 17의 피한 손실 %, 포착 수익 %, 평균 수익률에 신뢰구간이나 부트스트랩 분포가 없다. 금액 기준 지표는 몇 개 대형 공모에 좌우된다고 본문도 인정한다.
**Evidence Anchor**: absence: 표 17과 2.6절 — expected 전략 지표의 신뢰구간 또는 재표본 분포; checked 2.2.8절, 2.6절 본문, 표 17 주, 4.3절 7번
**Why it matters**: 모형 간 차이(예: 86.0% 대 91.1%, 71.7% 대 72.2%)가 우연인지 판단할 수 없다.
**Suggestion**: 종목 단위 부트스트랩(연도 층화)으로 각 지표의 90% 구간을 표 17에 추가한다.
**Severity**: Minor
**Confidence**: 4 — 표준 재표본 절차

## Arithmetic Receipts

### AR1
procedure_id: p_from_test_statistic
evidence_anchor: text: §2.4 "XGBoost(DM 2.13, p = 0.033)"
reported_inputs: DM statistic 2.13 reported at two decimals; n = 602 out-of-sample squared errors (Table 12 note); reference distribution t(n−1) = t(601); reported p = 0.033
assumptions: only §2.2.7's stated convention — the DM statistic with the small-sample correction is referred to t(n−1) and the p value is two-sided; the statistic is taken as rounded to two decimals, so the true value lies in [2.125, 2.135)
tail_convention: two-tailed
derivation: two-tailed p = 2 × P(T601 > t); at t = 2.13 this is 0.0336; over the rounding interval of t the two-tailed p runs from 0.0332 to 0.0340
derived_value_or_range: two-tailed p in [0.0332, 0.0340], point value 0.0336
comparison_rule: consistent if the reported three-decimal p equals some value of the derived range after rounding to three decimals
status: consistent

### AR2
procedure_id: p_from_test_statistic
evidence_anchor: text: §2.4 "앙상블(2.11, p = 0.035)"
reported_inputs: DM statistic 2.11 at two decimals; n = 602; reference distribution t(601); reported p = 0.035
assumptions: §2.2.7's stated two-sided t(n−1) convention; statistic rounded to two decimals, true value in [2.105, 2.115)
tail_convention: two-tailed
derivation: two-tailed p = 2 × P(T601 > t); at t = 2.11 this is 0.0353; over the rounding interval the two-tailed p runs from 0.0348 to 0.0357
derived_value_or_range: two-tailed p in [0.0348, 0.0357], point value 0.0353
comparison_rule: consistent if the reported three-decimal p equals some value of the derived range after rounding to three decimals
status: consistent

### AR3
procedure_id: p_from_test_statistic
evidence_anchor: text: §2.4 "XGBoost와 랜덤포레스트(DM 1.31, p = 0.190)"
reported_inputs: DM statistic 1.31 at two decimals; n = 602; reference distribution t(601); reported p = 0.190
assumptions: §2.2.7's stated two-sided t(n−1) convention; statistic rounded to two decimals, true value in [1.305, 1.315)
tail_convention: two-tailed
derivation: two-tailed p = 2 × P(T601 > t); at t = 1.31 this is 0.1907; over the rounding interval the two-tailed p runs from 0.1890 to 0.1924
derived_value_or_range: two-tailed p in [0.1890, 0.1924], point value 0.1907
comparison_rule: consistent if the reported three-decimal p equals some value of the derived range after rounding to three decimals
status: consistent

### AR4
procedure_id: p_from_test_statistic
evidence_anchor: text: §2.4 "앙상블의 Brier 점수 차이(DM 1.77, p = 0.077)"
reported_inputs: DM statistic on Brier-score differences 1.77 at two decimals; n = 602; reference distribution t(601); reported p = 0.077
assumptions: §2.2.7's stated two-sided t(n−1) convention, which the paper applies to both squared-error and Brier losses; statistic rounded to two decimals, true value in [1.765, 1.775)
tail_convention: two-tailed
derivation: two-tailed p = 2 × P(T601 > t); at t = 1.77 this is 0.0772; over the rounding interval the two-tailed p runs from 0.0764 to 0.0781
derived_value_or_range: two-tailed p in [0.0764, 0.0781], point value 0.0772
comparison_rule: consistent if the reported three-decimal p equals some value of the derived range after rounding to three decimals
status: consistent

### AR5
procedure_id: p_from_test_statistic
evidence_anchor: text: §2.4 "XGBoost(DeLong z 0.84, p = 0.402)"
reported_inputs: DeLong z = 0.84 at two decimals for the AUC difference against logit; standard normal reference; reported p = 0.402
assumptions: the paper states a two-sided convention only for the DM test in §2.2.7 and states none for the DeLong test, so no tail is assumed; z rounded to two decimals, true value in [0.835, 0.845)
tail_convention: unstated
derivation: two-tailed p = 2 × P(Z > z) and one-tailed p = P(Z > z); at z = 0.84 these are 0.4009 and 0.2005; over the rounding interval of z they run over [0.3981, 0.4037] and [0.1991, 0.2019]
derived_value_or_range: two-tailed p in [0.3981, 0.4037]; one-tailed p in [0.1991, 0.2019]
comparison_rule: under each tail the reported three-decimal p is compared with the derived range after rounding; the two-tailed range contains 0.402 and the one-tailed range does not, so the verdict depends on the tail choice
status: not_computable
not_computable_reason: tail_ambiguous

### AR6
procedure_id: p_from_test_statistic
evidence_anchor: table: 표 13 SVC 행 DeLong(대 로짓) 열의 −2.00과 §2.4 본문 p = 0.046
reported_inputs: DeLong z = −2.00 at two decimals for SVC against logit (Table 13); standard normal reference; reported p = 0.046 (§2.4 text)
assumptions: no tail convention is stated for the DeLong test; |z| rounded to two decimals, true value in [1.995, 2.005)
tail_convention: unstated
derivation: two-tailed p = 2 × P(Z > |z|) and one-tailed p = P(Z > |z|); at |z| = 2.00 these are 0.0455 and 0.0228; over the rounding interval they run over [0.0450, 0.0460] and [0.0225, 0.0230]
derived_value_or_range: two-tailed p in [0.0450, 0.0460]; one-tailed p in [0.0225, 0.0230]
comparison_rule: under each tail the reported three-decimal p is compared with the derived range after rounding; the two-tailed range contains 0.046 and the one-tailed range does not, so the verdict depends on the tail choice
status: not_computable
not_computable_reason: tail_ambiguous

### AR7
procedure_id: p_from_test_statistic
evidence_anchor: text: §2.4 "묶음 C에서도 OLS보다 유의하게 나은 모형은 XGBoost(p = 0.003)"
reported_inputs: reported p = 0.003 for XGBoost against OLS in bundle C; n = 602; no DM statistic for bundle C is printed in the text or in any table
assumptions: §2.2.7's two-sided t(n−1) convention would apply, but without the statistic nothing can be derived
tail_convention: two-tailed
derivation: no statistic is reported for this comparison, so no p value can be derived
derived_value_or_range: none derived
comparison_rule: would compare the reported p with the two-sided t(601) p of the bundle C DM statistic if it were reported
status: not_computable
not_computable_reason: missing_reported_value
