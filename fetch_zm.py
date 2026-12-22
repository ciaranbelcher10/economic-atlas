"""Fetch Zambia's economic series and write data-zm.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_zm.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: World Bank ILO modelled estimate.
- Exchange rate from 1995 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Zambia', iso3='ZMB', iso2='ZM', cur='ZMW', cur_word='kwacha',
    out="data-zm.json", cpi='imf', policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor='1995', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
