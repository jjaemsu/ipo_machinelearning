## Paper Configuration Record

확정: 2026-11-09 (저자 답변: 1 그대로, 2 엄격, 3 엄격, 4 생략, 5 없음)

| Parameter | Value |
|-----------|-------|
| **Topic** | 머신러닝을 활용한 한국 IPO 상장 첫날 수익률 예측: 공모 과정 수요 정보의 역할 |
| **Research Question** | 서론 1.2절의 5개 연구 문제(원논문 변수의 예측력 / 수요 정보의 추가 기여 / 시간 순서 평가·검정에서 머신러닝 우위 / 주요 변수와 비선형성 / 투자 전략의 경제적 가치) |
| **Paper Type** | IMRaD(실증). 장 구성은 양식: 1. 서론 / 2. 연구 방법 및 결과 / 3. 논의 / 4. 결론 및 토론 |
| **Discipline** | 컴퓨터공학(머신러닝 응용) + 실증 재무(IPO) |
| **Target Journal** | 한국외국어대학교 컴퓨터공학부 2027.02 졸업논문(`졸업논문_양식.docx`) |
| **Venue Profile** | absent (저자 진술: 쪽수 제한 없음) |
| **Citation Format** | 양식의 번호식 [n], 첫 인용 순서(IEEE 계열) |
| **Output Format** | DOCX(양식 파일에 본문 주입, `docs/paper/build_thesis.py`) + Word PDF 렌더링 확인 |
| **Body Language** | 한국어(학술 용어 영어 병기) |
| **Abstract** | 한글 요약 + 영문 요약(양식). ARS 언어 쌍 등록부에 ko-en이 없어 `abstract_bilingual_agent` 대신 양식에 맞춰 직접 작성 |
| **Word Count Target** | 제한 없음(완성 시 25~30쪽 예상) |
| **Existing Materials** | 연구 문제, 참고문헌 20편(원논문·국내 2편 PDF 확인), 분석 결과 전부(2026-11-09 실행, `data/processed/`), 그림(`docs/figures/`), 작성된 절(1장, 2.1~2.3, 4.3·4.4, 감사의 글), 양식 |
| **Co-Authors** | single-author |
| **Funding** | no funding |
| **Style Profile** | null |
| **Domain Evidence Profile** | unknown_user_defined `[NO-PROFILE-NEUTRAL]` — 문헌 단계(Phase 1)를 건너뛰므로(기존 20편 유지) 적용 대상이 없음 |
| **Citation Verification** | strict — DOI/arXiv ID 조회가 실패하는 인용은 완성 처리를 막는다. DOI가 없는 문헌(학위논문, 국내 학술지)은 웹 검색으로 실재와 서지를 확인 |
| **Retraction Policy** | strict — 현재 철회된 문헌은 완성 처리를 막는다 |
| **Operational Mode** | full (Phase 1 생략) |

### Notes
- 필수 기재 사항(자료 공개, 연구윤리, CRediT, 이해 상충, 연구비 진술)은 저자 결정으로 생략한다. 이유: 졸업논문 양식에 해당 칸이 없음. 감사의 글은 저자 결정(2026-11-09)으로 뺐다. 생성형 AI 활용 문장은 "생성형 AI 활용:" 머리말로 남긴다.
- 이미 작성된 절은 유지하고, 모의 심사(Phase 6)에서 문제가 나오면 수정한다.
- 수치는 원고에 손으로 옮기지 않고 빌드할 때 CSV에서 읽는다(`docs/paper/thesis_content.py`).
- Material Passport는 이 실행(academic-paper 단독)에서 만들지 않으므로, 두 엄격 정책은 이 기록과 Phase 5a 점검에서 적용한다.
