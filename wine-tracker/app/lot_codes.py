"""
Bottling date hidden in a wine's lot code.

The lot code is mandatory on wine but its format is up to the bottler. Many
bottlers build it from the bottling date; the common layouts are read here:

    YYDDD    L26145     day 145 of 2026
    DDDYY    L07424     day 74 of 2024
    DDMMYY   L300322    30 March 2022
    YDDD     L6016      day 16 of a year ending in 6
    n/YY     L11/19     month (1-12) or day of the year, then the year

A code is only decoded when exactly one layout gives a plausible date: not in
the future, not older than MAX_AGE_YEARS and, for a known vintage, not before
its harvest nor more than MAX_YEARS_AFTER_VINTAGE years after it. Anything else
returns None. The result is a bottling date, which is
not the vintage: see vintage_hint().
"""
import re
from datetime import date, timedelta

MAX_AGE_YEARS = 20
MAX_YEARS_AFTER_VINTAGE = 10    # later than that it is a misread code, not a bottling
# Wines normally sold within a year of the harvest; red and sparkling wines are
# aged for anything from months to many years, so their vintage is not guessed.
YOUNG_TYPES = ("Weisswein", "Rosé")
LAST_MONTH_OF_PREVIOUS_HARVEST = 8


def _day_of_year(year, day):
    if not 1 <= day <= 366:
        return None
    result = date(year, 1, 1) + timedelta(days=day - 1)
    return result if result.year == year else None


def _calendar_day(year, month, day):
    try:
        return date(year, month, day)
    except ValueError:
        return None


def _candidates(code, today, vintage):
    """Dates the code can stand for, as (date, has_day, sure) tuples."""
    match = re.match(r"(\d+)(?:/(\d+))?", code)
    if not match:
        return []
    digits, after_slash = match.groups()
    n = len(digits)
    found = []

    if after_slash is not None:
        if n > 3 or len(after_slash) != 2:
            return []
        number, year = int(digits), 2000 + int(after_slash)
        if number <= 31 and int(after_slash) <= 12:
            return []                       # may just as well be day/month
        if 1 <= number <= 12:
            found.append((_calendar_day(year, number, 1), False, True))
        else:
            found.append((_day_of_year(year, number), True, True))
    elif n == 6:
        a, b, c = int(digits[:2]), int(digits[2:4]), int(digits[4:])
        found.append((_calendar_day(2000 + c, b, a), True, True))      # DDMMYY
        found.append((_calendar_day(2000 + a, b, c), True, True))      # YYMMDD
    elif n == 5:
        found.append((_day_of_year(2000 + int(digits[:2]), int(digits[2:])), True, True))   # YYDDD
        found.append((_day_of_year(2000 + int(digits[3:]), int(digits[:3])), True, True))   # DDDYY
    elif n == 4:
        # YDDD: the decade is not in the code. With a vintage it is the first
        # matching year from the harvest on, else the most recent one.
        last_digit, day = int(digits[0]), int(digits[1:])
        years = [y for y in range(today.year - MAX_AGE_YEARS, today.year + 1) if y % 10 == last_digit]
        if vintage:
            years = [y for y in years if y >= vintage][:1]
        else:
            years = years[-1:]
        for year in years:
            found.append((_day_of_year(year, day), True, bool(vintage)))

    oldest = today.year - MAX_AGE_YEARS
    harvest = date(vintage, LAST_MONTH_OF_PREVIOUS_HARVEST, 1) if vintage else None
    return [
        c for c in found
        if c[0] and oldest <= c[0].year and c[0] <= today
        and (not harvest or harvest <= c[0] and c[0].year <= vintage + MAX_YEARS_AFTER_VINTAGE)
    ]


def decode_lot(lot, today=None, vintage=None):
    """Bottling date of a lot code as {"year", "month", "sure"}, or None.

    "month" is None when only the year is known. "sure" is False when the
    decade had to be assumed.
    """
    if not isinstance(lot, str):
        return None
    today = today or date.today()
    try:
        vintage = int(vintage) if vintage else None
    except (TypeError, ValueError):
        vintage = None

    code = lot.strip().upper()
    code = re.sub(r"^(LOTTO|LOTE|LOT|L)\s*(N[°º.]?)?[\s.:]*", "", code)
    candidates = _candidates(code, today, vintage)
    years = {c[0].year for c in candidates}
    if len(years) != 1:
        return None
    months = {c[0].month for c in candidates}
    return {
        "year": years.pop(),
        "month": months.pop() if len(months) == 1 else None,
        "sure": all(c[2] for c in candidates),
    }


def vintage_hint(bottled, wine_type):
    """Likely vintage of a wine without one, from its bottling date, or None.

    Only for young white and rosé wines bottled before the next harvest, and
    only when the bottling year is certain: they are the harvest of the year
    before. For everything else the bottling date says too little.
    """
    if not bottled or not bottled["sure"] or wine_type not in YOUNG_TYPES:
        return None
    if not bottled["month"] or bottled["month"] > LAST_MONTH_OF_PREVIOUS_HARVEST:
        return None
    return bottled["year"] - 1


def lot_info(lot, wine_type=None, vintage=None, today=None):
    """Everything the UI shows about a lot code, or None if it is not decoded.

    "bottled" is "YYYY-MM" or "YYYY"; "vintage_hint" is only set for a wine
    without a vintage.
    """
    bottled = decode_lot(lot, today=today, vintage=vintage)
    if not bottled:
        return None
    text = f"{bottled['year']}-{bottled['month']:02d}" if bottled["month"] else str(bottled["year"])
    return {
        "bottled": text,
        "sure": bottled["sure"],
        "vintage_hint": None if vintage else vintage_hint(bottled, wine_type),
    }
