"""Fetch Paraguay's economic series and write data-py.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_py.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current.
- Real GDP: IMF QNEA, NSA, from 2000-Q1.
- Trade: IMF ITG, exports FOB, imports CIF, from 2006-01.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 1990 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Paraguay', iso3='PRY', iso2='PY', cur='PYG', cur_word='guaraníes',
    out="data-py.json", cpi='imf', policy=None, qnea=('NSA', '2000-Q1'),
    trade=('FOB', 'CIF'), trade_start='2006-01', unemployment='weo', gdp='wb', fx_floor='1990', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
