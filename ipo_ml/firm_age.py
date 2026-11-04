"""OpenDART 기업개황(company.json)의 설립일로 업력(Firm Age)을 만든다.

  firm_age = 상장연도 - 설립연도   (원논문: number of years from founding year to the IPO year)

- 설립일은 기업개황의 est_dt(법인 설립일)다. 지주회사·물적분할 신설법인은 설립일이 실제 영업 기간보다 짧다
  (예: LG에너지솔루션 2020-12-01 설립 -> 업력 2년). 원논문의 Field-Ritter 창업연도와 개념이 다르다(한계).
- 설립일이 상장일보다 뒤이거나 비어 있으면 결측.
- 기업개황의 결산월(acc_mt)도 함께 남긴다(비12월 결산 확인용).

실행: python -m ipo_ml.firm_age  (build_sample 이후. 첫 실행은 기업개황 약 940건을 1초 간격으로 받는다)
산출물: data/interim/firm_age.csv
"""

from __future__ import annotations

import csv
import json
from datetime import date

from ipo_ml.cache import PROJECT_ROOT, CachedHttpClient
from ipo_ml.dart_api import dart_request


INTERIM = PROJECT_ROOT / "data/interim"


def firm_age(est_dt: str, listing: date) -> tuple[object, str]:
    """(업력, 이슈). est_dt는 'YYYYMMDD'."""
    if len(est_dt) != 8 or not est_dt.isdigit():
        return "", "설립일 없음"
    founded = date(int(est_dt[:4]), int(est_dt[4:6]), int(est_dt[6:8]))
    if founded > listing:
        return "", "설립일이 상장일보다 뒤"
    return listing.year - founded.year, ""


def _read(name: str) -> list[dict[str, str]]:
    with (INTERIM / name).open(encoding="utf-8-sig") as file:
        return list(csv.DictReader(file))


def main() -> None:
    client = CachedHttpClient()
    rows = []
    for index, row in enumerate(_read("ipo_sample.csv"), start=1):
        response = dart_request(client, "company.json", {"corp_code": row["corp_code"]})
        payload = json.loads(response.body) if response.ok and response.body else {}
        est_dt = (payload.get("est_dt") or "").strip()
        age, issue = firm_age(est_dt, date.fromisoformat(row["listing_date"]))
        if payload.get("status") != "000":
            issue = f"기업개황 실패 {payload.get('status') or response.status}"
        rows.append({
            "stock_code": row["stock_code"], "name": row["name"], "listing_date": row["listing_date"],
            "est_dt": est_dt, "acc_mt": payload.get("acc_mt") or "", "firm_age": age, "issue": issue,
        })
        if index % 100 == 0:
            print(f"[{index}] 진행 중", flush=True)
    with (INTERIM / "firm_age.csv").open("w", encoding="utf-8-sig", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    ages = sorted(row["firm_age"] for row in rows if row["firm_age"] != "")
    print(f"표본 {len(rows)}건 중 업력 {len(ages)}건, 최소 {ages[0]}, 중앙값 {ages[len(ages) // 2]}, 최대 {ages[-1]}")
    print("  이슈:", sorted({row["issue"] for row in rows if row["issue"]}))
    print("  결산월:", {month: sum(row["acc_mt"] == month for row in rows) for month in sorted({row["acc_mt"] for row in rows})})


if __name__ == "__main__":
    main()
