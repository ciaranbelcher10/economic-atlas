"""Fetch Bosnia and Herzegovina's economic series and write data-ba.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_ba.py   (no API key)
International sources only (IMF, BIS, World Bank, Eurostat), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: currency board.
- Real GDP: IMF QNEA, SA, from 2000-Q1.
- Trade: IMF ITG, exports FOB, imports CIF, from 2003-01.
- Unemployment: Eurostat une_rt_m, monthly, from 2021 (v2.1.3).
- Exchange rate from 1998 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Bosnia and Herzegovina', iso3='BIH', iso2='BA', cur='BAM', cur_word='convertible marks',
    out="data-ba.json", cpi='imf', policy=None, qnea=('SA', '2000-Q1'),
    trade=('FOB', 'CIF'), trade_start='2003-01', unemployment='une_rt_m', gdp='wb', fx_floor='1998', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
