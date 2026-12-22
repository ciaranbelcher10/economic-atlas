"""Fetch Armenia's economic series and write data-am.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_am.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- Policy rate: Central Bank of Armenia refinancing rate (IMF MFS_IR MFS166), from 2006-01,
  checked against the central bank's announcements.
- Real GDP: World Bank annual; the IMF's quarterly volume series for Armenia does not agree with
  its annual growth rates.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 1995 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Armenia', iso3='ARM', iso2='AM', cur='AMD', cur_word='drams',
    out="data-am.json", cpi='imf', policy=('mfs', '2006-01', 'Central Bank of Armenia refinancing rate', 25), qnea=None,
    trade=None, trade_start='2000-01', unemployment='weo', gdp='wb', fx_floor='1995', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
