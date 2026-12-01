"""v2.0.23: the description each Dataset in index.html's DataCatalog carries.

Google's Dataset rich results require a description of 50 to 5,000
characters; the 62 entries added in v2.0.15 had none, which Search Console
reported as invalid items. Used by tools/migrate_v223.py (existing entries)
and tools/add_country.py (new countries), so both write the same text.
"""
from __future__ import annotations

THE = {"United Kingdom", "United States", "Netherlands", "Philippines", "Eurozone", "Czech Republic", "United Arab Emirates"}
TOPICS = [
    ("growth", ("gdp_level", "gdp_real", "gdp_growth", "gdp_growth_yoy")),
    ("prices", ("cpi", "cpih", "hicp", "core_cpi", "ppi")),
    ("interest rates", ("policy_rate", "boe_rate", "fed_rate", "ecb_rate", "bond_yield_10y")),
    ("jobs", ("unemployment", "employment", "participation")),
    ("trade", ("exports", "imports", "trade_balance")),
    ("public finances", ("debt_gdp", "deficit", "net_debt")),
]


def dataset_description(name: str, series_keys) -> str:
    keys = set(series_keys)
    rates = any(k.endswith("_rate") and k not in ("employment_rate", "participation_rate") for k in keys)
    have = [t for t, ks in TOPICS if keys & set(ks) or (t == "interest rates" and rates)]
    place = ("the " if name in THE else "") + name
    if len(have) > 1:
        cover = ", ".join(have[:-1]) + " and " + have[-1]
    else:
        cover = have[0] if have else "the economy"
    return (f"Official economic statistics for {place}, covering {cover}. "
            "Each indicator has its full published history and names its source.")
