"""Symbols the app knows about: indices, sector indices, global cues and a large-cap watchlist.

All symbols are Yahoo Finance tickers: NSE stocks end in `.NS`, BSE stocks in `.BO`,
indices start with `^`.
"""
from __future__ import annotations

INDICES = {
    "NIFTY 50": "^NSEI",
    "SENSEX": "^BSESN",
    "NIFTY BANK": "^NSEBANK",
    "INDIA VIX": "^INDIAVIX",
}

SECTOR_INDICES = {
    "IT": "^CNXIT",
    "Bank": "^NSEBANK",
    "PSU Bank": "^CNXPSUBANK",
    "Financial services": "NIFTY_FIN_SERVICE.NS",
    "Auto": "^CNXAUTO",
    "Pharma": "^CNXPHARMA",
    "FMCG": "^CNXFMCG",
    "Metal": "^CNXMETAL",
    "Energy": "^CNXENERGY",
    "Infrastructure": "^CNXINFRA",
    "Realty": "^CNXREALTY",
    "Midcap 50": "^NSEMDCP50",
}

GLOBAL_CUES = {
    "S&P 500 (US)": "^GSPC",
    "Nasdaq (US)": "^IXIC",
    "Nikkei 225 (Japan)": "^N225",
    "Hang Seng (HK)": "^HSI",
    "Brent crude ($)": "BZ=F",
    "Gold ($)": "GC=F",
    "USD/INR": "INR=X",
    "US 10Y yield (%)": "^TNX",
    "Dollar index": "DX-Y.NYB",
}

# Yahoo's sector name -> the NSE sector index that best represents it.
YAHOO_SECTOR_TO_INDEX = {
    "Technology": "^CNXIT",
    "Financial Services": "NIFTY_FIN_SERVICE.NS",
    "Healthcare": "^CNXPHARMA",
    "Consumer Defensive": "^CNXFMCG",
    "Consumer Cyclical": "^CNXAUTO",
    "Basic Materials": "^CNXMETAL",
    "Energy": "^CNXENERGY",
    "Utilities": "^CNXENERGY",
    "Real Estate": "^CNXREALTY",
    "Industrials": "^CNXINFRA",
    "Communication Services": "^CNXINFRA",
}

# (NSE symbol, company name, sector) - large, liquid NSE stocks. Not an official index list.
LARGE_CAPS = [
    ("RELIANCE", "Reliance Industries", "Energy"),
    ("HDFCBANK", "HDFC Bank", "Banks"),
    ("ICICIBANK", "ICICI Bank", "Banks"),
    ("BHARTIARTL", "Bharti Airtel", "Telecom"),
    ("TCS", "Tata Consultancy Services", "IT"),
    ("INFY", "Infosys", "IT"),
    ("SBIN", "State Bank of India", "Banks"),
    ("ITC", "ITC", "FMCG"),
    ("LT", "Larsen & Toubro", "Infrastructure"),
    ("HINDUNILVR", "Hindustan Unilever", "FMCG"),
    ("BAJFINANCE", "Bajaj Finance", "Financial services"),
    ("KOTAKBANK", "Kotak Mahindra Bank", "Banks"),
    ("AXISBANK", "Axis Bank", "Banks"),
    ("HCLTECH", "HCL Technologies", "IT"),
    ("M&M", "Mahindra & Mahindra", "Auto"),
    ("MARUTI", "Maruti Suzuki", "Auto"),
    ("SUNPHARMA", "Sun Pharmaceutical", "Pharma"),
    ("NTPC", "NTPC", "Power"),
    ("TITAN", "Titan Company", "Consumer"),
    ("ULTRACEMCO", "UltraTech Cement", "Cement"),
    ("ONGC", "ONGC", "Energy"),
    ("POWERGRID", "Power Grid Corporation", "Power"),
    ("ADANIPORTS", "Adani Ports & SEZ", "Infrastructure"),
    ("ADANIENT", "Adani Enterprises", "Diversified"),
    ("ASIANPAINT", "Asian Paints", "Consumer"),
    ("BAJAJFINSV", "Bajaj Finserv", "Financial services"),
    ("WIPRO", "Wipro", "IT"),
    ("TECHM", "Tech Mahindra", "IT"),
    ("NESTLEIND", "Nestle India", "FMCG"),
    ("JSWSTEEL", "JSW Steel", "Metals"),
    ("TATASTEEL", "Tata Steel", "Metals"),
    ("HINDALCO", "Hindalco Industries", "Metals"),
    ("COALINDIA", "Coal India", "Mining"),
    ("GRASIM", "Grasim Industries", "Cement"),
    ("CIPLA", "Cipla", "Pharma"),
    ("DRREDDY", "Dr. Reddy's Laboratories", "Pharma"),
    ("APOLLOHOSP", "Apollo Hospitals", "Healthcare"),
    ("MAXHEALTH", "Max Healthcare", "Healthcare"),
    ("BAJAJ-AUTO", "Bajaj Auto", "Auto"),
    ("EICHERMOT", "Eicher Motors", "Auto"),
    ("HEROMOTOCO", "Hero MotoCorp", "Auto"),
    ("TMPV", "Tata Motors Passenger Vehicles", "Auto"),
    ("BRITANNIA", "Britannia Industries", "FMCG"),
    ("TATACONSUM", "Tata Consumer Products", "FMCG"),
    ("SBILIFE", "SBI Life Insurance", "Insurance"),
    ("HDFCLIFE", "HDFC Life Insurance", "Insurance"),
    ("SHRIRAMFIN", "Shriram Finance", "Financial services"),
    ("JIOFIN", "Jio Financial Services", "Financial services"),
    ("TRENT", "Trent", "Retail"),
    ("BEL", "Bharat Electronics", "Defence"),
    ("HAL", "Hindustan Aeronautics", "Defence"),
    ("INDUSINDBK", "IndusInd Bank", "Banks"),
    ("ETERNAL", "Eternal (Zomato)", "Internet"),
    ("INDIGO", "InterGlobe Aviation (IndiGo)", "Aviation"),
]

