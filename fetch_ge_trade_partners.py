"""Fetch Georgia's goods trade by partner (IMF IMTS) and write
data-ge-trade-partners.json for the partner map on georgia.html.
Shared logic, sources and the coverage guard: intl_partners.py (v2.0.29).

Run:  python3 fetch_ge_trade_partners.py
"""
import sys

import intl_partners

if __name__ == "__main__":
    sys.exit(intl_partners.run('GEO', 'Georgia', "data-ge-trade-partners.json"))
