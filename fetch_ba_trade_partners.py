"""Fetch Bosnia and Herzegovina's goods trade by partner (IMF IMTS) and write
data-ba-trade-partners.json for the partner map on bosnia-and-herzegovina.html.
Shared logic, sources and the coverage guard: intl_partners.py (v2.0.29).

Run:  python3 fetch_ba_trade_partners.py
"""
import sys

import intl_partners

if __name__ == "__main__":
    sys.exit(intl_partners.run('BIH', 'Bosnia and Herzegovina', "data-ba-trade-partners.json"))
