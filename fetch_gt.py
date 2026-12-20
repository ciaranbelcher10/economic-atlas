"""Fetch Guatemala's economic series and write data-gt.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_gt.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- Policy rate: Bank of Guatemala monetary policy rate (IMF MFS_IR MFS166), from 2005-01.
- Real GDP: IMF QNEA, NSA, from 2013-Q1.
- Trade: IMF ITG, exports FOB, imports CIF.
- Unemployment: World Bank ILO modelled estimate.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Guatemala', iso3='GTM', iso2='GT', cur='GTQ', cur_word='quetzales',
    out="data-gt.json", cpi='imf', policy=('mfs', '2005-01', 'Bank of Guatemala monetary policy rate', 20), qnea=('NSA', '2013-Q1'),
    trade=('FOB', 'CIF'), trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor=None, level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
