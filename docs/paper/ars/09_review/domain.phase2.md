contract_role: domain

## Dimension Scores

### D1: methodology_rigor
score: not_assessed

### D2: domain_accuracy
score: warn
trigger: "literature coverage omits relevant strands, or some institutional statements lack adequate support or appropriate sources"

### D3: argumentative_coherence
score: not_assessed

### D4: cross_disciplinary_relevance
score: not_assessed

### D5: writing_and_structure
score: not_assessed

### D6: venue_fit_and_contribution
score: not_assessed

## Review Body

한국 공모 절차와 공시 문서를 다루는 방식은 정확하고 꼼꼼하다. 증권신고서, 최종 투자설명서, 증권발행실적보고서 가운데 어느 문서에서 어느 시점의 값을 가져오는지 변수마다 적었다. 원본 신고서의 최초 밴드로 공모가 수정률을 계산한 것, 확약률과 일반청약 경쟁률에 원문 대조 규칙을 둔 것은 한국 IPO 자료를 직접 다뤄 본 사람만 아는 함정을 피한 것이다. 가격제한폭 수치(변경 전 −37%~+160%, 변경 후 −40%~+300%)도 공모가 대비 시초가 범위와 상장일 등락폭을 곱해 보면 맞는다. 사실 오류 때문에 연구 문제가 무너지는 곳은 찾지 못했으므로 D2는 block이 아니다.

D2를 warn으로 매긴 이유는 문헌 범위와 이론 해석에 두 가지 빈틈이 있어서다. 첫째, 이 논문은 한국이 투자자 수요를 직접 관측할 수 있다는 점을 미국과의 차별점으로 내세운다. 그런데 기관의 주문장(order book) 자료로 수요와 공모가·배정의 관계를 직접 분석한 연구가 이미 있다. Cornelli & Goldreich(2001)와 Jenkinson & Jones(2004)는 유럽 IPO의 주문장 자료를 썼고, 개인투자자 수요와 첫날 수익률의 관계는 Derrien(2005)과 Cornelli, Goldreich & Ljungqvist(2006)가 다뤘다. 이 문헌을 다루지 않으면 "한국만의 정보"라는 위치 설정이 실제보다 강하게 읽힌다. 둘째, 3.2절은 결과를 정보 수집 이론과 부분조정 현상으로 해석한다. 이 이론이 설명하는 대상은 기관 수요가 공모가에 덜 반영되는 현상이다. 그런데 중요도 1위인 일반청약 경쟁률은 공모가가 확정된 뒤에 형성되는 개인투자자 수요로, 공모가 결정에 쓰이는 정보가 아니다. 이 변수의 예측력은 부분조정보다 개인투자자 심리·과열 수요 문헌(Derrien 2005; Ljungqvist, Nanda & Singh 2006)과 더 직접 연결된다. 그러므로 현재 해석은 1위 변수를 설명하지 못한다.

국내 문헌은 두 편(학술지 1, 석사논문 1)뿐이다. 한국 IPO의 저평가, 수요예측과 배정, 의무보유확약, 청약 경쟁률을 다룬 국내 학술지 실증연구가 기존 결과로 다뤄지지 않았다. 그래서 "수요 정보가 중심"이라는 결론이 국내에서 이미 알려진 사실의 재확인인지 새 증거인지 독자가 판단하기 어렵다. 배재권[5]이 이미 청약 경쟁률과 확약 비율을 주요 결정 요인으로 보고했다는 점을 본문도 적고 있다. 다만 어떤 국내 연구가 빠졌는지 나는 이 세션에서 서지를 확인하지 못했으므로, 아래 W2는 검색 단서로만 제시하고 Minor로 둔다.

제도 서술에서는 출처와 표본 기간 중 제도 변화가 문제다. 2023년 가격제한폭 변경의 근거로 [5, 7]을 인용하는데, [7]은 2021년 학위논문이라 2023년 제도를 근거할 수 없다. 거래소 규정이나 보도자료 같은 1차 출처가 맞다. 표본 기간에는 가격제한폭 외에도 일반청약 배정 방식(균등배정 도입, 중복청약 제한)과 수요예측 운영 방식에 변화가 있었던 것으로 안다. 이 변화들은 일반청약 경쟁률과 확약률의 분포와 의미를 바꿀 수 있으므로 시간 순서 평가에 직접 영향을 준다. 시행 시점은 내가 1차 자료로 확인하지 않았으니 저자가 금융위원회·금융투자협회 자료로 확인해야 한다.

권하는 문헌(아래 목록의 제목·저자·연도는 기억에 근거하며 DOI는 확인하지 않았다):

~~~yaml suggested-references
- title: "Bookbuilding and strategic allocation"
  authors: ["Cornelli, F.", "Goldreich, D."]
  year: "2001"
  doi: null
  arxiv_id: null
