"""Fetch Kuwait's economic series and write data-kw.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_kw.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: World Bank annual; the IMF's monthly series is not current.
- Policy rate: Central Bank of Kuwait discount rate (BIS), from 2002-06.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: World Bank ILO modelled estimate.
- Exchange rate from 1992 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Kuwait', iso3='KWT', iso2='KW', cur='KWD', cur_word='dinars',
    out="data-kw.json", cpi='wb', policy=('bis', '2002-06', 'Central Bank of Kuwait discount rate', 15), qnea=None,
    trade=None, trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor='1992', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
