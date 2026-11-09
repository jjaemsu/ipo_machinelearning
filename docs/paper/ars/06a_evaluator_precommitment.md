## Contract Paraphrase

- D1 독창성: 원논문을 다시 말하는 데 그치지 않고, 한국에서만 관측되는 공모 과정 수요 정보의 기여, 시간 순서 평가와 검정으로 본 머신러닝 우위의 크기처럼 새 증거를 내는가.
- D2 방법의 엄밀성: 연구 문제에 맞는 설계인가(미래 정보 차단, 같은 종목 짝지은 검정, 전처리 누수 방지), 재현 가능하게 기술되었는가, 사후적 결정과 한계를 밝혔는가.
- D3 근거의 충분성: 모든 주장에 표·그림 번호나 인용이 붙어 있는가, 유리한 결과만 고르지 않았는가(불리한 결과: 원논문 미재현, 손실 분류에서 로짓과 차이 없음, 탐색 확대 무효과).
- D4 논증의 일관성: 서론의 연구 문제 → 결과 → 논의 → 결론이 같은 답을 내는가, 장 사이에 숫자나 주장이 서로 어긋나지 않는가.
- D5 문장 품질: 문장이 명확하고, 용어와 표기(로짓, 묶음 이름, 표·그림 번호, 인용 형식)가 일관되며, 졸업논문 양식에 맞는가.

## Scoring Plan

### D1: originality
- dimension_id: D1
- what_to_look_for: 한국 수요 정보의 추가 기여를 같은 틀에서 정량화한 결과, 청약 전 묶음 P, 원논문 결과의 재현 여부에 대한 직접 비교
- what_triggers_block: 기여가 원논문의 단순 반복으로만 서술됨
- what_triggers_warn: 기여 주장이 국내 선행연구(최연지, 배재권)와의 차이를 밝히지 않음

### D2: methodological_rigor
- dimension_id: D2
- what_to_look_for: 시간 순서 창 정의, 검증 기준값을 테스트 자료로 고르지 않음, 전처리를 학습 자료로만 맞춤, 검정 통계량 정의, 강건성의 같은 종목 비교
- what_triggers_block: 표본 외 결과에 미래 정보가 섞인 설계, 또는 그런 서술
- what_triggers_warn: 사후적 결정(3구간 경계, MARS 탐색, 보조 묶음)이 공개되지 않음, 다중 비교 미보정 미언급

### D3: evidence_sufficiency
- dimension_id: D3
- what_to_look_for: 수치 주장마다 표·그림 근거, 원논문 수치의 출처(Table/Fig 번호), 불리한 결과의 보고
- what_triggers_block: 본문 수치가 표와 다르거나 근거 없는 수치 주장
- what_triggers_warn: 해석(예: 로그 변환으로 선형 모형이 근사)이 검증 없이 단정됨

### D4: argument_coherence
- dimension_id: D4
- what_to_look_for: 연구 문제 1~5와 3.5절·4.1절 답의 대응, 요약과 본문 수치의 일치, 장 간 용어 일관성
- what_triggers_block: 요약이나 결론이 본문과 반대되는 주장을 함
- what_triggers_warn: 같은 결과를 장마다 다른 숫자나 표현으로 서술

### D5: writing_quality
- dimension_id: D5
- what_to_look_for: 문장 길이와 명료성, 조사·어미 오류, 표기 일관성(로지스틱 회귀/로짓, 묶음 A·B·C·P), 표·그림 번호 순서
- what_triggers_block: 읽을 수 없을 정도의 문장, 양식 위반
- what_triggers_warn: 지나치게 긴 문장, 같은 표현의 반복, 번호 누락

criteria_binding_unavailable: 제출처(졸업논문)의 심사 기준 목록을 저자가 제공하지 않아 일반 기준으로 평가한다.

[PRE-COMMITMENT-ACKNOWLEDGED]
