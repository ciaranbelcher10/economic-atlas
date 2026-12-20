"""Fetch Bangladesh's economic series and write data-bd.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_bd.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current and correct.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- Trade: IMF ITG, exports FOB, imports CIF.
- Unemployment: World Bank ILO modelled estimate.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Bangladesh', iso3='BGD', iso2='BD', cur='BDT', cur_word='taka',
    out="data-bd.json", cpi='imf', policy=None, qnea=None,
    trade=('FOB', 'CIF'), trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor=None, level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
