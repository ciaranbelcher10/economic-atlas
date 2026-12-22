"""Fetch Jamaica's economic series and write data-jm.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_jm.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current.
- Real GDP: World Bank annual; the IMF's quarterly series for Jamaica breaks in 2025.
- Trade: IMF ITG, exports FOB, imports CIF, from 2014-01.
- Unemployment: IMF WEO, national definition.
- Exchange rate from 1992 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Jamaica', iso3='JAM', iso2='JM', cur='JMD', cur_word='Jamaican dollars',
    out="data-jm.json", cpi='imf', policy=None, qnea=None,
    trade=('FOB', 'CIF'), trade_start='2014-01', unemployment='weo', gdp='wb', fx_floor='1992', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
