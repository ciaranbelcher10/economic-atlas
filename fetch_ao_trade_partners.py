"""Fetch Angola's goods trade by partner (IMF IMTS) and write
data-ao-trade-partners.json for the partner map on angola.html.
Shared logic, sources and the coverage guard: intl_partners.py (v2.0.29).

Run:  python3 fetch_ao_trade_partners.py
"""
import sys

import intl_partners

if __name__ == "__main__":
    sys.exit(intl_partners.run('AGO', 'Angola', "data-ao-trade-partners.json"))
