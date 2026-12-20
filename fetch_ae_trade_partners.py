"""Fetch United Arab Emirates's goods trade by partner (IMF IMTS) and write
data-ae-trade-partners.json for the partner map on uae.html.
Shared logic, sources and the coverage guard: intl_partners.py (v2.0.29).

Run:  python3 fetch_ae_trade_partners.py
"""
import sys

import intl_partners

if __name__ == "__main__":
    sys.exit(intl_partners.run('ARE', 'United Arab Emirates', "data-ae-trade-partners.json"))
