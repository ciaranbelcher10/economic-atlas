"""Fetch Honduras's economic series and write data-hn.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_hn.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current.
- Real GDP: IMF QNEA, SA, from 2000-Q1.
- Annual GDP and growth: IMF WEO; the World Bank's constant-price series for Honduras is not
  consistent through the 1990s.
- No monthly trade: ITG exports are about half of the WTO's.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 2000 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Honduras', iso3='HND', iso2='HN', cur='HNL', cur_word='lempiras',
    out="data-hn.json", cpi='imf', policy=None, qnea=('SA', '2000-Q1'),
    trade=None, trade_start='2000-01', unemployment='weo', gdp='weo', fx_floor='2000', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
