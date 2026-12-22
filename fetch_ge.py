"""Fetch Georgia's economic series and write data-ge.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_ge.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- Policy rate: National Bank of Georgia refinancing rate (IMF MFS_IR MFS166), from 2008-01,
  checked against the central bank's announcements.
- Real GDP: World Bank annual; the IMF's quarterly series for Georgia starts only in 2020.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 1996 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Georgia', iso3='GEO', iso2='GE', cur='GEL', cur_word='lari',
    out="data-ge.json", cpi='imf', policy=('mfs', '2008-01', 'National Bank of Georgia refinancing rate', 25), qnea=None,
    trade=None, trade_start='2000-01', unemployment='weo', gdp='wb', fx_floor='1996', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
