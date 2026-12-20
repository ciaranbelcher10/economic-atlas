"""Fetch Sri Lanka's economic series and write data-lk.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_lk.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current and correct.
- Real GDP: IMF QNEA, NSA, from 2015-Q1.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO LUR.
- QNEA from 2015-Q1: the IMF's series changes price base there (2014-Q4 to 2015-Q1 reads +23%).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Sri Lanka', iso3='LKA', iso2='LK', cur='LKR', cur_word='rupees',
    out="data-lk.json", cpi='imf', policy=None, qnea=('NSA', '2015-Q1'),
    trade=None, trade_start='2000-01', unemployment='weo', gdp='wb', fx_floor=None, level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