- title: "Bids and allocations in European IPO bookbuilding"
  authors: ["Jenkinson, T.", "Jones, H."]
  year: "2004"
  doi: null
  arxiv_id: null
- title: "IPO pricing in \"hot\" market conditions: Who leaves money on the table?"
  authors: ["Derrien, F."]
  year: "2005"
  doi: null
  arxiv_id: null
- title: "Investor sentiment and pre-IPO markets"
  authors: ["Cornelli, F.", "Goldreich, D.", "Ljungqvist, A."]
  year: "2006"
  doi: null
  arxiv_id: null
- title: "Hot markets, investor sentiment, and IPO pricing"
  authors: ["Ljungqvist, A.", "Nanda, V.", "Singh, R."]
  year: "2006"
  doi: null
  arxiv_id: null
- title: "A review of IPO activity, pricing, and allocations"
  authors: ["Ritter, J. R.", "Welch, I."]
  year: "2002"
  doi: null
  arxiv_id: null
- title: "Initial public offerings: International insights"
  authors: ["Loughran, T.", "Ritter, J. R.", "Rydqvist, K."]
  year: "1994"
  doi: null
  arxiv_id: null
~~~

### S1: 원논문 변수의 상장 후 정보 문제를 정확히 짚었다

원논문의 기관 보유 변수가 상장 후 분기 말 13F 보유라는 점을 밝히고, 상장 전에 관측할 수 있는 개념으로 바꿨다. 해외 변수 체계를 그대로 옮기지 않고 시점 정의부터 다시 따진 점이 이 논문의 신뢰도를 높인다.

**Evidence Anchor**: text: §2.1.3 "상장 후 첫 분기 말의 13F 기관 보유 비율로서 상장 뒤에야 알 수 있는 정보이다"

### S2: 공시 원문의 표기 오류에 대비한 검증 규칙이 있다

확약률과 일반청약 경쟁률을 원문의 다른 값과 대조해서 맞을 때만 쓴다. 한국 공시 자료를 직접 추출하는 연구에서 흔히 빠지는 절차다.

**Evidence Anchor**: text: §2.1.4 "확약률은 계산값이 원문에 적힌 비율과 일치할 때"

### S3: 공모가 수정률의 순위 하락을 제도 차이로 설명한다

원논문 1위 변수가 중위권으로 내려간 이유를, 한국에서는 수정의 원인인 수요 자체가 공시되기 때문으로 설명한다. 제도 차이를 결과 해석에 연결한 좋은 예다.

**Evidence Anchor**: text: §3.2 "미국에서는 공모가 수정률이 관측되지 않는 수요를 대신 반영하지만"

### W1: 주문장·수요 자료를 직접 쓴 해외 연구가 빠져 "한국만의 정보"라는 위치 설정이 과장된다

**Problem**: 이 논문은 직접적 수요 관측을 한국의 차별점으로 제시한다. 그러나 기관 주문장 자료(Cornelli & Goldreich 2001; Jenkinson & Jones 2004)나 개인 수요 지표(Derrien 2005; Cornelli, Goldreich & Ljungqvist 2006)로 수요와 공모가·첫날 수익률의 관계를 분석한 연구가 이미 있다.
**Evidence Anchor**: text: §1.1 "한국에서는 투자자 수요를 직접 관측할 수 있다"
**Why it matters**: 한국의 차이는 수요를 관측할 수 있다는 점이 아니라 수요가 상장 전에 공개된다는 점이다. 이 구분이 기여의 정확한 크기를 정한다. 지금은 1.3절 관련 연구가 이 문헌과 대화하지 않는다.
**Suggestion**: 1.3절에 주문장·수요 연구를 다루는 단락을 넣고, 한국의 차이를 "수요 정보가 공개되어 모든 투자자가 상장 전에 쓸 수 있다"로 다시 쓴다.
**Severity**: Major
**Confidence**: 4 — 핵심 전문: IPO 수요예측·배정 문헌

### W2: 한국 IPO 국내 실증 문헌이 두 편뿐이다 [FIELD-NORM UNVERIFIED]

**Problem**: 국내 문헌은 최연지[7]와 배재권[5]뿐이다. 한국 IPO 저평가, 수요예측 경쟁률, 의무보유확약, 일반청약 경쟁률을 다룬 국내 학술지 연구와의 관계가 없다.
**Evidence Anchor**: text: §1.3.2 "국내 연구로 최연지[7]는 2004~2021년 KOSPI·KOSDAQ 신규상장 1,165건에"
**Why it matters**: 수요 정보의 예측력이 국내에서 이미 보고된 결과인지 판단할 수 없다. 기여 주장이 비교 대상 없이 서 있다.
**Suggestion**: [UNVERIFIED] 검색 단서: 재무연구, 증권학회지, 금융공학연구 등에서 "수요예측", "의무보유확약", "청약경쟁률", "IPO 저평가"를 주제어로 한 2010년 이후 국내 실증연구. 찾은 연구의 주요 결과를 1.3.2절에 표로 정리한다.
**Severity**: Minor
**Confidence**: 3 — 국내 문헌 존재는 확실하나 개별 서지를 이 세션에서 확인하지 못함

