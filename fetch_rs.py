"""Fetch Serbia's economic series and write data-rs.json (v2.0.36, 22 Dec 2026).

Run:  python3 fetch_rs.py   (no API key)
International sources only (IMF, BIS, World Bank, Eurostat), through intl_fetch.py,
which documents every series and guard. Choices from the 22 Dec 2026 probe:
- CPI: Eurostat HICP, monthly, from 2006-12 (v2.1.3); the IMF's monthly series is not current.
- Policy rate: National Bank of Serbia key policy rate (BIS), from 2007-01, checked against the
  central bank's announcements.
- Real GDP: IMF QNEA, SA, from 2002-Q1.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: Eurostat une_rt_q, quarterly, from 2010 (v2.1.3); there is no monthly series.
- Exchange rate from 2001 (and levels).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Serbia', iso3='SRB', iso2='RS', cur='RSD', cur_word='dinars',
    out="data-rs.json", cpi='hicp', policy=('bis', '2007-01', 'National Bank of Serbia key policy rate', 20), qnea=('SA', '2002-Q1'),
    trade=None, trade_start='2000-01', unemployment='une_rt_q', gdp='wb', fx_floor='2001', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
