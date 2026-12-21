"""Fetch Ghana's economic series and write data-gh.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_gh.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: IMF monthly.
- No policy rate: no international series is current and correct.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: World Bank ILO modelled estimate.
- Exchange rate from 2000 (and levels).
v2.0.31: CPI m/m from January 2013. Before that the IMF's month-on-month series jumps
5-9% every January (2009-2012), an annual splicing artefact; the y/y rates are unaffected.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Ghana', iso3='GHA', iso2='GH', cur='GHS', cur_word='cedis',
    out="data-gh.json", cpi='imf', policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor='2000', level_floor=None, cpi_mom_start='2013-01',
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
