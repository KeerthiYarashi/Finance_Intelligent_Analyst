"""Canonical fiscal periods shared by evidence validation and selection."""
import re


def extract_fiscal_periods(text):
    text = str(text or "")
    q_sep = r"(?:\s*(?:,|and|&|or|to|vs\.?|versus|-|/)\s*|\s+)"
    q_list = rf"Q[1-4](?:{q_sep}Q[1-4])*"
    periods = set()

    # Pattern 1: FY26 Q1, FY2026 Q1 and Q2, FY26, acme_fy28_q3_earnings
    for match in re.finditer(rf"(?<![A-Za-z0-9])FY[\s_-]*(\d{{4}}|\d{{2}})(?:[\s_-]*({q_list}))?(?![A-Za-z0-9])", text, re.I):
        year = match[1][-2:]
        quarters = re.findall(r"Q([1-4])", match[2] or "", re.I)
        if quarters:
            for q in quarters:
                periods.add(f"FY{year}Q{q}")
        else:
            periods.add(f"FY{year}")

    # Pattern 2: Q1 FY26, Q1 and Q2 FY2026, Q1 2026, Q1 and Q2 2026
    for match in re.finditer(rf"(?<![A-Za-z0-9])({q_list})[\s_-]+(?:FY[\s_-]*)?(20\d{{2}}|\d{{2}})(?![A-Za-z0-9])", text, re.I):
        year = match[2][-2:]
        for q in re.findall(r"Q([1-4])", match[1], re.I):
            periods.add(f"FY{year}Q{q}")

    # Pattern 3: 2026 Q1, 2026 Q1 and Q2, 25 Q4
    for match in re.finditer(rf"(?<![A-Za-z0-9])(20\d{{2}}|\d{{2}})[\s_-]+({q_list})(?![A-Za-z0-9])", text, re.I):
        year = match[1][-2:]
        for q in re.findall(r"Q([1-4])", match[2], re.I):
            periods.add(f"FY{year}Q{q}")

    return periods


def contains_period(text, period):
    requested = extract_fiscal_periods(period)
    available = extract_fiscal_periods(text)
    if not requested:
        return False
    return all(any(p == a or (len(p) == 4 and a.startswith(p)) for a in available) for p in requested)
