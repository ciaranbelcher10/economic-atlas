"""Fetch Sri Lanka's economic series and write data-lk.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_lk.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current and correct.
- Real GDP: IMF QNEA, NSA, from 2015-Q1.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: IMF WEO LUR.
- QNEA from 2015-Q1: the IMF's series changes price base there (2014-Q4 to 2015-Q1 reads +23%).
v2.0.31: CPI from the IMF World Economic Outlook (annual, actual years). The IMF's monthly index for Sri Lanka
breaks in September 2024 (-6.5% in one month, y/y -10.4% in January 2025, reversing
exactly twelve months later), so it is not used; nor is the World Bank's annual
figure, which is derived from the same series. Official NCPI, January 2025: -4.0%.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Sri Lanka', iso3='LKA', iso2='LK', cur='LKR', cur_word='rupees',
    out="data-lk.json", cpi='weo',
    # v2.0.35: let the WEO series replace the World Bank one (it starts 1980, so the guard
    # would otherwise keep the old copy of the broken IMF index). Remove next release.
    allow_shrink={'cpi': 'v2.0.35 switch from World Bank to IMF WEO (Sri Lanka index break)'}, policy=None, qnea=('NSA', '2015-Q1'),
    trade=None, trade_start='2000-01', unemployment='weo', gdp='wb', fx_floor=None, level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
