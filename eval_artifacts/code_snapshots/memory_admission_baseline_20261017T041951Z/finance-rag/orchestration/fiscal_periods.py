"""Canonical fiscal periods shared by evidence validation and selection."""
import re


def extract_fiscal_periods(text):
    text = str(text or "")
    pattern = r"FY[\s_-]*(\d{4}|\d{2})(?:[\s_-]*Q([1-4]))?|Q([1-4])[\s_-]*FY[\s_-]*(\d{4}|\d{2})"
    periods = set()
    for match in re.finditer(pattern, text, re.I):
        year = match[1] or match[4]
        quarter = match[2] or match[3]
        periods.add(f"FY{year[-2:]}" + (f"Q{quarter}" if quarter else ""))
    return periods


def contains_period(text, period):
    requested = extract_fiscal_periods(period)
    available = extract_fiscal_periods(text)
    if not requested:
        return False
    return all(any(p == a or (len(p) == 4 and a.startswith(p)) for a in available) for p in requested)
