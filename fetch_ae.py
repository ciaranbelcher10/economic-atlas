"""Fetch United Arab Emirates's economic series and write data-ae.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_ae.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: World Bank annual; the IMF's monthly series is not current.
- No policy rate: no international series is current and correct.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: World Bank ILO modelled estimate.
v2.0.31: exchange rate and levels from 1973, the dirham, introduced in 1973; earlier World Bank years are
for the currency used before.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='United Arab Emirates', iso3='ARE', iso2='AE', cur='AED', cur_word='dirhams',
    out="data-ae.json", cpi='wb', policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor='1973', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
