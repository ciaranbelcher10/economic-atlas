"""Fetch Bahrain's economic series and write data-bh.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_bh.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO, national definition (v2.1.3; the World Bank's ILO model read 1.1% where the WEO has 5.6%).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Bahrain', iso3='BHR', iso2='BH', cur='BHD', cur_word='dinars',
    out="data-bh.json", cpi='imf', policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='weo', gdp='wb', fx_floor=None, level_floor=None,
    allow_shrink={'unemployment': 'v2.1.3: World Bank ILO model -> IMF WEO national rate, a shorter series; remove after the first data run'},
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
