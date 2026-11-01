from __future__ import annotations

from datetime import date, datetime
from math import isnan
from pathlib import Path

from ipo_ml.missing import missing_value


CHANGE_DATE = date(2023, 6, 26)
PRE_CHANGE_REGIME = "pre_2023-06-26"
POST_CHANGE_REGIME = "from_2023-06-26_60_to_400_percent"


def listing_day_price_limit_regime(
    listing_date: date | datetime | str | float | None,
    *,
    record_id: str | None = None,
    missing_log_path: Path | None = None,
) -> str | float:
    is_missing_float = isinstance(listing_date, float) and isnan(listing_date)
    is_missing_datetime = isinstance(listing_date, datetime) and listing_date != listing_date
    if listing_date is None or listing_date == "" or is_missing_float or is_missing_datetime:
        log_kwargs = {"record_id": record_id}
        if missing_log_path is not None:
            log_kwargs["log_path"] = missing_log_path
        return missing_value(
            "상장일_가격제한제도",
            "derived",
            reason="listing_date_missing",
            **log_kwargs,
        )

    if isinstance(listing_date, datetime):
        normalized_date = listing_date.date()
    elif isinstance(listing_date, date):
        normalized_date = listing_date
    elif isinstance(listing_date, str):
        normalized_date = date.fromisoformat(listing_date)
    else:
        raise TypeError("listing_date must be a date, ISO date string, or missing value")

    return POST_CHANGE_REGIME if normalized_date >= CHANGE_DATE else PRE_CHANGE_REGIME