COMPANY_NAMES = {sym: name for sym, name, _ in LARGE_CAPS}
COMPANY_SECTORS = {sym: sector for sym, _, sector in LARGE_CAPS}

# Words people type for indices -> Yahoo ticker.
_ALIASES = {
    "NIFTY": "^NSEI", "NIFTY50": "^NSEI", "NIFTY 50": "^NSEI",
    "BANKNIFTY": "^NSEBANK", "BANK NIFTY": "^NSEBANK", "NIFTY BANK": "^NSEBANK",
    "SENSEX": "^BSESN", "INDIAVIX": "^INDIAVIX", "INDIA VIX": "^INDIAVIX", "VIX": "^INDIAVIX",
    "FINNIFTY": "NIFTY_FIN_SERVICE.NS", "NIFTY IT": "^CNXIT",
}


def normalize_symbol(text: str, exchange: str = "NSE") -> str:
    """Turn what a user typed ("reliance", "NIFTY", "TCS.BO", "^NSEI") into a Yahoo ticker."""
    raw = (text or "").strip()
    if not raw:
        return ""
    # "Reliance Industries (RELIANCE)" -> "RELIANCE"
    if raw.endswith(")") and "(" in raw:
        raw = raw[raw.rfind("(") + 1:-1]
    upper = raw.upper()
    if upper in _ALIASES:
        return _ALIASES[upper]
    if upper.startswith("^") or "=" in upper or upper.endswith((".NS", ".BO")):
        return upper
    suffix = ".BO" if exchange.upper() == "BSE" else ".NS"
    return upper.replace(" ", "") + suffix


def is_index(symbol: str) -> bool:
    return symbol.startswith("^") or symbol in SECTOR_INDICES.values()


def base_symbol(symbol: str) -> str:
    """RELIANCE.NS -> RELIANCE; ^NSEI -> ^NSEI."""
    for suffix in (".NS", ".BO"):
        if symbol.endswith(suffix):
            return symbol[: -len(suffix)]
    return symbol


def display_name(symbol: str) -> str:
    for label, sym in {**INDICES, **SECTOR_INDICES}.items():
        if sym == symbol:
            return label
    return COMPANY_NAMES.get(base_symbol(symbol), base_symbol(symbol))


def picker_options() -> list[str]:
    """Options for the sidebar picker: indices first, then large caps."""
    options = [f"{label} ({sym})" for label, sym in INDICES.items() if sym != "^INDIAVIX"]
    options += [f"{name} ({sym})" for sym, name, _ in LARGE_CAPS]
    return options
