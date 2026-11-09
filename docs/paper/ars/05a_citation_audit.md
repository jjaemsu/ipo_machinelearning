# Phase 5a: 참고문헌 검증 보고 (2026-11-09)

정책: Citation Verification = strict, Retraction Policy = strict (`01_paper_configuration_record.md`).
방법: Crossref API(`api.crossref.org`) 서지 검색, doi.org 핸들 API로 DOI 해석 확인, Crossref `updates:` 필터로 철회·정정 공지 검색. DOI가 없는 문헌은 원문 PDF 또는 웹 검색으로 확인.

## 결과 요약
- 참고문헌 20편, 본문 인용 20편. 인용-목록 불일치(고아) 없음.
- DOI 17편: 모두 doi.org에서 해석되고, 서지(저자, 제목, 학술지, 권·호·쪽, 연도)가 Crossref와 일치한다. 참고문헌에 DOI를 추가하였다.
- 철회·정정 공지: 17편 모두 없음(Crossref `updated-by` 비어 있음, `updates:` 공지 0건).
- DOI 없는 문헌 3편: 아래와 같이 확인.
- 완성 처리를 막는 항목: 없음.

## 개별 확인
| 키 | 확인 방법 | 결과 |
|---|---|---|
| colak | Crossref, DOI 10.1016/j.jbankfin.2025.107500 | 일치 (JBF 178, 107500, 2025) |
| rock, bs, hanley | Crossref | 일치 (JFE 15(1-2) 187-212; 24(2) 343-361; 34(2) 231-250) |
| lr2004 | Crossref에 학술지판 DOI 없음(2002 SSRN 판만 있음). IDEAS/RePEc `fma:fmanag:loughranritter04` | Financial Management 33(3), pp. 5-37, 2004 확인. DOI 없이 인용 |
| ls2002, yung | Crossref | 일치 (JF 57(3) 1171-1200; JFE 89(1) 192-208) |
| choi | 원문 PDF 표지(사용자 폴더) | "머신러닝 알고리즘을 활용한 신규공모주 수익률 예측", 연세대학교 일반대학원 산업공학과 석사학위논문, 2021년 12월 제출. 소속을 원문대로 고침. DOI 없음 |
| bae | 원문 PDF 첫 쪽(사용자 폴더) | 로고스경영연구 21(2), pp. 249-268, 2023.06 확인. **원문에 인쇄된 DOI 10.22724/LMR.2023.21.2.249는 doi.org에서 해석되지 않는다(Handle Not Found, 2026-11-09 확인).** 같은 학술지의 2022년 DOI(예: 10.22724/LMR.2022.20.1.1)는 해석되므로 2023년 호의 DOI가 등록되지 않은 것으로 보인다. 엄격 정책상 해석되지 않는 DOI를 쓰면 완성 처리가 막히므로 DOI 없이 인용하고, 문헌의 실재는 원문 PDF로 확인하였다 |
| zou, friedman, breiman, chen, lundberg | Crossref | 일치 |
| dm, nw, hln, delong, sunxu, ct | Crossref | 일치 (nw·delong은 Crossref에 시작 쪽만 있으나 원문 쪽 범위 703-708, 837-845와 일치) |

## 저자 확인이 필요한 점
- bae의 DOI: 학회(한국로고스경영학회) 또는 KCI에서 2023년 호 DOI가 나중에 등록되면 그때 추가할 수 있다.
- choi의 연도: 원문 표지의 제출 연도(2021)를 따랐다. 학위 수여 연도(2022년 2월로 추정)로 적으라는 학과 지침이 있으면 바꾼다.
