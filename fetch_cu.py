"""Fetch Cuba's economic series and write data-cu.json (v2.1.5, 28 Dec 2026). A partial page.

Run:  python3 fetch_cu.py   (no API key)
International sources only, through intl_fetch.py, which documents every series and guard.
Cuba is not a member of the IMF. Choices from the 28 Dec 2026 probe:
- CPI: the statistics office's index as UN ECLAC republishes it (CEPALSTAT indicator 365), rates
  worked out here. August 2026 gives 25.2% and November 38.1%, as the office announced. From 2016:
  the republished index has a break at January 2015 (up 3.1% in that month, so 2015 reads 5.7%
  against ECLAC's own published 2.4%; the other years from 2012 agree). ECLAC has no figure for April and May 2023.
- Nominal GDP from 2021 only: the unification of the two currencies on 1 January 2021 revalued it
  fivefold (107bn pesos in 2020, 545bn in 2021), so earlier years are not comparable.
- Trade: the WTO's annual totals in US$. The IMF's monthly figures come from partner countries and
  since 2022 hold about half of the WTO's exports, so neither they nor a partner map are used.
- No exchange rate: three official rates run at once (24, 120 and a floating rate above 500 pesos
  per US$), and the World Bank has published no US$ GDP since 2020. Nothing is converted.
- No debt, budget balance, current account or FDI: no source is current (ECLAC's budget balance
  ends in 2015 and its current account in 2018; the World Bank's FDI in 2020).
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Cuba', iso3='CUB', iso2='CU', cur='CUP', cur_word='pesos',
    out="data-cu.json", cpi='eclac', eclac_member=249, cpi_start='2016-01', policy=None, qnea=None,
    trade='wto', trade_start='1990-01', unemployment='wb', gdp='wb', level_floor='1990', nominal_floor='2021',
    fx=False, omit=('debt_gdp', 'deficit', 'current_account', 'fdi'),
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
