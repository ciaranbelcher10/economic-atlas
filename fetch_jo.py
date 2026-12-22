"""Fetch Jordan's economic series and write data-jo.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_jo.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: MFS166 read 5.50% in July 2026, when the Central Bank of Jordan kept its main
  rate at 5.75%.
- Real GDP: World Bank annual; the IMF's current quarterly series for Jordan starts only in
  2023.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO, national definition.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Jordan', iso3='JOR', iso2='JO', cur='JOD', cur_word='dinars',
    out="data-jo.json", cpi='imf', policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='weo', gdp='wb', fx_floor=None, level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