### W3: 정보 수집·부분조정 이론으로 1위 변수(일반청약 경쟁률)를 설명한다

**Problem**: 3.2절은 수요 정보의 예측력을 정보 수집 이론과 부분조정[2, 3]으로 해석한다. 이 이론은 공모가 결정 전 기관이 드러낸 정보를 다룬다. 일반청약 경쟁률은 공모가 확정 뒤 형성되는 개인 수요다.
**Evidence Anchor**: text: §3.2 "이 결과는 정보 수집 이론과 부분조정 현상[2, 3]"
**Why it matters**: 핵심 결과의 이론적 해석이 1위 변수에 맞지 않는다. 기관 변수(확약률, 기관 경쟁률, 밴드 상단 이상 신청)와 개인 변수(일반청약)를 나눠 해석해야 결과가 무엇을 말하는지 분명해진다.
**Suggestion**: 3.2절을 기관 수요(부분조정)와 개인 수요(투자자 심리·과열 시장)로 나눠 다시 쓴다. 표 16의 정보 성격 분류에서 두 묶음의 중요도 비중을 따로 제시한다.
**Severity**: Major
**Confidence**: 4 — 핵심 전문: 공모가 결정 이론

### W4: 2023년 가격제한폭 변경의 출처가 맞지 않는다

**Problem**: 2023년 6월 26일 전후 가격제한폭을 [5, 7]로 인용하는데, [7]은 2021년 학위논문이다. 1.1절은 같은 사실을 [5]로 인용한다.
**Evidence Anchor**: text: §1.3.3 "이후에는 −40%~+300%이다[5, 7]"
**Why it matters**: 연구 설계의 제도 더미와 강건성 분석이 이 날짜에 기댄다. 2차 문헌보다 1차 출처가 필요하다.
**Suggestion**: 한국거래소 유가증권시장·코스닥시장 업무규정 개정 또는 보도자료를 인용하고 [7]은 뺀다.
**Severity**: Minor
**Confidence**: 5 — 인용 문헌의 발행 연도에서 직접 확인

### W5: 표본 기간 중 공모 배정·수요예측 제도 변화를 다루지 않는다

**Problem**: 가격제한폭 외에 일반청약 배정 방식(균등배정 도입, 중복청약 제한)과 수요예측 운영 규정이 표본 기간에 바뀐 것으로 안다. 논문에는 가격제한 제도 더미만 있다.
**Evidence Anchor**: absence: 1.3.3절과 표 3 — expected 일반청약 배정 방식과 수요예측 규정 변경의 시점과 영향; checked 1.3.3절, 2.1.3절, 표 3, 3.4절, 4.3절
**Why it matters**: 이 변화는 일반청약 경쟁률과 확약률의 분포를 바꿀 수 있다. 그러면 과거 자료로 학습한 관계가 이후 연도에 그대로 적용되지 않는다. 3.4절의 2023년 해석에도 다른 설명 후보가 생긴다.
**Suggestion**: 1.3.3절에 표본 기간의 제도 변경 연표를 넣는다. 시행 시점은 금융위원회·금융투자협회 자료로 확인한다. 주요 변경 시점 전후로 핵심 변수 분포를 비교하거나 시점 더미를 넣은 강건성 분석을 추가한다.
**Severity**: Minor
**Confidence**: 3 — 제도 변경의 존재는 알지만 시행일을 1차 자료로 확인하지 않음

### W6: 확약률을 기관 보유의 대체로 본 개념 대응이 약하다

**Problem**: 13F 보유는 배정과 거래가 끝난 뒤의 보유 결과다. 확약률은 배정 우대를 받으려고 수요예측 때 제시하는 약속의 비율이라 수요 강도 신호에 가깝다. 논문도 표 16에서 확약률을 수요 정보로 분류한다.
**Evidence Anchor**: text: §2.1.3 "같은 개념(기관이 상장 후에도 주식을 보유하는가)을 상장 전에 공시되는 의무보유확약률로 측정하였다"
**Why it matters**: 묶음 A가 "원논문 변수"라는 해석이 약해지고, A와 B의 비교가 원논문 변수 대 한국 정보의 비교라는 해석도 흐려진다. 3.2절 둘째 단서가 이를 일부 인정하지만 변수 정의 단계에서 밝혀야 한다.
**Suggestion**: 2.1.3절에서 확약률이 기관 보유와 다른 점을 적고, 확약률을 A에서 뺀 A′ 묶음의 결과를 보조 분석에 추가한다.
**Severity**: Minor
**Confidence**: 4 — 핵심 전문: 의무보유확약 제도
