"""Fetch North Macedonia's economic series and write data-mk.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_mk.py   (no API key)
International sources only (IMF, BIS, World Bank, Eurostat), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- Policy rate: National Bank of North Macedonia central bank bills rate (BIS), from 2000-01,
  checked against the central bank's announcements.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current, and Eurostat's
  quarterly levels have a break at 2018-Q1. Quarterly growth: Eurostat's published rate (v2.1.3).
- Trade: IMF ITG, exports FOB, imports CIF, from 2006-01.
- Unemployment: Eurostat une_rt_m, monthly, from 2006 (v2.1.3).
- Exchange rate from 1994 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='North Macedonia', iso3='MKD', iso2='MK', cur='MKD', cur_word='denars',
    out="data-mk.json", cpi='imf', policy=('bis', '2000-01', 'National Bank of North Macedonia central bank bills rate', 25), qnea=None, gdp_yoy='eurostat',
    trade=('FOB', 'CIF'), trade_start='2006-01', unemployment='une_rt_m', gdp='wb', fx_floor='1994', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
