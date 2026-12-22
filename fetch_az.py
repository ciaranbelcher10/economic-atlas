"""Fetch Azerbaijan's economic series and write data-az.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_az.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- Policy rate: Central Bank of Azerbaijan refinancing rate (IMF MFS_IR MFS166), from 2005-01,
  checked against the central bank's announcements.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- Trade: IMF ITG, exports FOB, imports CIF, from 2016-01.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 1996 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Azerbaijan', iso3='AZE', iso2='AZ', cur='AZN', cur_word='manats',
    out="data-az.json", cpi='imf', policy=('mfs', '2005-01', 'Central Bank of Azerbaijan refinancing rate', 25), qnea=None,
    trade=('FOB', 'CIF'), trade_start='2016-01', unemployment='weo', gdp='wb', fx_floor='1996', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
