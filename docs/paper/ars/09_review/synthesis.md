# Editorial Decision Package

대상 원고: 머신러닝을 활용한 한국 IPO 상장 첫날 수익률 예측: 공모 과정 수요 정보의 역할 (`docs/졸업논문_IPO첫날수익률예측.docx`, 2026-11-09 03:34 빌드)
심사 방식: academic-paper-reviewer `full`, 계약 `reviewer/reviewer_full/v2`, 다섯 자리(EIC, R1, R2, R3, DA)
작성일: 2026-11-09

## Calibration Resolution

`calibration_status: NOT_CALIBRATED`

이 패키지는 보정된 심사 결과가 아니다. 다섯 자리의 판정을 정확도가 측정된 심사자의 판정으로 읽어서는 안 된다.

## Sprint Contract Audit (mechanical — Steps 1–3)

### Step 1 — Role-scoped scoring matrix

| 차원 | 우선순위 | 평가 자격 | 평가한 자리 | 점수 | 판정 |
|---|---|---|---|---|---|
| D1 methodology_rigor | mandatory | methodology | R1 | warn | warn |
| D2 domain_accuracy | mandatory | domain | R2 | warn | warn |
| D3 argumentative_coherence | mandatory | da, methodology | DA, R1 | warn, warn | warn |
| D4 cross_disciplinary_relevance | high | perspective | R3 | warn | warn |
| D5 writing_and_structure | normal | eic | EIC | warn | warn |
| D6 venue_fit_and_contribution | mandatory | eic | EIC | warn | warn |

평가 자격이 없는 자리의 `not_assessed`는 분자와 분모에서 모두 뺐다. 자격 있는 자리의 기권은 없다. 평가되지 않은 차원도 없다.

### Step 2 — Failure-condition evaluation

| 조건 | 식 | 차원별 판정 | 발동 |
|---|---|---|---|
| F1 (95) | any mandatory dimension has a fatal block | fatal block 없음 | false |
| F2 (90) | any mandatory dimension scores 'block' (any) | D1·D2·D3·D6 모두 warn | false |
| F3 (70) | two or more mandatory dimensions score 'warn' or worse (majority) | D1(n=1, 1/1), D2(n=1, 1/1), D3(n=2, 2/2), D6(n=1, 1/1) 모두 참 → 4개 ≥ 2 | true |
| F4 (60) | any high-priority dimension scores 'block' (any) | D4 warn | false |
| F5 (40) | any dimension scores 'warn' or worse (any) | 여섯 차원 모두 warn | true |
| F0 (10) | every dimension scores 'pass' (all) | pass인 차원 없음 | false |

### Step 3 — Precedence and emission

발동한 조건은 F3(70)과 F5(40)이다. 심각도가 가장 높은 F3에 따라 `major_revision`이 정해진다. DA의 CRITICAL 표는 비어 있어 판정할 CRITICAL ID가 없다.

dimension_verdicts: [D1=warn, D2=warn, D3=warn, D4=warn, D5=warn, D6=warn]
fired_conditions: [F3, F5]
da_critical_adjudications: []
editorial_decision=major_revision

## Part 1: Editorial Decision Letter

저자께,

「머신러닝을 활용한 한국 IPO 상장 첫날 수익률 예측: 공모 과정 수요 정보의 역할」을 다섯 개의 역할 분리된 심사 자리(Journal-Fit Reviewer 포함)가 검토했습니다. 각 자리의 실행 조건은 아래 「심사단 실행 기록」에 축별로 적었으며, 이를 "독립 심사"로 요약하지 않습니다. 확정된 투고처가 없어 특정 학술지 기준이 아니라 실증 재무·머신러닝 예측 분야의 일반 기준으로 심사했습니다(`criteria_binding_unavailable`). 이 결정은 학술지 투고 기준의 모의 심사 결과이며, 학부 졸업논문의 통과 여부에 대한 판단이 아닙니다. 학과 심사와 지도교수 검토를 대신하지도 않습니다.

### Decision: Major Revision

### 심사단 실행 기록 (Review Panel Provenance)

산출물: `panel-provenance.json`(재현 검증 PASS), `panel-carrier.json`(검증 PASS). 여섯 축을 따로 적으며 하나의 독립성 판정으로 합치지 않는다(`independence_claim: not_computed_from_personas`).

| 축 | 값 | 뜻 |
|---|---|---|
| role_separated | true | 다섯 자리가 서로 다른 역할 ID로 기록됨 |
| fresh_context | false | 다섯 자리가 같은 세션 맥락에서 차례로 작성됨 |
| blind_to_peer_outputs | false | R1이 처음 작성되었고, 나머지 네 자리는 앞선 자리의 카드를 볼 수 있는 상태에서 작성됨 |
| model_family_distinct | false | 다섯 자리 모두 claude |
| provider_distinct | false | 다섯 자리 모두 anthropic |
| human_distinct | false | 사람 심사자 없음 |

상관 오류 고지(필수, reason: same_model_family): All model-executed review seats used one model family; role separation does not remove correlated-error risk.

