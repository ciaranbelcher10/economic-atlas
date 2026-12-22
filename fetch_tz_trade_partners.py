"""Fetch Tanzania's goods trade by partner (IMF IMTS) and write
data-tz-trade-partners.json for the partner map on tanzania.html.
Shared logic, sources and the coverage guard: intl_partners.py (v2.0.29).

Run:  python3 fetch_tz_trade_partners.py
"""
import sys

import intl_partners

if __name__ == "__main__":
    sys.exit(intl_partners.run('TZA', 'Tanzania', "data-tz-trade-partners.json"))
