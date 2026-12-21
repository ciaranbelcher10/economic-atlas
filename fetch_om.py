"""Fetch Oman's economic series and write data-om.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_om.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current and correct.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- Trade: IMF ITG, exports FOB, imports CIF.
- Unemployment: World Bank ILO modelled estimate.
v2.0.31: exchange rate and levels from 1970, the rial, introduced in 1970; earlier World Bank years are
for the currency used before.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Oman', iso3='OMN', iso2='OM', cur='OMR', cur_word='rials',
    out="data-om.json", cpi='imf', policy=None, qnea=None,
    trade=('FOB', 'CIF'), trade_start='2016-03', unemployment='wb', gdp='wb', fx_floor='1970', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
