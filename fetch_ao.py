"""Fetch Angola's economic series and write data-ao.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_ao.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- Policy rate: Banco Nacional de Angola policy rate (BNA rate) (IMF MFS_IR MFS166), from 2011-11.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: World Bank ILO modelled estimate.
- Exchange rate from 2000 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Angola', iso3='AGO', iso2='AO', cur='AOA', cur_word='kwanzas',
    out="data-ao.json", cpi='imf', policy=('mfs', '2011-11', 'Banco Nacional de Angola policy rate (BNA rate)', 40), qnea=None,
    trade=None, trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor='2000', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
