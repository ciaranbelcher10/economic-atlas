"""Fetch Tunisia's economic series and write data-tn.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_tn.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- Trade: IMF ITG, exports FOB, imports CIF, from 2006-01.
- Unemployment: IMF WEO, national definition.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Tunisia', iso3='TUN', iso2='TN', cur='TND', cur_word='dinars',
    out="data-tn.json", cpi='imf', policy=None, qnea=None,
    trade=('FOB', 'CIF'), trade_start='2006-01', unemployment='weo', gdp='wb', fx_floor=None, level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
