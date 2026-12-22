"""Fetch Nepal's economic series and write data-np.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_np.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly, y/y from 2007-08 and m/m from 2006-09: earlier months repeat the following
  year's.
- No policy rate: MFS166 is the bank rate (5.75%); the policy rate was 4.25% in November 2026.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- Trade: IMF ITG, exports FOB, imports CIF, from 2016-03.
- Unemployment: World Bank ILO modelled estimate.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Nepal', iso3='NPL', iso2='NP', cur='NPR', cur_word='rupees',
    out="data-np.json", cpi='imf', policy=None, qnea=None,
    cpi_start='2007-08', cpi_mom_start='2006-09',
    trade=('FOB', 'CIF'), trade_start='2016-03', unemployment='wb', gdp='wb', fx_floor=None, level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
