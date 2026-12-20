"""Fetch Uzbekistan's economic series and write data-uz.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_uz.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current and correct.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO LUR.
- Exchange rate from 2018, levels from 1995.
- Annual GDP from the IMF WEO: the World Bank's series breaks in 2017 (+23.6% real growth that year).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Uzbekistan', iso3='UZB', iso2='UZ', cur='UZS', cur_word='som',
    out="data-uz.json", cpi='imf', policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='weo', gdp='weo', fx_floor='2018', level_floor='1995',
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
