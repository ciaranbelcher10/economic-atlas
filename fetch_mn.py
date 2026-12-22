"""Fetch Mongolia's economic series and write data-mn.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_mn.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: MFS166 is an average that drifts from the announced rate (7.64% in November
  2020, when the policy rate was 6%).
- Real GDP: IMF QNEA, NSA, from 2015-Q1.
- Trade: IMF ITG, exports FOB, imports CIF, from 2013-01.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 1994 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Mongolia', iso3='MNG', iso2='MN', cur='MNT', cur_word='tugriks',
    out="data-mn.json", cpi='imf', policy=None, qnea=('NSA', '2015-Q1'),
    trade=('FOB', 'CIF'), trade_start='2013-01', unemployment='weo', gdp='wb', fx_floor='1994', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
