"""Fetch Uruguay's economic series and write data-uy.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_uy.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current.
- Real GDP: IMF QNEA, NSA, from 2016-Q1.
- Trade: IMF ITG, exports FOB, imports CIF, from 2006-01.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 1993 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Uruguay', iso3='URY', iso2='UY', cur='UYU', cur_word='pesos',
    out="data-uy.json", cpi='imf', policy=None, qnea=('NSA', '2016-Q1'),
    trade=('FOB', 'CIF'), trade_start='2006-01', unemployment='weo', gdp='wb', fx_floor='1993', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
