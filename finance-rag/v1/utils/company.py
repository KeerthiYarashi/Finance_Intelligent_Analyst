"""
Company and Workspace Normalization Utility.
Resolves ticker symbols (e.g. 'msft', 'MSFT') to canonical company identifiers
(e.g. 'microsoft') stored in the database, avoiding false zero-chunk abstentions.
"""

from typing import Optional

TICKER_TO_COMPANY_MAP = {
    "msft": "microsoft",
    "microsoft": "microsoft",
    "aapl": "apple",
    "apple": "apple",
    "goog": "google",
    "googl": "google",
    "google": "google",
    "amzn": "amazon",
    "amazon": "amazon",
    "meta": "meta",
    "tsla": "tesla",
    "tesla": "tesla",
    "nvda": "nvidia",
    "nvidia": "nvidia",
}

COMPANY_TO_DISPLAY_TICKER = {
    "microsoft": "MSFT",
    "apple": "AAPL",
    "google": "GOOGL",
    "amazon": "AMZN",
    "meta": "META",
    "tesla": "TSLA",
    "nvidia": "NVDA",
}

def resolve_company_id(company_id: Optional[str]) -> str:
    """
    Normalizes company identifier to canonical DB partition key.
    Defaults to 'microsoft' if empty.
    """
    if not company_id:
        return "microsoft"
    cleaned = company_id.strip().lower()
    return TICKER_TO_COMPANY_MAP.get(cleaned, cleaned)

def resolve_workspace_id(workspace_id: Optional[str]) -> str:
    """
    Normalizes workspace identifier.
    Defaults to 'workspace_default' if empty.
    """
    if not workspace_id or not workspace_id.strip():
        return "workspace_default"
    return workspace_id.strip()
