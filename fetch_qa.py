"""Fetch Qatar's economic series and write data-qa.json (v2.0.29, 20 Dec 2026).

Run:  python3 fetch_qa.py   (no API key)
International sources only (IMF, BIS, World Bank), through intl_fetch.py,
which documents every series and guard. Choices from the 20 Dec 2026 probe:
- CPI: World Bank annual; the IMF's monthly series is not current.
- No policy rate: no international series is current and correct.
- Real GDP: World Bank annual; the IMF's quarterly series is missing or not current.
- No monthly trade: the IMF's ITG series is missing or not current.
- Unemployment: World Bank ILO modelled estimate.
v2.0.31: exchange rate and levels from 1973, the Qatari riyal, introduced in 1973; earlier World Bank years are
for the currency used before.
"""
import sys

import intl_fetch

CFG = intl_fetch.Config(
    name='Qatar', iso3='QAT', iso2='QA', cur='QAR', cur_word='riyals',
    out="data-qa.json", cpi='weo',
    # v2.0.35: WEO has 2025; the World Bank series stops at 2024. Remove allow_shrink next release.
    allow_shrink={'cpi': 'v2.0.35 switch from World Bank to IMF WEO (World Bank a year behind)'}, policy=None, qnea=None,
    trade=None, trade_start='2000-01', unemployment='wb', gdp='wb', fx_floor='1973', level_floor=None,
)
SERIES = intl_fetch.series_for(CFG)


def main() -> int:
    return intl_fetch.run(CFG)


if __name__ == "__main__":
    sys.exit(main())