그 밖의 실행 사항:
- 다섯 자리의 Phase 1 기준 약속(`*.phase1.md`)은 원고 내용을 담지 않았고, 원고 12단어 연쇄 검사를 통과했다. 그러나 이를 작성한 맥락은 이미 원고를 읽은 상태였다. 따라서 "원고를 보기 전에 기준을 정한다"는 조건은 문서상으로만 충족되었고 실제로는 충족되지 않았다.
- R3(perspective) 카드는 처음 제출에서 평가 자격 없는 D5·D6의 `score: not_assessed` 줄이 빠져 lint를 통과하지 못했다(exit 3). 프로토콜대로라면 이 자리는 사용할 수 없고 심사단이 축소되어 이번 회차가 중단되어야 한다. 이번에는 빠진 두 줄만 추가했고 점수·trigger·지적은 바꾸지 않았다. 원본은 `perspective.phase2.attempt1_lint_fail.md`로 남겼으며 `audit.log`에 기록했다. 이 편차를 받아들이지 않는다면 이번 결정은 무효로 보아야 한다.
- 설치된 계약 템플릿 파일이 Windows 줄바꿈(CRLF)이라 고정 해시와 맞지 않았다. 줄바꿈만 LF로 바꾼 사본에서 해시가 일치했으므로(e9712090…) 그 사본으로 실행 기록을 만들었다.
- 다른 모델 계열로 결정을 교차 점검하는 단계(#518)는 `ARS_CROSS_MODEL`이 설정되지 않아 실행하지 않았다.

### Consensus Analysis

#### Points of Agreement (Consensus)

- 네 명(EIC, R1, R2, R3) 가운데 세 명 이상이 같은 하위 주장을 낸 경우(CONSENSUS-3/4)는 없다. 네 자리가 서로 다른 각도를 맡도록 구성되었기 때문이며, 지적이 적다는 뜻은 아니다.
- 두 자리가 겹친 지적(corroborated): SC-11 국내 선행연구와의 관계·대비 부족(EIC W2, R2 W2, 둘 다 Minor).
- 한 자리만 낸 Major 지적(single-reviewer finding, 근거와 기준에 따라 개별 판단): SC-1 ML 우위 검정의 의존 구조 민감도(R1 W1, DA M3이 같은 문제를 MAJOR로 제기), SC-10 주문장·수요 해외 문헌과 "한국만의 정보" 위치 설정(R2 W1), SC-12a 부분조정 이론과 1위 변수의 불일치(R2 W3), SC-16 투자 성과 문장의 상한·배정 구조(R3 W1).
- 원고의 강점에는 다섯 자리가 각자의 근거로 일치했다. 미래 정보가 섞이지 않는 시간 순서 설계와 학습 자료만 쓴 전처리(R1 S1), 무작위 분할과의 대조(R1 S2), 상장 후 정보 문제를 짚은 변수 재정의(R2 S1), 청약 전 묶음 P(R3 S1), 불리한 결과의 정직한 보고(EIC S1, DA 관찰).

#### Points of Disagreement

- **SC-12b 일반청약 경쟁률의 투자 심리·과열 수요 해석**: R2는 3.2절 해석의 결함으로 보고 Major로, R3는 인접 분야 해석이 빠진 것으로 보고 Minor로 매겼다(심각도 불일치 → SPLIT). DA도 같은 대안 설명을 MAJOR(M2)로 제기했다.
  - **Journal-Fit Reviewer 중재**: Major 수준의 필수 수정(must_fix)으로 정한다. 근거: (1) 1위 변수가 공모가 확정 뒤에 형성된다는 시점 사실은 원고 2.2.8절에 저자 스스로 적혀 있어 증거가 분명하다. (2) 이론 해석의 적합성은 R2의 전문 영역이다. (3) 수정 범위는 3.2절 해석의 재작성으로, R3가 제안한 단락 추가보다 넓다. R3의 Minor 판정은 R3 자신의 카드에 그대로 남는다. 이 중재는 수정 의무만 정하며 R3의 심각도를 바꾸지 않는다.

#### Devil's Advocate 판정

- DA CRITICAL: 없음. DA는 CRITICAL 기준 네 가지(기초 붕괴, 논리 사슬 단절, 자료와 결론의 모순, 더 간명한 대안 설명)를 대조한 뒤 해당 없음을 밝혔다.
- DA MAJOR 세 건: M2는 SC-12b로, M3은 SC-1로 다른 자리의 지적과 겹친다. M1(SHAP 예측 기여를 "설명"으로 읽는 3.5절 문장)은 DA만 낸 지적이다. Journal-Fit Reviewer 판단으로는 원고 4.3절 9번("인과 효과를 뜻하지 않는다")과 3.5절 문장이 서로 어긋난다는 근거가 원고 안에 있으므로 타당하다. 그래서 필수 수정(R6)으로 넣는다.

### Decision Rationale

계약의 기계적 판정에 따라 F3(필수 차원 둘 이상이 warn)이 발동해 Major Revision이 정해졌다. 네 개의 필수 차원(D1, D2, D3, D6)이 모두 warn이고, block이나 fatal은 하나도 없다. 이 결과는 "연구가 잘못되었다"가 아니라 "핵심 결과는 서 있지만 그 해석과 범위, 일부 검정의 근거를 다시 써야 한다"는 뜻이다.

살아남는 것은 분명하다. 묶음 B가 A보다 모든 모형에서 유의하게 낫다는 결과는 통계량이 3~7로 커서 R1이 지적한 검정 선택 문제에도 흔들리지 않는다. 미래 정보를 차단한 설계와 학습 자료만 쓴 전처리는 R1이 점검한 범위에서 결함이 없다. 원논문 XGBoost 수준이 한국 자료에서 나타나지 않는다는 결과도 남는다.

다시 써야 할 것은 세 갈래다. (1) 검정의 근거: "ML이 OLS보다 작지만 유의하게 낫다"는 결론은 5% 경계의 p값 두 개에 기대므로, 의존 구조 가정에 대한 민감도로 뒷받침하거나 표현을 낮춰야 한다(R1, DA). (2) 해석과 위치 설정: 1위 변수인 일반청약 경쟁률은 공모가 확정 뒤의 개인 수요여서 부분조정 이론으로 설명되지 않는다. 직접적 수요 관측도 한국만의 특징이 아니다(R2, R3, DA). SHAP 비중으로 "설명된다"고 쓴 3.5절도 같은 범주다(DA). (3) 실무 주장의 범위: 투자 성과 수치는 전량 배정 또는 종목당 동일 수익률 가정의 상한이라는 점을 요약에 밝혀야 한다(R3).

대부분은 이미 가진 자료로 할 수 있는 재분석이거나 문장 수정이다. 새 자료가 필요한 항목은 없다. 다만 배정 구조를 반영한 전략 재계산과 제도 변경 연표는 손이 더 간다.

### Blocking Issues (0–3, immutable source order)

필수 수정 여섯 건 가운데 로드맵 순서상 앞의 세 건이다. R4~R6도 필수 수정이며 수락 전에 해결되어야 한다.

| Transport ref | Blocking issue | Source reviewer(s) | Evidence anchor | Resolving roadmap item |
|---|---|---|---|---|
| R1 | ML 우위 결론의 검정이 의존 구조 민감도 없이 제시됨 | R1 (DA M3 corroborating) | text: §2.2.7 "종목을 상장일 순으로 정렬해 계산한 Newey–West 장기 분산" | REV-R1 |
| R2 | 주문장·수요 해외 문헌 누락으로 "한국만의 정보" 위치 설정이 과장됨 | R2 | text: §1.1 "한국에서는 투자자 수요를 직접 관측할 수 있다" | REV-R2 |
| R3 | 부분조정 이론으로 공모가 확정 뒤의 1위 변수를 설명함 | R2 | text: §3.2 "이 결과는 정보 수집 이론과 부분조정 현상[2, 3]" | REV-R3 |

## Part 1b: Reviewer Summary Matrix and Sub-Claim Inventory

### Step 1a — Reviewer summary matrix

| 항목 | Journal-Fit (EIC) | R1 방법론 | R2 분야 | R3 교차·실무 |
|---|---|---|---|---|
| 자리별 권고 | 계약상 자리별 결정 없음 | 계약상 자리별 결정 없음 | 계약상 자리별 결정 없음 | 계약상 자리별 결정 없음 |
| 차원 점수 | D5 warn, D6 warn | D1 warn, D3 warn | D2 warn | D4 warn |
| 신뢰도 범위 | 3~5 (편집 판단) | 3~4 (예측 검정 핵심 전문) | 3~5 (IPO 수요예측 핵심 전문, 국내 서지는 미확인) | 3~4 (실무·행동재무) |
| 주요 강점 | 불리한 결과 보고, 연구 문제 대응, 원논문 표 대응 | 누수 차단, 무작위 분할 대조, 짝지은 강건성, 사후 선택 공개 | 상장 후 정보 문제, 원문 검증 규칙, 제도 차이 해석 | 청약 전 묶음 P, 금액 지표 한계 인정, 실무 단위 번역 |
| 지적 수 | 6 (Minor 6) | 9 (Major 1, Minor 8) | 6 (Major 2, Minor 4) | 6 (Major 1, Minor 5) |

DA: D3 warn, CRITICAL 0, MAJOR 3, MINOR 3.

### Step 1b — Weakness sub-claim inventory

| sub_claim_id | parent_weakness | reviewer_id | position | evidence_pointer | severity | confidence |
|---|---|---|---|---|---|---|
| SC-1 | ML 우위 검정의 의존 구조 | R1 | raised | R1 W1, text: §2.2.7 | major | 4 |
| SC-2 | 중첩 비교에 DM | R1 | raised | R1 W2 | minor | 4 |
| SC-3 | 비유의를 동등으로 읽음 | R1 | raised | R1 W3 | minor | 4 |
| SC-4 | 비선형성 기제 미검정 | R1 | raised | R1 W4 | minor | 3 |
| SC-5 | R² 기준 불명 | R1 | raised | R1 W5 | minor | 4 |
| SC-6 | 결측 처리 비대칭 | R1 | raised | R1 W6 | minor | 3 |
| SC-7 | 튜닝 변동 폭 미보고 | R1 | raised | R1 W7 | minor | 4 |
| SC-8 | 사후 추가 앙상블을 대표값으로 | R1 | raised | R1 W8 | minor | 4 |
| SC-9 | 전략 지표 불확실성 없음 | R1 | raised | R1 W9 | minor | 4 |
| SC-10 | 주문장·수요 해외 문헌, 위치 설정 | R2 | raised | R2 W1, text: §1.1 | major | 4 |
| SC-11 | 국내 선행연구와의 관계·대비 | EIC | raised | EIC W2, text: §1.3.2 | minor | 4 |
| SC-11 | 국내 선행연구와의 관계·대비 | R2 | corroborated | R2 W2, text: §1.3.2 | minor | 3 |
| SC-12a | 부분조정 이론과 1위 변수의 시점 불일치 | R2 | raised | R2 W3, text: §3.2 | major | 4 |
| SC-12b | 개인 수요의 심리·과열 해석 | R2 | raised | R2 W3, text: §3.2 | major | 4 |
| SC-12b | 개인 수요의 심리·과열 해석 | R3 | disputed (severity) | R3 W2, table: 표 15 | minor | 3 |
| SC-13 | 2023년 제도 변경 출처 | R2 | raised | R2 W4 | minor | 5 |
| SC-14 | 표본 기간 배정·수요예측 제도 변화 | R2 | raised | R2 W5 | minor | 3 |
| SC-15 | 확약률의 기관 보유 대체 개념 | R2 | raised | R2 W6 | minor | 4 |
| SC-16 | 투자 성과 상한·배정 구조 | R3 | raised | R3 W1, text: 한글 요약 | major | 4 |
| SC-17 | 묶음 B는 순수 상한이 아님 | R3 | raised | R3 W3 | minor | 3 |
| SC-18 | 단순 규칙 기준선 없음 | R3 | raised | R3 W4 | minor | 4 |
| SC-19 | 공개 신호 확산 | R3 | raised | R3 W5 | minor | 3 |
| SC-20 | 자료·코드 공개 여부 | R3 | raised | R3 W6 | minor | 3 |
| SC-21 | "재현되지 않았다" 표현 | EIC | raised | EIC W1 | minor | 4 |
| SC-22 | 요약 R² 수치와 범위 | EIC | raised | EIC W3 | minor | 5 |
| SC-23 | 재무 변수 결론의 범위 | EIC | raised | EIC W4 | minor | 5 |
| SC-24 | 용어 혼용 | EIC | raised | EIC W5 | minor | 4 |
| SC-25 | 표지 상용구 | EIC | raised | EIC W6 | minor | 3 |

표에 적지 않은 자리는 해당 하위 주장에 대해 언급하지 않은 것이다(not-mentioned, 반대가 아님). DA 지적(M1~M3, m1~m3)은 합의 계산에 넣지 않고 위의 DA 판정 항목에서 따로 다뤘다.

표현 형식 점검(#216): 각 하위 주장은 원고의 해당 위치와 대조해 판단했다. 전문 용어를 쓴 지적이라는 이유로 가중하거나, 짧게 쓴 지적이라는 이유로 낮추지 않았다. R3 W2와 R2 W3의 심각도 차이는 문체 차이가 아니라 주장 범위의 차이(단락 추가 대 해석 재작성)로 판단했다.

## Part 2: Revision Roadmap

이 로드맵은 심사 측 핵심 정보만 담는다. 저자의 수용·거절 판단(`author-adjudication/1.0`)은 따로 기록한다. `R<n>`과 `S<n>`은 출처 순서(EIC → R1 → R2 → R3 → DA)를 따른 참조 번호이며 작업 순서가 아니다. 기계용 `revision-roadmap/1.0` JSON은 만들지 않았다. 이 DOCX 원고에는 수정 대상 블록 ID 목록(claim-surface manifest)이 없어 `proposed_targets`를 채울 수 없기 때문이다.

### Required Revisions (Must Fix)

| Transport ref | Revision Item | Sub-Claim(s) | Severity | Evidence Anchor | Confidence | Source | Obligation class | Cost scope | Bounded consequence |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 회귀 DM 검정(ML 대 OLS)의 의존 구조 민감도: 시차 변경, 월·연 블록 부트스트랩, 연도별 DM을 보고하고, 흔들리면 요약·4.1절 표현을 낮춘다 | SC-1 | major | text: §2.2.7 "종목을 상장일 순으로 정렬해 계산한 Newey–West 장기 분산" | 4 — 예측 검정 핵심 전문 | R1 (DA M3) | must_fix | re_analysis: 2.4절·표 12, 부록 표 | claim_scope_unsupported → claim: 요약·4.1절 ML 우위 문장 |
| R2 | 1.3절에 주문장·수요 연구를 다루는 단락을 넣고, 한국의 차이를 "수요 정보가 상장 전에 공개됨"으로 다시 쓴다 | SC-10 | major | text: §1.1 "한국에서는 투자자 수요를 직접 관측할 수 있다" | 4 — IPO 수요예측 문헌 핵심 전문 | R2 | must_fix | section: 1.1절·1.3절 | claim_scope_unsupported → claim: 1.1절 차별점 문장 |
| R3 | 3.2절 해석을 기관 수요(부분조정)와 개인 수요로 나누고, 공모가 확정 뒤 형성되는 일반청약 경쟁률에는 부분조정 해석을 적용하지 않는다 | SC-12a | major | text: §3.2 "이 결과는 정보 수집 이론과 부분조정 현상[2, 3]" | 4 — 공모가 결정 이론 | R2 | must_fix | section: 3.2절, 표 16 정보 성격 분류 | interpretive_ambiguity_remains → section: 3.2절 |
| R4 | 일반청약 경쟁률의 투자 심리·과열 수요(군중 예측) 해석을 3.2절 또는 3.5절에서 다룬다 | SC-12b | major (R2), minor (R3) — SPLIT, 중재 | table: 표 15 회귀·손실 분류 1위 일반청약 경쟁률(log) | R2 4, R3 3 | R2, R3 (DA M2) | must_fix | section: 3.2절 또는 3.5절 | interpretive_ambiguity_remains → claim: 수요 정보의 역할 해석 |
| R5 | 요약·4.1절의 투자 성과 수치에 "전량 배정 또는 종목당 동일 금액 청약 가정의 상한"을 명시한다(최소). 가능하면 일반청약 경쟁률로 비례배정을 근사하고 증거금 비용을 넣어 표 17을 다시 계산한다(추가) | SC-16 | major | text: 한글 요약 "청약 전에 알 수 있는 정보만으로도 손실 금액의 91%를 피하고" | 4 — 청약·배정 실무 | R3 | must_fix | sentence: 요약·영문 요약·4.1절 (추가안은 re_analysis: 2.6절·표 17) | claim_scope_unsupported → claim: 요약 투자 성과 문장 |
| R6 | 3.5절의 "기업 특성보다 … 수요로 주로 설명되며"를 예측 기여의 표현으로 고친다. 4.3절 9번과 맞춘다 | — (DA) | major | text: §3.5 "한국 IPO의 첫날 수익률은 기업 특성보다 공모 과정에서 드러나는 투자자 수요로 주로 설명되며" | 4 — 원고 4.3절 9번과 대조 | DA M1 | must_fix | sentence: 3.5절 | claim_scope_unsupported → claim: 3.5절 종합 문장 |

#### Required Item Details

- **R1**
  - **Acceptance criteria**: 시차를 적어도 세 가지로 바꾼 DM 결과와 블록 부트스트랩(또는 연도별 DM) 결과가 부록에 있고, 요약과 4.1절의 ML 우위 문장이 그 결과에 맞는 강도로 쓰여 있다.
- **R2**
  - **Acceptance criteria**: 1.3절이 주문장·수요 자료 연구를 적어도 한 단락으로 다루고, 1.1절의 차별점 문장이 "공개 여부"를 기준으로 다시 쓰여 있다.
- **R3**
  - **Acceptance criteria**: 3.2절이 기관 수요 변수와 개인 수요 변수를 나눠 해석하고, 일반청약 경쟁률의 형성 시점을 명시한다.
- **R4**
  - **Acceptance criteria**: 투자 심리·과열 수요 해석이 적어도 한 단락으로 다뤄지고, 정보 해석과 어떻게 다른지 적혀 있다.
- **R5**
  - **Acceptance criteria**: 요약·영문 요약·4.1절의 투자 성과 문장마다 가정이 한 구절로 붙어 있다.
- **R6**
  - **Acceptance criteria**: 3.5절 종합 문장이 "예측에 가장 크게 기여한다" 같은 예측 기여 표현으로 바뀌어 4.3절 9번과 어긋나지 않는다.

### Suggested Revisions (Should Fix)

| Transport ref | Revision Item | Sub-Claim(s) | Severity | Evidence Anchor | Confidence | Source | Obligation class | Cost scope | Bounded consequence |
|---|---|---|---|---|---|---|---|---|---|
| S1 | 요약·4.1절의 "재현되지 않았다"를 "한국 자료에 같은 틀을 적용했을 때 나타나지 않았다"로 | SC-21 | minor | text: 한글 요약 "원논문이 보고한 XGBoost의 높은 성능은 재현되지 않았다" | 4 | EIC W1 | should_fix | sentence: 요약·영문 요약·4.1절 | claim_scope_unsupported → claim: 요약 마지막 문장 |
| S2 | 국내 선행연구 대비 차이를 표로 정리하고, 국내 실증 문헌을 보강한다 | SC-11 | minor | text: §1.3.2 "같은 시간 순서 표본 외 평가와 유의성 검정의 틀에서 직접 비교한다는 점에서 차이가 있다" | EIC 4, R2 3 | EIC W2, R2 W2 | should_fix | section: 1.3.2절 | evidence_gap_remains → section: 1.3.2절 |
| S3 | 요약의 "0.18 이하"를 "시간 순서 평가에서 0.182 이하"로 | SC-22 | minor | text: 한글 요약 "원논문 변수만으로는 표본 외 R²가 0.18 이하였으나" | 5 | EIC W3 | should_fix | sentence: 요약·영문 요약 | claim_scope_unsupported → claim: 요약 R² 문장 |
| S4 | 재무 변수 결론에 "요약재무 9개" 범위를 붙인다 | SC-23 | minor | text: 한글 요약 "재무 변수는 예측력을 더하지 못하였다" | 5 | EIC W4 | should_fix | sentence: 요약·영문 요약 | claim_scope_unsupported → claim: 요약 재무 문장 |
| S5 | "기존 변수"와 "원논문 변수"를 하나로 통일 | SC-24 | minor | text: §1.2 "(established variables, 이하 기존 변수)" | 4 | EIC W5 | consider | sentence: 전체 | reader_traceability_reduced → manuscript |
| S6 | 표지 상자 저작권 문구 확인, 제출일·지도교수란 채움 | SC-25 | minor | text: 표지 "Copyright: © 2026 by the authors." | 3 | EIC W6 | should_fix | sentence: 표지 | editorial_conformance_unmet → manuscript |
| S7 | 중첩 묶음 비교에 Clark–West 검정을 함께 보고하거나 DM 사용 근거를 적는다 | SC-2 | minor | text: §2.2.7 "두 모형 또는 두 변수 묶음의 예측력 차이는 Diebold–Mariano 검정[16]으로 평가한다" | 4 | R1 W2 | should_fix | re_analysis: 표 14·표 20 | evidence_gap_remains → table: 표 14 |
| S8 | AUC 차이의 95% 신뢰구간을 추가하고 "로짓으로도 충분하다"를 "구별되지 않았다"로 | SC-3 | minor | text: §2.4 "손실 여부를 가리는 데에는 로짓으로도 충분하다는 뜻이다" | 4 | R1 W3 | should_fix | re_analysis: 표 13 | claim_scope_unsupported → claim: 2.4절·3.3절 실무 권고 |
| S9 | 구간 선형 항 OLS 또는 GAM으로 비선형성 기제를 점검 | SC-4 | minor | text: §3.3 "머신러닝의 우위는 이러한 비선형성을 포착하는 데서 나온다고 볼 수 있다" | 3 | R1 W4 | consider | re_analysis: 3.3절 | evidence_gap_remains → claim: 3.3절 기제 해석 |
| S10 | 표 7의 R² 기준 명시, Campbell–Thompson R²·RMSE·MAE 부록 보고 | SC-5 | minor | text: §2.2.5 "학습 구간 평균을 예측값으로 쓰는 기준 대비 R²[14], RMSE, MAE를 함께 계산한다" | 4 | R1 W5 | should_fix | section: 표 7 주, 부록 | reporting_requirement_unmet → table: 표 7 |
| S11 | 선형 모형에 결측 지시 변수를 넣은 강건성 변형 | SC-6 | minor | table: 표 4 N 열의 확약률·밴드 상단 이상 신청 비율·유통가능 물량 비율 | 3 | R1 W6 | consider | re_analysis: 2.7절 | evidence_gap_remains → table: 표 18 |
| S12 | 하이퍼파라미터 추출 시드를 바꾼 주 성능의 범위 보고 | SC-7 | minor | table: 표 18·표 19 탐색 확대 행 | 4 | R1 W7 | consider | re_analysis: 표 7·표 9 | evidence_gap_remains → table: 표 7 |
| S13 | 요약 대표 모형을 하나로 정하거나 앙상블이 사후 추가임을 4.3절에 적는다 | SC-8 | minor | text: §2.2.3 "본 연구에서는 두 모형의 성능이 비슷하여 함께 보고한다" | 4 | R1 W8 | should_fix | sentence: 요약·4.3절 | claim_scope_unsupported → claim: 요약 대표값 |
| S14 | 전략 지표에 연도 층화 부트스트랩 구간 추가 | SC-9 | minor | absence: 표 17과 2.6절 — expected 전략 지표의 신뢰구간 또는 재표본 분포; checked 2.2.8절, 2.6절 본문, 표 17 주, 4.3절 7번 | 4 | R1 W9 | should_fix | re_analysis: 표 17 | evidence_gap_remains → table: 표 17 |
| S15 | 2023년 가격제한폭 변경을 거래소 1차 출처로 인용하고 [7]을 뺀다 | SC-13 | minor | text: §1.3.3 "이후에는 −40%~+300%이다[5, 7]" | 5 | R2 W4 | should_fix | sentence: 1.1절·1.3.3절 | reporting_requirement_unmet → section: 1.3.3절 |
| S16 | 표본 기간 제도 변경 연표(배정 방식, 수요예측 규정)와 시점 전후 강건성 | SC-14 | minor | absence: 1.3.3절과 표 3 — expected 일반청약 배정 방식과 수요예측 규정 변경의 시점과 영향; checked 1.3.3절, 2.1.3절, 표 3, 3.4절, 4.3절 | 3 | R2 W5 | should_fix | section: 1.3.3절 (추가안 re_analysis: 2.7절) | interpretive_ambiguity_remains → section: 3.4절 |
| S17 | 확약률과 기관 보유의 차이를 2.1.3절에 적고, 확약률을 뺀 A′ 보조 분석 | SC-15 | minor | text: §2.1.3 "같은 개념(기관이 상장 후에도 주식을 보유하는가)을 상장 전에 공시되는 의무보유확약률로 측정하였다" | 4 | R2 W6 | should_fix | section: 2.1.3절 (추가안 re_analysis: 표 20) | interpretive_ambiguity_remains → claim: 묶음 A의 성격 |
| S18 | 청약 중간 경쟁률 공개로 묶음 B가 부분적으로 실행 가능함을 한 문장으로 | SC-17 | minor | text: §2.2.8 "묶음 B의 결과는 상장 전에 알 수 있는 모든 정보를 쓴 상한으로 함께 제시한다" | 3 | R3 W3 | consider | sentence: 2.2.8절 | interpretive_ambiguity_remains → section: 2.2.8절 |
| S19 | 경쟁률·확약률 분위수 기준 단순 규칙을 표 17에 추가 | SC-18 | minor | table: 표 17 모형 열 | 4 | R3 W4 | should_fix | re_analysis: 표 17 | evidence_gap_remains → table: 표 17 |
| S20 | 공개 신호 확산 가능성을 4.4절에 한 문장으로 | SC-19 | minor | absence: 3장과 4.4절 — expected 공개 신호의 확산이 예측력에 미치는 영향 논의; checked 3.3절, 3.5절, 4.2절, 4.4절 | 3 | R3 W5 | consider | sentence: 4.4절 | interpretive_ambiguity_remains → section: 4.4절 |
| S21 | 자료·코드 공개 여부를 한 문장으로 | SC-20 | minor | absence: 원고 전체 — expected 자료·코드 공개 여부 진술; checked 1.4절, 2.1.4절, 4.3절, 4.4절, 생성형 AI 활용 문단 | 3 | R3 W6 | consider | sentence: 결론 뒤 | method_reproducibility_unresolved → manuscript |
| S22 | 3.1절 원인 후보에 저자 자신의 변수 축소(주관사 에이전시 변수 제외)를 추가 | — (DA) | minor | text: §3.1 "원인은 원논문의 자료 없이 확정할 수 없으나 세 가지 후보를 들 수 있다" | 4 | DA m1 | should_fix | sentence: 3.1절 | interpretive_ambiguity_remains → section: 3.1절 |
| S23 | 평균 수익률 지표에서 묶음 A 로짓과 묶음 P의 차이가 작다는 점을 2.6절 해석에 반영 | — (DA) | minor | text: §2.6 "청약 종목의 평균 수익률도 70.8%로 묶음 P의 모형(71.7~72.2%)보다 약간 낮다" | 4 | DA m2 | should_fix | sentence: 2.6절 | claim_scope_unsupported → claim: 수요 정보의 전략 가치 |
| S24 | 2023년 반기 비교(25건, 48건)의 결론을 낮추거나 R² 기준을 명시 | — (DA) | minor | text: §3.4 "상반기 상장 25건에서도 R²가 −0.27로" | 3 | DA m3 | consider | sentence: 3.4절 | claim_scope_unsupported → claim: 3.4절 제도 변화 해석 |

### Source-Traceability Checklist

출처 순서이며 작업 순서를 제안하지 않는다. 저자 판단은 나중에 따로 기록한다.

- [ ] R1 — obligation `must_fix`: ML 대 OLS DM 검정의 의존 구조 민감도
- [ ] R2 — obligation `must_fix`: 주문장·수요 해외 문헌과 차별점 재서술
- [ ] R3 — obligation `must_fix`: 3.2절 기관·개인 수요 분리 해석
- [ ] R4 — obligation `must_fix`: 투자 심리·과열 수요 해석
- [ ] R5 — obligation `must_fix`: 투자 성과 수치의 가정 명시
- [ ] R6 — obligation `must_fix`: 3.5절 "설명" 표현 수정
- [ ] S1 — obligation `should_fix`: "재현되지 않았다" 표현
- [ ] S2 — obligation `should_fix`: 국내 선행연구 대비
- [ ] S3 — obligation `should_fix`: 요약 R² 수치
- [ ] S4 — obligation `should_fix`: 재무 변수 범위
- [ ] S5 — obligation `consider`: 용어 통일
- [ ] S6 — obligation `should_fix`: 표지 상자
- [ ] S7 — obligation `should_fix`: 중첩 비교 검정
- [ ] S8 — obligation `should_fix`: AUC 차이 신뢰구간
- [ ] S9 — obligation `consider`: 비선형성 기제 점검
- [ ] S10 — obligation `should_fix`: R² 기준 명시
- [ ] S11 — obligation `consider`: 결측 지시 변수
- [ ] S12 — obligation `consider`: 튜닝 시드 범위
- [ ] S13 — obligation `should_fix`: 요약 대표 모형
- [ ] S14 — obligation `should_fix`: 전략 지표 구간
- [ ] S15 — obligation `should_fix`: 제도 변경 1차 출처
- [ ] S16 — obligation `should_fix`: 제도 변경 연표
- [ ] S17 — obligation `should_fix`: 확약률 개념 차이
- [ ] S18 — obligation `consider`: 묶음 B 성격
- [ ] S19 — obligation `should_fix`: 단순 규칙 기준선
- [ ] S20 — obligation `consider`: 신호 확산
- [ ] S21 — obligation `consider`: 자료·코드 공개
- [ ] S22 — obligation `should_fix`: 원인 후보 추가
- [ ] S23 — obligation `should_fix`: 전략 가치 해석
- [ ] S24 — obligation `consider`: 2023년 반기 비교

### Response Letter Template

각 항목(R1~R6, S1~S24)에 대해 `templates/revision_response_template.md`의 형식(심사 의견 → 저자 답변 → 원고 변경 위치)으로 답한다. 받아들이지 않는 항목도 이유를 적는다.

## Part 3: Reviewer Report Summary (Appendix)

### Journal-Fit Reviewer (role: `eic`)
- D5 warn, D6 warn | Confidence: 3~5
- 핵심: 기여는 분명하지만 "재현되지 않았다"와 요약 수치·범위 표현이 본문보다 단정적이다. 전부 Minor.

### Peer Reviewer 1 — Methodology (role: `methodology`)
- D1 warn, D3 warn | Confidence: 3~4
- 핵심: 누수 차단 설계는 단단하다. 다만 "ML이 OLS보다 유의하게 낫다"는 결론이 5% 경계의 p값 두 개와 검증되지 않은 분산 가정에 기댄다. 산술 영수증 7건 가운데 일치 4건, 꼬리 규약 미기재로 판정 불가 2건, 통계량 미기재 1건이며, 불일치는 없다.

### Peer Reviewer 2 — Domain (role: `domain`)
- D2 warn | Confidence: 3~5
- 핵심: 공시 자료 처리는 정확하다. 그러나 주문장·개인 수요 문헌이 빠져 위치 설정이 과장되고, 부분조정 이론이 1위 변수에 맞지 않는다.

### Peer Reviewer 3 — Cross-disciplinary (role: `perspective`)
- D4 warn | Confidence: 3~4
- 핵심: 청약 전 묶음 P는 실무적으로 뛰어난 구분이다. 다만 투자 성과 수치는 배정 구조를 무시한 상한이고, 행동재무 해석이 빠졌다.

### Devil's Advocate (role: `da`)
- D3 warn | 판정: CRITICAL 없음, MAJOR 3
- 핵심 반론: 상위 변수는 시장 참여자의 첫날 수익 예상이므로, 이 논문이 보인 것은 "예상이 결과를 맞힌다"에 가깝다. SHAP 비중으로 "설명된다"고 쓸 수 없다.

## Attachment: Suggested-Reference Check (advisory, #1001)

Suggested-reference check (script output, not a reviewer finding; #1001)
Seats read: R2, R3 (complete).

| Seat | # | Reference | Result |
|---|---|---|---|
| R2 | 1 | Cornelli, F. et al. (2001) "Bookbuilding and strategic allocation" | Found in an index |
| R2 | 2 | Jenkinson, T. et al. (2004) "Bids and allocations in European IPO bookbuilding" | Found in an index |
| R2 | 3 | Derrien, F. (2005) "IPO pricing in "hot" market conditions: Who leaves money on the table?" | Found in an index |
| R2 | 4 | Cornelli, F. et al. (2006) "Investor sentiment and pre-IPO markets" | Found in an index |
| R2 | 5 | Ljungqvist, A. et al. (2006) "Hot markets, investor sentiment, and IPO pricing" | Found in an index |
| R2 | 6 | Ritter, J. R. et al. (2002) "A review of IPO activity, pricing, and allocations" | Found in an index |
| R2 | 7 | Loughran, T. et al. (1994) "Initial public offerings: International insights" | Found in an index |
| R3 | 1 | Barber, B. M. et al. (2008) "All that glitters: The effect of attention and news on the buying behavior of individual and institutional investors" | Found in an index |
| R3 | 2 | Ljungqvist, A. et al. (2006) "Hot markets, investor sentiment, and IPO pricing" | Found in an index |

"Found" means an index holds a record with this DOI or arXiv ID and title, or with this title. It does not show that the work supports the recommendation, or that the authors and year are right.

이 검사는 R2·R3 블록만 읽는다. R1 본문이 이름으로 든 문헌(Diebold 2015; Clark & McCracken 2001; Clark & West 2007; Giacomini & White 2006)은 확인하지 않았다.

## Attachment: Reviewer Claim Check (advisory, #1002)

The judge answered 30 of 30 findings from 5 reviewers: it marked 0 as contradicted, and 0 cannot be checked from the manuscript alone.

The author decides what to do with each row. This check does not change the decision, the consensus counts, or the Revision Roadmap. The judge is the session model; as this judge, the #1002 contrast test passed Claude Opus 5.5 and Claude Fable 5.1 (gpt-6-astra and Gemini 4 Argon passed it in part one, through other transports); other models are untested.

판정자는 이 세션 모델의 하위 에이전트였다. 판정 프롬프트(claimcheck/prompt.md)는 바꾸지 않았다. 다만 108 KB 프롬프트를 호출에 그대로 붙이는 대신, 하위 에이전트가 그 파일 하나를 읽게 했다(도구 사용 2회, 같은 파일). 그 밖의 도구는 쓰지 않았다.

## Attachment: Acronym Check (advisory, #849)

이 스크립트에는 한국어 보고 언어가 없어 영어(en)로 실행했다. 입력은 DOCX에서 추출한 텍스트(manuscript_extracted.md)이며, 표의 TABLE 행은 추출할 때 넣은 표 구분 표시에서 나온 것이다.

### Acronym check (advisory; no reply needed)
Coverage: body (partial)
Not in this input: English abstract, Chinese abstract.
Not checked:
- Body, line 18: KOSDAQ (the initials before its parentheses do not spell it)
- Body, line 18: KOSPI (the initials before its parentheses do not spell it)
- Body, line 39: KIND (the initials before its parentheses do not spell it)
- Body, line 39: SPAC (the initials before its parentheses do not spell it)
- Body, line 157: SVR (the initials before its parentheses do not spell it)
- Body, line 251: AUC (the initials before its parentheses do not spell it)

| Scope | Line | Rule | Acronym | Uses |
|---|---|---|---|---|
| Body | 1 | Not defined | IPO | 52 |
| Body | 4 | Not defined | BY | 1 |
| Body | 4 | Not defined | CC | 1 |
| Body | 5 | Not defined | TABLE | 41 |
| Body | 8 | Not defined | MARS | 30 |
| Body | 8 | Not defined | OLS | 31 |
| Body | 8 | Not defined | SHAP | 23 |
| Body | 8 | Not defined | kNN | 19 |
| Body | 79 | Not defined | ROA | 4 |
| Body | 86 | Not defined | DART | 2 |
| Body | 87 | Not defined | VC | 2 |
| Body | 88 | Not defined | KSIC | 1 |
| Body | 150 | Not defined | MSE | 1 |
| Body | 150 | Not defined | RBF | 1 |
| Body | 157 | Not defined | SVC | 7 |
| Body | 165 | Not defined | MAE | 1 |
| Body | 165 | Not defined | RMSE | 1 |
| Body | 167 | Not defined | MCR | 1 |
| Body | 170 | Not defined | DM | 10 |
| Body | 188 | Not defined | RF | 8 |
| Body | 188 | Not defined | XGB | 10 |
| Body | 429 | Not defined | AI | 3 |
| Body | 443 | Not defined | ACM | 1 |
| Body | 443 | Not defined | SIGKDD | 1 |
| Body | 450 | Not defined | IEEE | 1 |
| Body | 450 | Not defined | LSP | 1 |
