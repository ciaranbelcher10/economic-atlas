"""Fetch Ukraine's economic series and write data-ua.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_ua.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current and correct.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO LUR.
- Exchange rate from 1996 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Ukraine', iso3='UKR', iso2='UA', cur='UAH', cur_word='hryvnias',
    out="data-ua.json", cpi='imf', policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='weo', gdp='wb', fx_floor='1996', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
