#!/usr/bin/env python3
"""
generate_indicator_pages.py

Generates, from the live data-*.json files:
    /indicators/{country}-{metric}.html   one landing page per country x metric
                                          (every metric the site serves that has
                                          a source citation on file)
    /embed/{country}-{metric}.html        matching embeddable widget
    /rankings/{metric}-by-country.html    one cross-country ranking per
                                          comparable metric
    sitemap.xml                           the /indicators/ and /rankings/ entries
                                          are rewritten in place; every other
                                          entry is left exactly as it was

Runs hourly in update-data.yml after the fetch step, so baked figures never
drift far from the data; the indicator pages also refresh themselves from the
data file in the browser.

Every number these pages print goes through ONE formatter: fmt_num() here
(for baked HTML) and fmtNum() in /indicator-kit.js (in the browser). They are
line-for-line ports of each other; tools/test_indicator_fmt.js checks that
they agree for every country x metric pair. Rules match the country pages'
curFmt(): % at 1dp (policy rates and bond yields 2dp), index at 1dp, currency
folded to tn/bn/m with its real symbol (ISO code where the unit has no glyph,
A$/R$/C$/MX$/R on GDP and trade for the five non-US dollar-glyph currencies).

A country/metric pair is skipped, never padded, when the series is missing,
has fewer than two readings, or has no source citation in
data-metric-sources.json.
"""
from html import unescape
import json, os, re, html as htmllib
from decimal import Decimal, ROUND_HALF_UP
from datetime import date, datetime, timedelta, timezone

import methodology_by_economy as mbe

ROOT = os.path.dirname(os.path.abspath(__file__))
SITE_URL = "https://theeconomicatlas.com"
# Every Dataset block carries these. Google's Dataset validator treats a
# missing description as a critical error and flags creator and licence as
# recommended; the licence covers our compilation and presentation, not the
# underlying official statistics, which stay with their publishers.
CREATOR = {"@type": "Organization", "name": "The Economic Atlas", "url": SITE_URL}
LICENSE = f"{SITE_URL}/terms"
# v2.0.15: Dataset structured data names the original publisher as creator (these are not our numbers)
# and The Economic Atlas as publisher; places carry their full names.
PLACE_NAME = {"UK": "United Kingdom", "US": "United States"}
def place(country):
    return {"@type": "Place", "name": PLACE_NAME.get(country, country)}
AGENCIES = [   # most specific first: a national office beats the intermediary that carries its series
    ("Bank of England", "Bank of England"), ("Central Bank of the Republic of China (Taiwan)", "Central Bank of the Republic of China (Taiwan)"), ("ONS", "Office for National Statistics"),
    ("Statistics Bureau of Japan", "Statistics Bureau of Japan"), ("e-Stat", "Statistics Bureau of Japan"),
    ("Cabinet Office", "Cabinet Office, Government of Japan"), ("INDEC", "INDEC (Argentina)"),
    ("Census and Statistics Department", "Census and Statistics Department, Hong Kong"),
    ("DOSM", "Department of Statistics Malaysia"), ("PSA", "Philippine Statistics Authority"),
    ("Statistics Iceland", "Statistics Iceland"), ("Central Reserve Bank of Peru", "Central Reserve Bank of Peru"),
    ("GASTAT", "General Authority for Statistics, Saudi Arabia"), ("MoSPI", "Ministry of Statistics and Programme Implementation, India"),
    ("BLS", "U.S. Bureau of Labor Statistics"), ("BEA", "U.S. Bureau of Economic Analysis"),
    ("Federal Reserve", "Board of Governors of the Federal Reserve System"),
    ("ECB", "European Central Bank"), ("BIS", "Bank for International Settlements"),
    ("Eurostat", "Eurostat"), ("IMF", "International Monetary Fund"), ("OECD", "OECD"), ("World Bank", "World Bank"),
    ("FRED", "Federal Reserve Bank of St. Louis (FRED)"),
]
def creator_for(source_text):
    s = source_text or ""
    for key, name in AGENCIES:
        if re.search(r"(?<![A-Za-z])" + re.escape(key) + r"(?![A-Za-z])", s):
            return {"@type": "Organization", "name": name}
    return CREATOR
KIT_VERSION = "19"
PERCAPITA_VERSION = "6"
PPP_VERSION = "1"   # v2.0.19: ppp.js on GDP-family indicator pages
PPP_ELIGIBLE = {"gdp_level", "gdp_real", "gdp_per_capita"}   # must match ppp.js ELIGIBLE
# v1.9.123: must match percapita.js ELIGIBLE
PC_ELIGIBLE = {"gdp_level", "gdp_real", "exports", "imports", "trade_balance", "net_debt", "debt_interest", "deficit"}

# country display name -> (data-file code, page slug, alpha-2, region)
import preview as _preview   # v2.0.27 preview mode
from fx_recent import annual_history   # v2.0.38
PREVIEW = _preview.PREVIEW

COUNTRIES = {
    "Cuba":          ("cu", "cuba", "CU", "North America"),
    "North Macedonia": ("mk", "north-macedonia", "MK", "Europe"),
    "Jamaica":       ("jm", "jamaica", "JM", "North America"),
    "Mongolia":      ("mn", "mongolia", "MN", "Asia"),
    "Armenia":       ("am", "armenia", "AM", "Asia"),
    "Albania":       ("al", "albania", "AL", "Europe"),
    "Zambia":        ("zm", "zambia", "ZM", "Africa"),
    "Bosnia and Herzegovina": ("ba", "bosnia-and-herzegovina", "BA", "Europe"),
    "Georgia":       ("ge", "georgia", "GE", "Asia"),
    "Honduras":      ("hn", "honduras", "HN", "North America"),
    "Nepal":         ("np", "nepal", "NP", "Asia"),
    "Bahrain":       ("bh", "bahrain", "BH", "Middle East"),
    "Paraguay":      ("py", "paraguay", "PY", "South America"),
    "Tunisia":       ("tn", "tunisia", "TN", "Africa"),
    "Jordan":        ("jo", "jordan", "JO", "Middle East"),
    "Uganda":        ("ug", "uganda", "UG", "Africa"),
    "Azerbaijan":    ("az", "azerbaijan", "AZ", "Asia"),
    "Uruguay":       ("uy", "uruguay", "UY", "South America"),
    "Tanzania":      ("tz", "tanzania", "TZ", "Africa"),
    "Côte d'Ivoire": ("ci", "cote-divoire", "CI", "Africa"),
    "Serbia":        ("rs", "serbia", "RS", "Europe"),
    "Sri Lanka":     ("lk", "sri-lanka", "LK", "Asia"),
    "Angola":        ("ao", "angola", "AO", "Africa"),
    "Oman":          ("om", "oman", "OM", "Middle East"),
    "Uzbekistan":    ("uz", "uzbekistan", "UZ", "Asia"),
    "Guatemala":     ("gt", "guatemala", "GT", "North America"),
    "Ghana":         ("gh", "ghana", "GH", "Africa"),
    "Dominican Republic": ("do", "dominican-republic", "DO", "North America"),
    "Ethiopia":      ("et", "ethiopia", "ET", "Africa"),
    "Kuwait":        ("kw", "kuwait", "KW", "Middle East"),
    "Qatar":         ("qa", "qatar", "QA", "Middle East"),
    "Algeria":       ("dz", "algeria", "DZ", "Africa"),
    "Kazakhstan":    ("kz", "kazakhstan", "KZ", "Asia"),
    "United Arab Emirates": ("ae", "uae", "AE", "Middle East"),
    "Kenya":         ("ke", "kenya", "KE", "Africa"),
    "Bangladesh":    ("bd", "bangladesh", "BD", "Asia"),
    "Ukraine":       ("ua", "ukraine", "UA", "Europe"),
    "Costa Rica":    ("cr", "costa-rica", "CR", "North America"),
    "Russia":        ("ru", "russia", "RU", "Europe"),
    "Pakistan":      ("pk", "pakistan", "PK", "Asia"),
    "Iceland":       ("is", "iceland", "IS", "Europe"),
    "Hong Kong":     ("hk", "hong-kong", "HK", "Asia"),
    "Peru":          ("pe", "peru", "PE", "South America"),
    "Egypt":         ("eg", "egypt", "EG", "Africa"),
    "Nigeria":       ("ng", "nigeria", "NG", "Africa"),
    "Vietnam":       ("vn", "vietnam", "VN", "Asia"),
    "Taiwan":        ("tw", "taiwan", "TW", "Asia"),
    "Philippines":   ("ph", "philippines", "PH", "Asia"),
    "Malta":         ("mt", "malta", "MT", "Europe"),
    "Cyprus":        ("cy", "cyprus", "CY", "Europe"),
    "Luxembourg":    ("lu", "luxembourg", "LU", "Europe"),
    "Slovenia":      ("si", "slovenia", "SI", "Europe"),
    "Latvia":        ("lv", "latvia", "LV", "Europe"),
    "Estonia":       ("ee", "estonia", "EE", "Europe"),
    "Lithuania":     ("lt", "lithuania", "LT", "Europe"),
    "Bulgaria":      ("bg", "bulgaria", "BG", "Europe"),
    "Croatia":       ("hr", "croatia", "HR", "Europe"),
    "Slovakia":      ("sk", "slovakia", "SK", "Europe"),
    "Saudi Arabia":  ("sa", "saudiarabia", "SA", "Middle East"),
    "Romania":       ("ro", "romania", "RO", "Europe"),
    "Hungary":       ("hu", "hungary", "HU", "Europe"),
    "Czechia":       ("cz", "czechia", "CZ", "Europe"),
    "Greece":        ("gr", "greece", "GR", "Europe"),
    "Finland":       ("fi", "finland", "FI", "Europe"),
    "Portugal":      ("pt", "portugal", "PT", "Europe"),
    "Belgium":       ("be", "belgium", "BE", "Europe"),
    "New Zealand":   ("nz", "newzealand", "NZ", "Oceania"),
    "Malaysia":      ("my", "malaysia", "MY", "Asia"),
    "UK":            ("uk", "uk", "GB", "Europe"),
    "US":            ("us", "us", "US", "North America"),
    "Argentina":     ("ar", "argentina", "AR", "South America"),
    "Australia":     ("au", "australia", "AU", "Oceania"),
    "Austria":       ("at", "austria", "AT", "Europe"),
    "Brazil":        ("br", "brazil", "BR", "South America"),
    "Canada":        ("ca", "canada", "CA", "North America"),
    "Chile":         ("cl", "chile", "CL", "South America"),
    "China":         ("cn", "china", "CN", "Asia"),
    "Colombia":      ("co", "colombia", "CO", "South America"),
    "Denmark":       ("dk", "denmark", "DK", "Scandinavia"),
    "Eurozone":      ("ez", "eurozone", "EU", "Europe"),
    "France":        ("fr", "france", "FR", "Europe"),
    "Germany":       ("de", "germany", "DE", "Europe"),
    "India":         ("in", "india", "IN", "Asia"),
    "Indonesia":     ("id", "indonesia", "ID", "Asia"),
    "Ireland":       ("ie", "ireland", "IE", "Europe"),
    "Israel":        ("il", "israel", "IL", "Middle East"),
    "Italy":         ("it", "italy", "IT", "Europe"),
    "Japan":         ("jp", "japan", "JP", "Asia"),
    "Mexico":        ("mx", "mexico", "MX", "North America"),
    "Morocco":       ("ma", "morocco", "MA", "Africa"),
    "Netherlands":   ("nl", "netherlands", "NL", "Europe"),
    "Norway":        ("no", "norway", "NO", "Scandinavia"),
    "Poland":        ("pl", "poland", "PL", "Europe"),
    "Singapore":     ("sg", "singapore", "SG", "Asia"),
    "South Africa":  ("za", "southafrica", "ZA", "Africa"),
    "South Korea":   ("kr", "southkorea", "KR", "Asia"),
    "Spain":         ("es", "spain", "ES", "Europe"),
    "Sweden":        ("se", "sweden", "SE", "Scandinavia"),
    "Switzerland":   ("ch", "switzerland", "CH", "Europe"),
    "Thailand":      ("th", "thailand", "TH", "Asia"),
    "Turkey":        ("tr", "turkey", "TR", "Europe"),
}

CATEGORIES = ["GDP & growth", "Prices", "Labour market", "Interest rates", "Trade", "Public finances", "Business", "Population"]

# One entry per indicator PAGE. "keys" lists the data keys that can feed it, in
# priority order (e.g. five differently-named central bank rates all feed
# "interest-rate"); the first key a country serves wins.
#   up:    True when a rise is favourable (colours the delta, as statTile does)
#   chart: "line" or "bar" (bar for changes and flows that swing through zero)
#   ann:   trailing four-quarter sum, as the country pages' annualGDP()
METRICS = [
    dict(slug="gdp", keys=["gdp_level"], title="GDP", cat="GDP & growth", up=True, chart="line", ann=True),
    dict(slug="real-gdp", keys=["gdp_real"], title="Real GDP", cat="GDP & growth", up=True, chart="line", ann=True),
    # v1.9.116: complete calendar years of GDP divided by that year's World Bank population (merge_population.py).
    dict(slug="gdp-per-capita", keys=["gdp_per_capita"], title="GDP per Capita", cat="GDP & growth", up=True, chart="line"),
    dict(slug="gdp-growth-rate", keys=["gdp_growth"], title="GDP Growth Rate", cat="GDP & growth", up=True, chart="bar"),
    dict(slug="gdp-annual-growth-rate", keys=["gdp_growth_yoy"], title="GDP Annual Growth Rate", cat="GDP & growth", up=True, chart="bar"),
    dict(slug="productivity", keys=["productivity"], title="Productivity", cat="GDP & growth", up=True, chart="line"),
    dict(slug="inflation-rate", keys=["cpi"], title="Inflation Rate", cat="Prices", up=False, chart="line"),
    dict(slug="inflation-rate-mom", keys=["cpi_mom"], title="Inflation Rate, Month on Month", cat="Prices", up=False, chart="bar"),
    dict(slug="inflation-rate-mom-seasonally-adjusted", keys=["cpi_mom_sa"], title="Inflation Rate, Month on Month (Seasonally Adjusted)", cat="Prices", up=False, chart="bar"),
    dict(slug="inflation-rate-qoq", keys=["cpi_qoq"], title="Inflation Rate, Quarter on Quarter", cat="Prices", up=False, chart="bar"),
    dict(slug="inflation-rate-national-definition", keys=["cpi_national"], title="Inflation Rate (National Definition)", cat="Prices", up=False, chart="line"),
    dict(slug="core-inflation-rate", keys=["core_cpi"], title="Core Inflation Rate", cat="Prices", up=False, chart="line"),
    dict(slug="cpih-inflation-rate", keys=["cpih"], title="CPIH Inflation Rate", cat="Prices", up=False, chart="line"),
    dict(slug="cpih-inflation-rate-mom", keys=["cpih_mom"], title="CPIH Inflation Rate, Month on Month", cat="Prices", up=False, chart="bar"),
    dict(slug="pce-inflation-rate", keys=["pce"], title="PCE Inflation Rate", cat="Prices", up=False, chart="line"),
    dict(slug="producer-price-inflation", keys=["ppi"], title="Producer Price Inflation", cat="Prices", up=False, chart="line"),
    dict(slug="unemployment-rate", keys=["unemployment"], title="Unemployment Rate", cat="Labour market", up=False, chart="line"),
    dict(slug="youth-unemployment-rate", keys=["unemployment_1624"], title="Youth Unemployment Rate", cat="Labour market", up=False, chart="line"),
    dict(slug="employment-rate", keys=["employment_rate", "employment"], title="Employment Rate", cat="Labour market", up=True, chart="line"),
    dict(slug="labour-force-participation-rate", keys=["participation_rate", "participation"], title="Labour Force Participation Rate", cat="Labour market", up=True, chart="line"),
    dict(slug="economic-inactivity-rate", keys=["inactivity"], title="Economic Inactivity Rate", cat="Labour market", up=False, chart="line"),
    dict(slug="interest-rate", keys=["boe_rate", "fed_funds", "ecb_rate", "boj_rate", "overnight_rate", "policy_rate"], title="Interest Rate", cat="Interest rates", up=False, chart="line"),
    dict(slug="10-year-government-bond-yield", keys=["bond_yield_10y"], title="10-Year Government Bond Yield", cat="Interest rates", up=False, chart="line"),
    # Exchange rate against the US dollar, as each source publishes it (no
    # inversion). up is decided per country in metric_up(): see FX_* below.
    dict(slug="exchange-rate", keys=["fx_usd"], title="Exchange Rate Against the US Dollar", cat="Markets", up=True, chart="line"),
    dict(slug="balance-of-trade", keys=["trade_balance"], title="Balance of Trade", cat="Trade", up=True, chart="bar"),
    dict(slug="exports", keys=["exports"], title="Exports", cat="Trade", up=True, chart="line"),
    dict(slug="trade-intensity", keys=["trade_intensity"], title="Trade Intensity", cat="Trade", up=True, chart="line"),
    dict(slug="imports", keys=["imports"], title="Imports", cat="Trade", up=False, chart="line"),
    dict(slug="current-account-to-gdp", keys=["current_account"], title="Current Account (% of GDP)", cat="Trade", up=True, chart="bar"),
    # v2.0.1: the UK's quarterly current account had a chart but no tile or page.
    dict(slug="current-account-quarterly", keys=["current_account_q"], title="Current Account, Quarterly (% of GDP)", cat="Trade", up=True, chart="bar"),
    dict(slug="foreign-direct-investment", keys=["fdi"], title="Foreign Direct Investment (% of GDP)", cat="Trade", up=True, chart="line"),
    dict(slug="government-debt", keys=["debt_gdp"], title="Government Debt (% of GDP)", cat="Public finances", up=False, chart="line"),
    dict(slug="government-net-debt", keys=["net_debt"], title="Government Net Debt", cat="Public finances", up=False, chart="line"),
    dict(slug="government-budget", keys=["deficit"], title="Government Budget Balance", cat="Public finances", up=True, chart="bar"),
    dict(slug="government-debt-interest", keys=["debt_interest"], title="Government Debt Interest", cat="Public finances", up=False, chart="bar"),
    dict(slug="business-confidence", keys=["business_confidence"], title="Business Confidence", cat="Business", up=True, chart="line"),
    # v1.9.115: World Bank total population (merged into each data file by merge_population.py).
    dict(slug="population", keys=["population"], title="Population", cat="Population", up=True, chart="line"),
]
METRIC_BY_SLUG = {m["slug"]: m for m in METRICS}

# The site's budget series come on two sign conventions: a balance (% of GDP,
# negative = deficit, and the US federal series) and the UK's net borrowing
# (positive = borrowing). The title and the favourable direction follow the
# series actually served, never one assumed for all.
def metric_title(m, country, key, unit):
    if m["slug"] == "government-budget":
        if "%" in unit:
            return "Government Budget Balance (% of GDP)"
        if country == "UK":
            return "Government Borrowing"
        return "Federal Budget Balance" if country == "US" else "Government Budget Balance"
    # v1.9.131: say which growth rate this is, so "GDP Growth Rate" never means two things
    if m["slug"] == "gdp-growth-rate":
        lab = str(((CURRENT_SERIES_LABELS.get(country) or {}).get(key)) or "")
        if re.search(r"annuali[sz]ed", lab, re.I):
            return "GDP Growth Rate (quarter on quarter, annualised)"
        if re.search(r"\bYoY\b|year on year|previous year", lab, re.I):
            return "GDP Growth Rate (year on year)"
        return "GDP Growth Rate (quarter on quarter)"
    return m["title"]

CURRENT_SERIES_LABELS = {}   # filled in build_all: country -> {key: label}

def metric_up(m, country, unit):
    if m["slug"] == "exchange-rate":
        # Always US$ per unit of home currency since v1.6.16: a rise is a
        # stronger home currency.
        return True
    if m["slug"] == "government-budget" and country == "UK" and "%" not in unit:
        return False
    return m["up"]

# Kept for generate_og_images.py and anything else importing the old name.
CORE_METRICS = {m["keys"][0]: (m["slug"], m["title"]) for m in METRICS}

# Cross-country rankings. Only metrics measured the same way everywhere they
# appear: shares of GDP, rates, the OECD confidence index, and GDP itself once
# converted to US dollars. "freqs" restricts the ranking to one basis where
# countries publish on different ones (a quarter-on-quarter growth rate is
# not comparable with an annual one); rows on another basis are listed below
# the table as not ranked, with the reason, rather than silently dropped.
RANKINGS = [
    dict(slug="gdp-by-country", metric="gdp", title="GDP by Country", col="GDP (US$)", usd=True, flow=True,
         lede="The size of every economy we track over the last completed year, converted to US dollars at that year's average exchange rate. Those are market exchange rates, not purchasing power parity (PPP), so this ranks what each economy is worth in dollars rather than what its output buys at home."),
    dict(slug="gdp-growth-rate-by-country", metric="gdp-growth-rate", title="GDP Growth Rate by Country", col="Growth, quarter on quarter", flow=True, from_real=True, common_quarter=True,
         lede="How fast each economy grew or shrank in the latest quarter that most countries have published, compared with the quarter before. Every row is computed the same way, from the country's seasonally adjusted real GDP, so the figures can be compared directly even where a country's own headline uses a different measure."),
    dict(slug="inflation-rate-by-country", metric="inflation-rate", title="Inflation Rate by Country", col="Inflation, year on year",
         lede="How fast consumer prices are rising in each economy, compared with a year earlier, on each country's headline measure."),
    dict(slug="unemployment-rate-by-country", metric="unemployment-rate", title="Unemployment Rate by Country", col="Unemployment rate",
         lede="The share of people who want a job but can't find one, in each economy's latest release."),
    dict(slug="interest-rate-by-country", metric="interest-rate", title="Interest Rate by Country", col="Policy rate",
         lede="Central bank policy rates, the anchor for borrowing costs, for every economy where we carry the series. Euro area members share the ECB's rate."),
    dict(slug="10-year-government-bond-yield-by-country", metric="10-year-government-bond-yield", title="10-Year Government Bond Yield by Country", col="10-year yield",
         lede="What each government pays to borrow for ten years, the market's gauge of inflation and interest rate expectations."),
    dict(slug="currency-change-against-us-dollar-by-country", metric="exchange-rate", fx_change=True,
         title="Currency Change Against the US Dollar by Country", col="Change vs US$, last full year",
         lede="How much each currency gained or lost against the US dollar over the last completed calendar year, comparing that year's average rate with the year before. For currencies with monthly data the average is taken over the twelve month-end rates; where only an annual figure is published (World Bank official rate), that annual average is used. Exchange rates themselves are not comparable across currencies, so this ranks the change, not the rate. Above zero means the currency strengthened. Euro area members share the euro and appear once, as the Eurozone."),
    dict(slug="government-debt-by-country", metric="government-debt", title="Government Debt to GDP by Country", col="Debt, % of GDP",
         lede="Everything each government owes, compared with the size of its economy."),
    dict(slug="government-budget-by-country", metric="government-budget", title="Government Budget Balance by Country", col="Balance, % of GDP", units=["%"], freqs=["years"], flow=True,
         lede="Each government's budget surplus or deficit for its latest full year, as a share of GDP. Below zero is a deficit."),
    dict(slug="current-account-by-country", metric="current-account-to-gdp", title="Current Account to GDP by Country", col="Current account, % of GDP", freqs=["years"], flow=True,
         lede="Each economy's overall balance with the rest of the world, trade plus investment income, as a share of GDP."),
    dict(slug="foreign-direct-investment-by-country", metric="foreign-direct-investment", title="Foreign Direct Investment by Country", col="FDI inflows, % of GDP", freqs=["years"], flow=True,
         lede="Money invested into each economy's businesses from abroad, as a share of GDP."),
    dict(slug="business-confidence-by-country", metric="business-confidence", title="Business Confidence by Country", col="Index (average = 100)",
         lede="The OECD's survey measure of how optimistic firms are. 100 is each country's long-run average."),
    dict(slug="gdp-per-capita-by-country", metric="gdp-per-capita", title="GDP per Capita by Country", col="GDP per person (US$)", usd=True, freqs=["years"],
         lede="Each economy's output per person over its latest complete calendar year, converted to US dollars at that year's average exchange rate."),
    dict(slug="population-by-country", metric="population", title="Population by Country", col="Population", freqs=["years"],
         lede="How many people live in each economy, from the World Bank's mid-year estimates for the latest published year."),
]
RANKING_BY_METRIC = {r["metric"]: r for r in RANKINGS}
# Maps a ranking's own metric slug to the concept key Compare's own
# ?metric= URL parameter expects (see compare.html). For every ranking
# except interest-rate this is just that metric's first data key
# (METRIC_BY_SLUG[...]["keys"][0]) -- they were named to match on
# purpose. interest-rate is the one exception: its "keys" list is every
# individual central-bank rate (boe_rate, fed_funds, ecb_rate, ...),
# because different countries feed the same indicator page from
# different named series, but Compare has one unified "policy_rate"
# concept card for all of them, not one card per bank.
RANKING_CONCEPT_OVERRIDE = {"interest-rate": "policy_rate", "exchange-rate": "fx_usd_change"}
# Flow rankings (flow=True) show the last completed calendar year only,
# the same rule Compare applies: a flow for a year that has not ended is a
# part-year total and is never shown. Every figure is a published
# observation for that year (or, for GDP, the year's published quarters
# added together, the way an annual GDP figure is itself built). Stock and
# rate rankings show each country's latest published reading.
def flow_year():
    return date.today().year - 1

RATE_ADJ_KEYS = {"boe_rate", "fed_funds", "fed_funds_upper", "fed_funds_lower", "ecb_rate", "boj_rate",
                  "overnight_rate", "policy_rate", "bond_yield_10y", "fx_usd"}

def adjustment_of(text, key="", freq=""):
    """Seasonal adjustment for one series, in this order:

    1. the citation says so in words;
    2. interest rates: seasonal adjustment does not apply to a policy rate
       or a bond yield, which are point-in-time prices, not flows;
    3. annual data: there is no within-year pattern to remove;
    4. the series identifier states it, for families where the publisher
       documents the convention:
         - IMF IFS: NGDPSAXDC.. / NGDPRSAXDC.. are seasonally adjusted and
           NGDPNSAXDC.. / NGDPRNSAXDC.. are not (checked against FRED's own
           seasonal-adjustment field for these series);
         - OECD MEI via FRED: the trailing letter after the unit code is S
           for seasonally adjusted and N for not (FRED tags these series SA
           or NSA to match);
         - Eurostat HICP (…NEST, or a citation naming HICP): Eurostat
           publishes the HICP unadjusted;
         - OECD business confidence (BCICP): published seasonally adjusted,
           normalised to a long-run average of 100;
         - OECD live prices system / Main Economic Indicators CPI (level,
           YoY or MoM, any country): OECD's own FAQ states plainly that
           "The OECD publishes non-seasonally adjusted national CPIs that
           are not usually revised" -- confirmed Sep 2026 against FRED's
           OECD CPI series metadata (e.g. OECDCPALTT01IXOBM/GYM/GYQ, and
           per-country mirrors such as SWECPIALLQINMEI, JPNCPIALLMINMEI),
           all tagged Not Seasonally Adjusted regardless of country or
           transformation;
         - INDEC (Argentina) CPI/IPC: published NSA only, no seasonally
           adjusted domestic series exists;
         - Eurostat quarterly national accounts GDP via FRED (mnemonics of
           the form {CLV,CP}M{NAC,EUR}[S|NSA]...B1GQ<country>): the letter
           immediately after NAC/EUR states it directly -- S before (C)AB1GQ
           is seasonally adjusted (confirmed for both the "...SCAB1GQ.."
           and "...SAB1GQ.." spellings -- Switzerland's own mnemonic uses
           the shorter one), NSA before B1GQ is not (confirmed Sep 2026
           against FRED metadata for Austria, Ireland and Switzerland
           specifically; this is Eurostat's own published naming
           convention, not inferred);
         - OECD National Accounts GDP-by-expenditure growth via FRED,
           mnemonics ending RQPSMEI/RAPSMEI (e.g. CHLGDPRQPSMEI,
           NORGDPRQPSMEI, ESPGDPRQPSMEI) or NAEXKP0<n>G[PY]SAQ (Colombia):
           all confirmed Seasonally Adjusted (ADJUSTMENT: Y in OECD's own
           data filters, checked per-country via FRED, not assumed from
           one example);
         - OECD harmonized unemployment rate via FRED, mnemonics of the
           form LRHU...<digit>S or ...<digit>N (e.g. LRHUTTTTDKM156S):
           trailing S/N states seasonally adjusted or not directly,
           confirmed against FRED metadata for Denmark, Ireland and the US;
         - A citation that says "Not applicable: <reason>" verbatim (e.g.
           Norway debt_gdp, a quarterly stock with no SA/NSA variant in its
           Eurostat dataset) surfaces that reason directly rather than
           falling through to None.

    The final 10 (of an original 81) were resolved by reading the actual
    fetch script for each -- the query parameters and code comments there
    are the most authoritative source there is, more so than any citation
    text: Austria/Poland trade_balance query indic_et=TRD_VAL (the plain,
    not seasonally-and-calendar-adjusted variant); Norway deficit passes
    s_adj="NSA" explicitly, debt_gdp's dataset has no s_adj dimension at
    all; Spain gdp_level/gdp_real pass s_adj="SCA"; Japan trade_balance's
    own comment identifies the OECD "667S" family, confirmed SA via FRED;
    Mexico gdp_growth is derived from real GDP NGDPRSAXDCMXQ (v1.6.33;
    before that it was wrongly derived from nominal GDP), covered by
    the IMF IFS SAXDC rule above; India cpi follows the same OECD CPI
    convention documented above; India unemployment's MoSPI source
    bulletin states plainly it is not seasonally adjusted.

    Anything else returns None and the page says the source doesn't state it.
    Nothing here is inferred from the numbers themselves."""
    t = (text or "").lower()
    if re.search(r"\bnot seasonally adjusted\b|\bnon[- ]seasonally adjusted\b|\bnsa\b|\bunadjusted\b", t):
        return "Not seasonally adjusted"
    if re.search(r"\bseasonally (?:and calendar )?adjusted\b|\bsa\b|\bswda\b|\bworking[- ]day adjusted\b", t):
        return "Seasonally adjusted"
    m0 = re.search(r"not applicable[:,]?\s*([^.]*)\.?", t)
    if m0:
        reason = m0.group(1).strip()
        return f"Not applicable, {reason}" if reason else "Not applicable"
    if "oecd live prices system" in t or "oecd prices database" in t:
        return "Not seasonally adjusted"
    if "indec" in t and ("cpi" in t or "ipc" in t):
        return "Not seasonally adjusted"
    if key == "fx_usd":
        return "Not applicable, exchange rates are market prices and are not seasonally adjusted"
    if key in RATE_ADJ_KEYS:
        return "Not applicable, interest rates are not seasonally adjusted"
    if freq == "years":
        return "Not applicable, annual data"
    up = (text or "").upper()
    if re.search(r"NGDPR?NSAXDC", up):
        return "Not seasonally adjusted"
    if re.search(r"NGDPR?SAXDC", up):
        return "Seasonally adjusted"
    if "BCICP" in up:
        return "Seasonally adjusted"
    if "HICP" in up or re.search(r"[A-Z0-9]+M086NEST\b", up):
        return "Not seasonally adjusted"
    if re.search(r"XT[A-Z0-9]*SA[MQ]\b", up):   # OECD MEI trade code ending SAM/SAQ
        return "Seasonally adjusted"
    if re.search(r"M(?:NAC|EUR)SC?AB1GQ", up):
        return "Seasonally adjusted"
    if re.search(r"M(?:NAC|EUR)NSAB1GQ", up):
        return "Not seasonally adjusted"
    if re.search(r"\b[A-Z]{3}GDPR[AQ]PSMEI\b", up):
        return "Seasonally adjusted"
    if re.search(r"\b[A-Z]{3}NAEXKP0\dG[PY]SAQ\b", up):
        return "Seasonally adjusted"
    m2 = re.search(r"\bLRHU[A-Z0-9]*\d([SN])\b", up)
    if m2:
        return "Seasonally adjusted" if m2.group(1) == "S" else "Not seasonally adjusted"
    m = re.search(r"\b[A-Z]{2,}[A-Z0-9]*\d{2}[A-Z]{1,3}(?:667|657|659|086|156)([SN])\b", up)
    if m:
        return "Seasonally adjusted" if m.group(1) == "S" else "Not seasonally adjusted"
    return None


def short_source(text):
    """(publisher, series) for the ranking table's Source column, taken from
    the same citation string shown under each country's chart."""
    head = re.sub(r"^Calculated from\s+", "", (text or "").split(" \u00b7 ")[0]).strip()
    rest = text or ""
    m = re.match(r"^FRED series\s+(\S+)", head)
    if m:
        for agency in ("IMF", "Eurostat", "OECD", "BLS", "BEA", "Cabinet Office", "ECB", "BIS", "World Bank"):
            if agency in rest:
                return f"{agency} via FRED", m.group(1)
        return "FRED", m.group(1)
    m = re.match(r"^(World Bank|Eurostat|OECD|ONS|IMF)\s+(?:series\s+)?(\S+)", head)
    if m:
        return m.group(1), m.group(2)
    return head, ""

# Old standalone pages that used to rank here; they now forward to the new ones.
LEGACY_RANKING_REDIRECTS = {
    "gdp-by-country": "gdp-by-country",
    "inflation-by-country": "inflation-rate-by-country",
    "unemployment-by-country": "unemployment-rate-by-country",
}

GDP_RAW_COUNTRIES = {"US", "Japan"}          # already published at an annual rate
GDP_ALREADY_USD = {"US"}      # no Convert to USD$; no FX conversion (v1.9.138: Switzerland now in CHF)


def gdp_in_usd(country, data):
    """v1.9.137: GDP (and so GDP per person) is already in US dollars when the economy is listed above or when
    this run's GDP series is the World Bank's current-US$ figure (Thailand uses it whenever its quarterly
    national accounts are unavailable). A fixed list missed Thailand, and the rankings converted its US$577bn
    a second time, to US$17.6bn."""
    if country in GDP_ALREADY_USD:
        return True
    g = ((data or {}).get("series") or {}).get("gdp_level") or {}
    lab = g.get("label", "")
    return str(g.get("unit", "")).startswith("$") and ("NY.GDP.MKTP.CD" in lab or "US$" in lab)
RATE_KEYS = {"boe_rate", "fed_funds", "ecb_rate", "boj_rate", "overnight_rate", "policy_rate", "bond_yield_10y"}
NATIVE_DOLLAR = {"Australia": "A$", "Brazil": "R$", "Canada": "C$", "Mexico": "MX$", "South Africa": "R"}
NATIVE_KEYS = {"gdp_level", "gdp_real", "trade_balance", "exports", "imports", "gdp_per_capita"}
STALE_DAYS = {"days": 10, "months": 75, "quarters": 150, "years": 660}
MONTH_NAMES = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
MINUS = "\u2212"

# ---------------------------------------------------------------------------
# Formatting: Python port of fmtNum() in indicator-kit.js. Keep in step.
# ---------------------------------------------------------------------------
def _clean_unit(u):
    return re.sub(r"\s*\([^)]*\)\s*$", "", str(u or "")).strip()

def unit_kind(u):
    c = _clean_unit(u)
    if " per " in c:
        return "fx"
    if "%" in c:
        return "pct"
    if c in ("index", ""):
        return "index"
    return "cur"

def scale_of(u):
    c = _clean_unit(u)
    for suf, m in (("tn", 1e12), ("bn", 1e9), ("m", 1e6), ("k", 1e3)):
        if c.endswith(suf):
            return m
    return 1

# ISO-coded units with a display glyph; must match indicator-kit.js ISO_GLYPH.
ISO_GLYPH = {"AUD": "A$", "BRL": "R$", "CAD": "C$", "MXN": "MX$", "ZAR": "R", "CNY": "CN\u00a5", "THB": "\u0e3f", "TRY": "\u20ba", "IDR": "Rp", "SGD": "S$",
             "ARS": "AR$", "CLP": "CLP$", "COP": "COL$", "MYR": "RM", "NZD": "NZ$", "PHP": "\u20b1", "TWD": "NT$", "VND": "\u20ab", "NGN": "\u20a6", "EGP": "E\u00a3", "PEN": "S/", "HKD": "HK$", "PKR": "Rs", "RUB": "\u20bd", "CRC": "\u20a1", "UAH": "\u20b4", "BDT": "\u09f3", "KES": "KSh", "AED": "AED", "KZT": "\u20b8", "DZD": "DA", "QAR": "QR", "KWD": "KD", "ETB": "Br", "DOP": "RD$", "GHS": "GH\u20b5", "GTQ": "Q", "UZS": "so\u02bbm", "OMR": "RO", "AOA": "Kz", "LKR": "Rs", "RSD": "RSD", "XOF": "CFA", "TZS": "TSh", "UYU": "$U", "AZN": "\u20bc", "UGX": "USh", "JOD": "JD", "TND": "DT", "PYG": "\u20b2", "BHD": "BD", "NPR": "Rs", "HNL": "L", "GEL": "\u20be", "BAM": "KM", "ZMW": "ZK", "ALL": "Lek", "AMD": "\u058f", "MNT": "\u20ae", "JMD": "J$", "MKD": "MKD"}

def symbol_of(u, key, country, dollarised=False):
    c = _clean_unit(u)
    m = re.match(r"^[^a-zA-Z0-9]+", c)
    if m:
        sym = m.group(0)
    else:
        code = re.match(r"^([A-Z]{3})(tn|bn|m|k)?$", c)
        sym = (ISO_GLYPH.get(code.group(1), code.group(1))) if code else ""
    if sym == "$" and not dollarised and key in NATIVE_KEYS and country in NATIVE_DOLLAR:
        sym = NATIVE_DOLLAR[country]
    # v1.9.139: outside the US, a series still published in US dollars (Argentina, Indonesia trade) reads "US$"
    if sym == "$" and not dollarised and country and country != "US":
        sym = "US$"
    return sym

def _trim(s):
    return re.sub(r"(\.\d*[1-9])0+(?!\d)|\.0+(?!\d)", lambda m: m.group(1) or "", s, count=1)

def _fixed(x, d):
    """JavaScript's Number.prototype.toFixed: round the exact binary value
    half away from zero. Python's format() rounds half to even, which prints
    0.25 as 0.2 where the browser prints 0.3; this keeps the two identical."""
    q = Decimal(1).scaleb(-d)
    return str(Decimal(x).quantize(q, rounding=ROUND_HALF_UP))

def fmt_num(v, unit, key="", country="", mode="value", dollarised=False):
    """v1.9.66: a value that rounds to zero is shown unsigned ("0.0%", not "−0.0%")."""
    out = _fmt_num_raw(v, unit, key, country, mode, dollarised)
    if out[:1] in (MINUS, "+") and not re.search(r"[1-9]", out):
        out = out[1:]
    return out

def _fmt_num_raw(v, unit, key="", country="", mode="value", dollarised=False):
    if v is None:
        return "n/a"
    kind = unit_kind(unit)
    neg = v < 0
    sign = MINUS if neg else ("+" if mode == "delta" and v > 0 else "")
    a = abs(v)
    if kind == "pct":
        dp = 2 if key in RATE_KEYS else 1
        if mode == "axis":
            return (MINUS if neg else "") + _trim(_fixed(a, 2)) + "%"
        if mode == "delta":
            return sign + _fixed(a, dp) + "pp"
        return (MINUS if neg else "") + _fixed(a, dp) + "%"
    if kind == "index":
        if mode == "axis":
            return (MINUS if neg else "") + _trim(_fixed(a, 1))
        if mode == "delta":
            return sign + _fixed(a, 1) + " pts"
        return (MINUS if neg else "") + _fixed(a, 1)
    if kind == "fx":
        quote, base = _clean_unit(unit).split(" per ", 1)
        dp = fx_dp(a) if mode != "delta" else (0 if a >= 1000 else (2 if a >= 1 else 4))
        if a == 0:
            dp = 0                                   # "$0" on an axis, not "$0.0000"
        num = re.sub(r"^(\d+)", lambda g: f"{int(g.group(1)):,}", _fixed(a, dp))  # JS toFixed rounding
        if mode == "axis":
            return quote + _trim(num)
        if mode == "delta":
            return sign + quote + num
        if mode == "cell":
            return quote + num
        return quote + num + " per " + base
    sym = symbol_of(unit, key, country, dollarised)
    ab = a * scale_of(unit)
    d = 2 if mode == "cell" else 1   # v1.9.139: headline figures one decimal for tn/bn, as on every country-page tile
    if ab >= 1e12:
        out = _fixed(ab / 1e12, d) + "tn"
    elif ab >= 1e9:
        out = _fixed(ab / 1e9, d) + "bn"
    elif ab >= 1e6:
        out = _fixed(ab / 1e6, 0 if ab >= 1e8 else 1) + "m"
    elif ab >= 1e3:
        out = _fixed(ab / 1e3, 0 if ab >= 1e5 else 1) + "k"
    else:
        out = _fixed(ab, 0)
    out = out if (mode == "cell" or (mode == "value" and re.search(r"(tn|bn)$", out))) else _trim(out)   # tiles keep "2.0tn"
    # Economies measured in trillions of a small-unit currency (COP, IDR,
    # KRW, ARS) run past 1,000tn; group the digits so they stay readable.
    out = re.sub(r"^(\d+)", lambda m: f"{int(m.group(1)):,}", out)
    # v1.9.139: a change of under a thousand people says so ("+496 people", not "+496" beside "2.9m")
    if mode == "delta" and _clean_unit(unit) == "people" and ab < 1e3:
        return sign + sym + out + " people"
    return sign + sym + out

def fx_dp(a):
    """Decimals for an exchange rate: enough to show a real move at every
    magnitude, from US$0.7111 per A$1 to Rp16,478 per US$1."""
    return 0 if a >= 1000 else (2 if a >= 100 else 4)

def delta_dp(unit, key):
    k = unit_kind(unit)
    if k == "pct":
        return 2 if key in RATE_KEYS else 1
    if k == "index":
        return 1
    return None

def rounded_delta(d, unit, key):
    dp = delta_dp(unit, key)
    return round(d, dp) if dp is not None else d

def usd_unit(u):
    s = scale_of(u)
    return {1e12: "$tn", 1e9: "$bn", 1e6: "$m", 1e3: "$k"}.get(s, "$")

# Old name, still imported by generate_og_images.py.
def fmt_value(v, unit, key="", country=""):
    return fmt_num(v, unit, key, country, "value")

# v1.9.7: the ONS's Labour Force Survey rates are rolling three-month averages labelled by their
# MIDDLE month ("2026-07" is June to August 2026). Shown as the ONS publishes them and compared with
# the previous non-overlapping three months, as on the country page (v1.9.5).
ROLLING_3M_MID = {("UK", "unemployment"), ("UK", "employment"), ("UK", "inactivity"), ("UK", "unemployment_1624")}


def is_rolling3m(country, key):
    return (country, key) in ROLLING_3M_MID


def fmt_rolling3m(period):
    y, m = int(str(period)[:4]), int(str(period)[5:7])
    sy, sm = (y, m - 1) if m > 1 else (y - 1, 12)
    ey, em = (y, m + 1) if m < 12 else (y + 1, 1)
    a, b = MONTH_NAMES[sm - 1], MONTH_NAMES[em - 1]
    return f"{a}\u2013{b} {ey}" if sy == ey else f"{a} {sy}\u2013{b} {ey}"


def fmt_period_label(period):
    period = str(period or "")
    m = re.match(r"^(\d{4})-(\d{2})$", period)
    if m:
        return f"{MONTH_NAMES[int(m.group(2))-1]} {m.group(1)}"
    m = re.match(r"^(\d{4})-Q(\d)$", period)
    if m:
        return f"Q{m.group(2)} {m.group(1)}"
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", period)   # v1.9.131: daily (bond yields)
    if m:
        return f"{int(m.group(3))} {MONTH_NAMES[int(m.group(2))-1]} {m.group(1)}"
    return period

def iso_period(label, end=False):
    """schema.org temporalCoverage wants ISO 8601, which has no quarters."""
    m = re.fullmatch(r"(\d{4})-Q([1-4])", str(label or "").strip())
    if m:
        # v1.9.131: a coverage END is the quarter's last month (Q2 ends 2026-06, not 2026-04)
        return "{}-{:02d}".format(m.group(1), (int(m.group(2)) - 1) * 3 + (3 if end else 1))
    return str(label or "").strip()

def period_end_date(period):
    m = re.match(r"^(\d{4})-(\d{2})$", period)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        ny, nmo = (y + 1, 1) if mo == 12 else (y, mo + 1)
        return date(ny, nmo, 1) - timedelta(days=1)
    m = re.match(r"^(\d{4})-Q(\d)$", period)
    if m:
        y, q = int(m.group(1)), int(m.group(2))
        mo = q * 3
        ny, nmo = (y + 1, 1) if mo == 12 else (y, mo + 1)
        return date(ny, nmo, 1) - timedelta(days=1)
    m = re.match(r"^(\d{4})$", period)
    if m:
        return date(int(m.group(1)), 12, 31)
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})$", period)   # v1.9.131: daily
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return date.today()

def freshness_period(country, key, period, freq):
    """The period a figure's freshness is measured from. A UK rolling three-month figure is stored under its middle
    month (2026-07 is Jun to Aug 2026), so it is measured from the window's last month, not the middle one (v1.9.25)."""
    if freq == "months" and is_rolling3m(country, key):
        y, mo = int(str(period)[:4]), int(str(period)[5:7])
        return f"{y + (mo == 12)}-{mo % 12 + 1:02d}"
    return period


def is_fresh(period, freq):
    return (date.today() - period_end_date(period)).days <= STALE_DAYS.get(freq, 90)

def annualize_gdp_points(points, freq, country_name):
    if country_name in GDP_RAW_COUNTRIES or freq == "years":
        return points
    out = []
    for i in range(3, len(points)):
        w = points[i-3:i+1]
        if any(p[1] is None for p in w):
            continue
        out.append([points[i][0], sum(p[1] for p in w)])
    return out

def _month_key(p):
    m = re.match(r"^(\d{4})", p)
    if not m:
        return None
    y = int(m.group(1))
    q = re.match(r"^\d{4}-Q([1-4])$", p)
    if q:
        return y * 12 + (int(q.group(1)) - 1) * 3
    mm = re.match(r"^\d{4}-(\d{2})$", p)
    if mm:
        return y * 12 + int(mm.group(1)) - 1
    return y * 12

def rate_for_period(p, hist):
    """Port of the country pages' rateForPeriod()."""
    if not hist:
        return None
    if re.match(r"^\d{4}$", p):
        matches = [h for h in hist if h[0].startswith(p + "-")]
    elif re.match(r"^\d{4}-Q[1-4]$", p):
        y, q = p[:4], int(p[6])
        s = (q - 1) * 3 + 1
        want = {f"{y}-{n:02d}" for n in (s, s + 1, s + 2)}
        matches = [h for h in hist if h[0] in want]
    else:
        matches = [h for h in hist if h[0] == p]
    if matches:
        return sum(h[1] for h in matches) / len(matches)
    same_year = [h for h in hist if h[0] == p[:4]]   # v2.0.38: as the pages (v1.9.131)
    if same_year:
        return same_year[0][1]
    k = _month_key(p)
    return min(hist, key=lambda h: abs(_month_key(h[0]) - k))[1]

def to_usd_value(v, period, fx):
    r = rate_for_period(period, fx.get("history")) if fx.get("history") else fx.get("rate")
    if not r:
        return None
    return v * r if fx.get("direction") == "multiply" else v / r

def load_json(name):
    with open(os.path.join(ROOT, name), encoding="utf-8") as f:
        return json.load(f)

def data_file_for(iso2):
    return f"data-{iso2}.json"

def clean_points(series):
    return [p for p in (series or {}).get("points", []) if p and p[1] is not None]

def resolve(country, series, sources, m):
    """The series behind metric m for one country, or None. Returns
    (key, series, points) with GDP annualised exactly as on the country page."""
    for k in m["keys"]:
        if k in series and k in sources:
            s = series[k]
            pts = clean_points(s)
            if m.get("ann"):
                pts = annualize_gdp_points(pts, s.get("freq", ""), country)
            if len(pts) >= 2:
                return k, s, pts
    return None


HEADER_HTML_BASE = """<script>(function(){
  try{
    var saved = localStorage.getItem("eatlas_theme");
    if(saved === "dark" || (!saved && window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches)){
      document.documentElement.setAttribute("data-theme", "dark");
    }
  }catch(e){}
})();</script>
<nav class="top"><div class="wrap">
 <a class="brand" href="../index"><img src="../logo-64.png" alt="" width="26" height="26" style="display:block;border-radius:50%;background:#fff;padding:1px;">The Economic Atlas</a>
 <button type="button" class="navtoggle" id="navToggle" aria-label="Menu" aria-expanded="false" aria-controls="navLinks">
 <span></span><span></span><span></span>
 </button>
 <div class="navlinks" id="navLinks">
 <a class="item" href="../about">About</a>
 <a class="item" href="../methodology">Methodology</a>
 <a class="item" href="../contact">Contact</a>
 <button type="button" class="authbtn" id="authBtn">Sign Up</button>
 <button type="button" class="theme-toggle" id="themeToggle" aria-label="Switch to dark mode" title="Switch to dark mode">&#127769;</button>
 </div>
</div></nav>
<nav class="sub"><div class="wrap">
 <div class="dropdown">
 <button type="button" class="dropbtn" id="macroBtn" aria-haspopup="true" aria-expanded="false">Country Breakdowns <span class="caret">&#9662;</span></button>
 <div class="dropdown-panel" id="macroPanel">
 <div class="doverview">
 <a href="../index">Overview</a>
 </div>
 <div class="dcol">
 <p class="dhead">Europe</p>
 <a href="../albania">Albania</a>
 <a href="../austria">Austria</a>
 <a href="../belgium">Belgium</a>
 <a href="../bosnia-and-herzegovina">Bosnia and Herzegovina</a>
 <a href="../bulgaria">Bulgaria</a>
 <a href="../croatia">Croatia</a>
 <a href="../cyprus">Cyprus</a>
 <a href="../czechia">Czechia</a>
 <a href="../estonia">Estonia</a>
 </div>
 <div class="dcol dcont">
 <a href="../eurozone">Eurozone</a>
 <a href="../finland">Finland</a>
 <a href="../france">France</a>
 <a href="../germany">Germany</a>
 <a href="../greece">Greece</a>
 <a href="../hungary">Hungary</a>
 <a href="../iceland">Iceland</a>
 <a href="../ireland">Ireland</a>
 <a href="../italy">Italy</a>
 </div>
 <div class="dcol dcont">
 <a href="../latvia">Latvia</a>
 <a href="../lithuania">Lithuania</a>
 <a href="../luxembourg">Luxembourg</a>
 <a href="../malta">Malta</a>
 <a href="../netherlands">Netherlands</a>
 <a href="../north-macedonia">North Macedonia</a>
 <a href="../poland">Poland</a>
 <a href="../portugal">Portugal</a>
 <a href="../romania">Romania</a>
 </div>
 <div class="dcol dcont">
 <a href="../russia">Russia</a>
 <a href="../serbia">Serbia</a>
 <a href="../slovakia">Slovakia</a>
 <a href="../slovenia">Slovenia</a>
 <a href="../spain">Spain</a>
 <a href="../switzerland">Switzerland</a>
 <a href="../turkey">Turkey</a>
 <a href="../uk">UK</a>
 <a href="../ukraine">Ukraine</a>
 </div>
 <div class="dcol">
 <p class="dhead">Asia</p>
 <a href="../armenia">Armenia</a>
 <a href="../azerbaijan">Azerbaijan</a>
 <a href="../bangladesh">Bangladesh</a>
 <a href="../china">China</a>
 <a href="../georgia">Georgia</a>
 <a href="../hong-kong">Hong Kong</a>
 <a href="../india">India</a>
 <a href="../indonesia">Indonesia</a>
 <a href="../japan">Japan</a>
 <a href="../kazakhstan">Kazakhstan</a>
 <a href="../malaysia">Malaysia</a>
 </div>
 <div class="dcol dcont">
 <a href="../mongolia">Mongolia</a>
 <a href="../nepal">Nepal</a>
 <a href="../pakistan">Pakistan</a>
 <a href="../philippines">Philippines</a>
 <a href="../singapore">Singapore</a>
 <a href="../southkorea">South Korea</a>
 <a href="../sri-lanka">Sri Lanka</a>
 <a href="../taiwan">Taiwan</a>
 <a href="../thailand">Thailand</a>
 <a href="../uzbekistan">Uzbekistan</a>
 <a href="../vietnam">Vietnam</a>
 </div>
 <div class="dcol dlow">
 <p class="dhead">Africa</p>
 <a href="../algeria">Algeria</a>
 <a href="../angola">Angola</a>
 <a href="../cote-divoire">Côte d'Ivoire</a>
 <a href="../egypt">Egypt</a>
 <a href="../ethiopia">Ethiopia</a>
 <a href="../ghana">Ghana</a>
 <a href="../kenya">Kenya</a>
 </div>
 <div class="dcol dcont dlow">
 <a href="../morocco">Morocco</a>
 <a href="../nigeria">Nigeria</a>
 <a href="../southafrica">South Africa</a>
 <a href="../tanzania">Tanzania</a>
 <a href="../tunisia">Tunisia</a>
 <a href="../uganda">Uganda</a>
 <a href="../zambia">Zambia</a>
 </div>
 <div class="dcol dlow">
 <p class="dhead">North America</p>
 <a href="../canada">Canada</a>
 <a href="../costa-rica">Costa Rica</a>
 <a href="../cuba">Cuba</a>
 <a href="../dominican-republic">Dominican Republic</a>
 <a href="../guatemala">Guatemala</a>
 <a href="../honduras">Honduras</a>
 <a href="../jamaica">Jamaica</a>
 <a href="../mexico">Mexico</a>
 <a href="../us">U.S.</a>
 </div>
 <div class="dcol dlow">
 <p class="dhead">Middle East</p>
 <a href="../bahrain">Bahrain</a>
 <a href="../israel">Israel</a>
 <a href="../jordan">Jordan</a>
 <a href="../kuwait">Kuwait</a>
 <a href="../oman">Oman</a>
 <a href="../qatar">Qatar</a>
 <a href="../saudiarabia">Saudi Arabia</a>
 <a href="../uae">United Arab Emirates</a>
 </div>
 <div class="dcol dlow">
 <p class="dhead">South America</p>
 <a href="../argentina">Argentina</a>
 <a href="../brazil">Brazil</a>
 <a href="../chile">Chile</a>
 <a href="../colombia">Colombia</a>
 <a href="../paraguay">Paraguay</a>
 <a href="../peru">Peru</a>
 <a href="../uruguay">Uruguay</a>
 </div>
 <div class="dcol dend">
 <p class="dhead">Scandinavia</p>
 <a href="../denmark">Denmark</a>
 <a href="../norway">Norway</a>
 <a href="../sweden">Sweden</a>
 </div>
 <div class="dcol dend">
 <p class="dhead">Oceania</p>
 <a href="../australia">Australia</a>
 <a href="../newzealand">New Zealand</a>
 </div>
 </div>
 </div>
 <a class="item" href="../compare">Compare</a>
 <a class="item" href="../rankings">Rankings</a>
 <a class="item" href="../dashboard">My Dashboard</a>
 <a class="item" href="../chartmaker" id="navChartmakerLink">Chartmaker</a>
 <a class="item" href="../calendar" id="navCalendarLink">Calendar</a>
 <a class="item" href="../markets" id="navMarketsLink">Markets</a>
</div></nav>
<script>
(function(){
  // Shared toggle behaviour for any nav dropdown -- originally written
  // just for Country Breakdowns, now reused for About too rather than
  // duplicating the same open/close/outside-click/Escape logic twice.
  function wireDropdown(btnId, panelId){
    var btn = document.getElementById(btnId);
    var panel = document.getElementById(panelId);
    if(!btn || !panel) return;
    function close(){
      panel.classList.remove("open"); btn.classList.remove("open");
      btn.setAttribute("aria-expanded","false");
    }
    btn.addEventListener("click", function(e){
      e.stopPropagation();
      var isOpen = panel.classList.toggle("open");
      btn.classList.toggle("open", isOpen);
      btn.setAttribute("aria-expanded", isOpen ? "true" : "false");
    });
    document.addEventListener("click", function(e){
      if(!panel.contains(e.target) && e.target !== btn) close();
    });
    document.addEventListener("keydown", function(e){ if(e.key === "Escape") close(); });
  }
  wireDropdown("macroBtn", "macroPanel");
  // Mobile hamburger menu -- independent of the country-breakdown
  // dropdown above (which still works exactly the same way, just
  // nested inside this menu once it's open on narrow screens).
  var navToggle = document.getElementById("navToggle");
  var navLinks = document.getElementById("navLinks");
  function closeNavMenu(){
    navLinks.classList.remove("open");
    navToggle.classList.remove("open");
    navToggle.setAttribute("aria-expanded", "false");
  }
  navToggle.addEventListener("click", function(e){
    e.stopPropagation();
    var isOpen = navLinks.classList.toggle("open");
    navToggle.classList.toggle("open", isOpen);
    navToggle.setAttribute("aria-expanded", isOpen ? "true" : "false");
  });
  document.addEventListener("click", function(e){
    if(!navLinks.contains(e.target) && e.target !== navToggle) closeNavMenu();
  });
  document.addEventListener("keydown", function(e){ if(e.key === "Escape") closeNavMenu(); });
  var themeBtn = document.getElementById("themeToggle");
  function updateThemeIcon(){
    var isDark = document.documentElement.getAttribute("data-theme") === "dark";
    themeBtn.innerHTML = isDark ? "&#9728;&#65039;" : "&#127769;";
    themeBtn.setAttribute("aria-label", isDark ? "Switch to light mode" : "Switch to dark mode");
    themeBtn.setAttribute("title", isDark ? "Switch to light mode" : "Switch to dark mode");
  }
  if(themeBtn){
    updateThemeIcon();
    themeBtn.addEventListener("click", function(){
      var isDark = document.documentElement.getAttribute("data-theme") === "dark";
      if(isDark){
        document.documentElement.removeAttribute("data-theme");
        try{ localStorage.setItem("eatlas_theme", "light"); }catch(e){}
      } else {
        document.documentElement.setAttribute("data-theme", "dark");
        try{ localStorage.setItem("eatlas_theme", "dark"); }catch(e){}
      }
      updateThemeIcon();
    });
  }
})();
</script>
<template id="authModalTpl">
<div class="auth-modal" id="authModal" hidden>
 <div class="auth-modal-backdrop" id="authModalBackdrop"></div>
 <div class="auth-modal-content">
 <button type="button" class="auth-modal-close" id="authModalClose" aria-label="Close">&times;</button>
 <div id="authFormView">
 <h2 id="authModalTitle">Log in</h2>
 <p class="auth-modal-sub" id="authModalSub">Welcome back.</p>
 <div class="auth-login-cta" id="authLoginCta" hidden>
 <p class="auth-login-lead">Already have an account?</p>
 <button type="button" class="auth-login-shine" id="authLoginShine">Log in</button>
 <div class="auth-or"><span>or sign up below</span></div>
 </div>
 <form id="authForm">
 <div class="auth-field">
 <label for="authEmail">Email</label>
 <input type="email" id="authEmail" required autocomplete="email">
 </div>
 <div class="auth-field">
 <label for="authPassword">Password</label>
 <input type="password" id="authPassword" required autocomplete="current-password" minlength="6">
 </div>
 <div class="auth-terms" id="authTermsRow" hidden style="margin:2px 0 12px;font-size:12.5px;line-height:1.5;color:var(--ink2)"><p style="margin:0 0 8px">Creating an account means you accept the Terms of Service and Privacy policy.</p><a class="ea-btn sm" href="../terms" target="_blank" rel="noopener">Terms of Service</a> <a class="ea-btn sm" href="../privacy" target="_blank" rel="noopener">Privacy policy</a></div>
 <button type="submit" class="btn auth-submit" id="authSubmitBtn">Log in</button>
 </form>
 <p class="auth-toggle" id="authForgotRow"><button type="button" id="authForgotBtn">Forgot password?</button></p>
 <p class="auth-toggle" id="authToggleRow">Don't have an account? <button type="button" id="authToggleBtn">Sign up</button></p>
 <p class="auth-msg" id="authMsg"></p>
 </div>
 <div id="authForgotView" hidden>
 <h2>Reset password</h2>
 <p class="auth-modal-sub">Enter your email and we'll send a reset link.</p>
 <form id="authForgotForm">
 <div class="auth-field">
 <label for="authForgotEmail">Email</label>
 <input type="email" id="authForgotEmail" required autocomplete="email">
 </div>
 <button type="submit" class="btn auth-submit" id="authForgotSubmitBtn">Send reset link</button>
 </form>
 <p class="auth-toggle"><button type="button" id="authBackToLoginBtn">Back to log in</button></p>
 <p class="auth-msg" id="authForgotMsg"></p>
 </div>
 <div id="authResetView" hidden>
 <h2>Set a new password</h2>
 <p class="auth-modal-sub">Choose a new password for your account.</p>
 <form id="authResetForm">
 <div class="auth-field">
 <label for="authNewPassword">New password</label>
 <input type="password" id="authNewPassword" required autocomplete="new-password" minlength="6">
 </div>
 <button type="submit" class="btn auth-submit" id="authResetSubmitBtn">Set new password</button>
 </form>
 <p class="auth-msg" id="authResetMsg"></p>
 </div>
 <div id="authSignedInView" hidden class="auth-signedin-box">
 <h2>Account</h2>
 <p>Signed in as</p>
 <p><strong id="authUserEmail"></strong></p>
 <div id="acctPlanBox" class="acct-plan-box"></div>
 <button type="button" class="btn ghost" id="authChangePasswordBtn" style="margin-bottom:10px;">Change password</button>
 <button type="button" class="btn ghost" id="authSignOutBtn">Log out</button>
 <p class="auth-msg" id="authSignOutMsg"></p>
 </div>
 </div>
</div>
</template>
<script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2.116.0"></script>
<script>
// The real, complete auth system extracted verbatim from the country
// pages (sign in, sign up, forgot/reset password, sign out, session
// sync) -- not a second, separately-written copy. Only the unrelated
// download-gating code that happened to share the same enclosing
// function on the source page is left out, since nothing on this page
// needs it.
(function(){
  var SUPABASE_URL = "https://skluvrxnuibkordzgtmu.supabase.co";
  var SUPABASE_KEY = "sb_publishable_p6_GqrC8qcNC6KwPE46hkw_qdWQTuyT";
  var sb = supabase.createClient(SUPABASE_URL, SUPABASE_KEY);
  // Exposed globally so the Save & Share code in the later <script>
  // block (a separate IIFE, not sharing this function's local `sb`) can
  // reach the same client rather than creating a second connection.
  window.sb = sb;
  // v2.0.23: the login modal ships inert in <template id="authModalTpl"> so its text is not page content; add it at the end of <body> before any modal element is looked up.
  (function(){ var t = document.getElementById("authModalTpl"); if (t && !document.getElementById("authModal")) { document.body.appendChild(t.content.cloneNode(true)); t.parentNode.removeChild(t); } })();
  var authBtn = document.getElementById("authBtn");
  var authModal = document.getElementById("authModal");
  var authModalBackdrop = document.getElementById("authModalBackdrop");
  var authModalClose = document.getElementById("authModalClose");
  var authForm = document.getElementById("authForm");
  var authEmail = document.getElementById("authEmail");
  var authPassword = document.getElementById("authPassword");
  var authSubmitBtn = document.getElementById("authSubmitBtn");
  var authMsg = document.getElementById("authMsg");
  var authToggleRow = document.getElementById("authToggleRow");
  var authLoginCta = document.getElementById("authLoginCta");
  document.getElementById("authLoginShine").addEventListener("click", function(){ setMode("login"); });
  var authModalTitle = document.getElementById("authModalTitle");
  var authModalSub = document.getElementById("authModalSub");
  var authFormView = document.getElementById("authFormView");
  var authSignedInView = document.getElementById("authSignedInView");
  var authUserEmail = document.getElementById("authUserEmail");
  var authSignOutBtn = document.getElementById("authSignOutBtn");
  var authSignOutMsg = document.getElementById("authSignOutMsg");
  var authForgotBtn = document.getElementById("authForgotBtn");
  var authForgotView = document.getElementById("authForgotView");
  var authForgotForm = document.getElementById("authForgotForm");
  var authForgotEmail = document.getElementById("authForgotEmail");
  var authForgotSubmitBtn = document.getElementById("authForgotSubmitBtn");
  var authForgotMsg = document.getElementById("authForgotMsg");
  var authBackToLoginBtn = document.getElementById("authBackToLoginBtn");
  var authResetView = document.getElementById("authResetView");
  var authResetForm = document.getElementById("authResetForm");
  var authNewPassword = document.getElementById("authNewPassword");
  var authResetSubmitBtn = document.getElementById("authResetSubmitBtn");
  var authResetMsg = document.getElementById("authResetMsg");
  var authChangePasswordBtn = document.getElementById("authChangePasswordBtn");
  var mode = "login";
  function showMsg(el, text, kind){
    el.textContent = text;
    el.className = "auth-msg show " + kind;
  }
  // Every auth call runs through authCall so the button always comes back,
  // whether the request succeeds, returns an error, rejects, or never
  // answers. Connection problems get one plain message instead of the
  // library's own wording.
  var AUTH_NETWORK_MSG = "We couldn't reach the server. Check your connection and try again.";
  var AUTH_TIMEOUT_MS = 15000;
  function isConnectionError(err){
    return !!err && (err.name === "AuthRetryableFetchError" || err.status === 0 || err.status >= 500);
  }
  function authCall(btn, msgEl, run, onResult){
    var settled = false, timedOut = false;
    btn.disabled = true;
    clearMsg(msgEl);
    function finish(){ settled = true; clearTimeout(timer); btn.disabled = false; }
    var timer = setTimeout(function(){
      if(settled) return;
      timedOut = true;
      btn.disabled = false;
      showMsg(msgEl, AUTH_NETWORK_MSG, "error");
    }, AUTH_TIMEOUT_MS);
    var p;
    try { p = Promise.resolve(run()); } catch(err) { p = Promise.reject(err); }
    p.then(function(res){
      if(settled) return;
      res = res || {};
      if(timedOut && res.error) { finish(); return; }
      finish();
      if(res.error && isConnectionError(res.error)){ showMsg(msgEl, AUTH_NETWORK_MSG, "error"); return; }
      if(timedOut) clearMsg(msgEl);
      onResult(res);
    }, function(){
      if(settled) return;
      finish();
      showMsg(msgEl, AUTH_NETWORK_MSG, "error");
    });
  }
  function clearMsg(el){
    el.className = "auth-msg";
    el.textContent = "";
  }
  function hideAllViews(){
    authFormView.hidden = true;
    authForgotView.hidden = true;
    authResetView.hidden = true;
    authSignedInView.hidden = true;
  }
  function wireToggleBtn(label, nextMode){
    var btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = label;
    btn.addEventListener("click", function(){ setMode(nextMode); });
    return btn;
  }
  function setMode(newMode){
    mode = newMode;
    var authTermsRow = document.getElementById("authTermsRow"); if(authTermsRow) authTermsRow.hidden = (mode === "login");
    clearMsg(authMsg);
    authForm.reset();
    if(mode === "login"){
      authModalTitle.textContent = "Log in";
      authModalSub.textContent = "Welcome back.";
      authSubmitBtn.textContent = "Log in";
      authToggleRow.textContent = "Don't have an account? ";
      authToggleRow.appendChild(wireToggleBtn("Sign up", "signup"));
      authToggleRow.hidden = false; authLoginCta.hidden = true;
    } else {
      authModalTitle.textContent = "Sign up";
      authModalSub.textContent = "Free, for now, this may change in future.";
      authSubmitBtn.textContent = "Sign up";
      authToggleRow.textContent = "Already have an account? ";
      authToggleRow.appendChild(wireToggleBtn("Log in", "login"));
      authToggleRow.hidden = true; authLoginCta.hidden = false;
    }
  }
  function showLoginView(){
    hideAllViews();
    authFormView.hidden = false;
    setMode("login");
  }
  function showForgotView(){
    hideAllViews();
    authForgotView.hidden = false;
    clearMsg(authForgotMsg);
    authForgotForm.reset();
  }
  function showResetView(){
    hideAllViews();
    authResetView.hidden = false;
    clearMsg(authResetMsg);
    authResetForm.reset();
  }
  function showSignedInView(session){
    hideAllViews();
    authSignedInView.hidden = false;
    authUserEmail.textContent = session.user.email;
  }
  function openAuthModal(){
    authModal.hidden = false;
    document.body.style.overflow = "hidden";
    // Was unconditionally showing the login form, even for an
    // already-logged-in account -- every "locked, click to unlock"
    // button (buy credits, upgrade to Pro) calls this, and for someone
    // already signed in that meant clicking "buy credits" appeared to
    // demand a login instead of showing the account panel where credits
    // actually get bought. Check the real session first, same as the
    // top-right account button's own handler already correctly does.
    sb.auth.getSession().then(function(res){
      var session = res.data.session;
      if(session){
        showSignedInView(session);
      } else {
        showLoginView();
      }
    });
  }
  function closeAuthModal(){
    authModal.hidden = true;
    document.body.style.overflow = "";
  }
  function updateAuthUI(session){
    if(session && session.user){
      var em = session.user.email || "";
      var c0 = Array.from(em)[0] || "", up = c0.toUpperCase(), ln;
      try { var bs = String.fromCharCode(92); ln = new RegExp("^[" + bs + "p{L}" + bs + "p{N}]$", "u"); } catch(e){ ln = /^[A-Za-z0-9]$/; }
      var ini = ln.test(c0) ? (up.length === 1 ? up : c0) : "?";
      authBtn.innerHTML = '<span class="acct-i" aria-hidden="true">' + ini + '</span>Account';
      authBtn.title = "Signed in as " + em;
      authBtn.setAttribute("aria-label", "Account, signed in as " + em);
      authBtn.classList.add("signed-in");
    } else {
      authBtn.textContent = "Sign Up";
      authBtn.removeAttribute("title");
      authBtn.removeAttribute("aria-label");
      authBtn.classList.remove("signed-in");
    }
    if(window.EATLAS_DOWNLOAD) window.EATLAS_DOWNLOAD.setAuthState(!!(session && session.user));
    if(window.EATLAS_PREFS) window.EATLAS_PREFS.setAuthState(!!(session && session.user), session && session.user ? session.user.id : null);
  }
  authBtn.addEventListener("click", function(){
    sb.auth.getSession().then(function(res){
      var session = res.data.session;
      authModal.hidden = false;
      document.body.style.overflow = "hidden";
      if(session){
        showSignedInView(session);
      } else {
        showLoginView();
        setMode("signup");
      }
    });
  });
  authModalClose.addEventListener("click", closeAuthModal);
  authModalBackdrop.addEventListener("click", closeAuthModal);
  document.addEventListener("keydown", function(e){ if(e.key === "Escape" && !authModal.hidden) closeAuthModal(); });
  authForm.addEventListener("submit", function(e){
    e.preventDefault();
    var email = authEmail.value.trim();
    var password = authPassword.value;
    if(mode === "signup"){
      authCall(authSubmitBtn, authMsg, function(){ return sb.auth.signUp({ email: email, password: password }); }, function(res){
        // v1.9.98: an email that already has an account comes back either as an "already registered" error
        // or (with email confirmation on) as a user with no identities. Switch to Log in, keep what they typed.
        var existing = (res.error && /already (registered|exists)/i.test(res.error.message || "")) ||
          (!res.error && res.data && res.data.user && Array.isArray(res.data.user.identities) && res.data.user.identities.length === 0);
        if(existing){
          setMode("login"); authEmail.value = email; authPassword.value = password;
          showMsg(authMsg, "You already have an account with this email. Press Log in to continue, or use Forgot password.", "success");
        } else if(res.error){
          showMsg(authMsg, res.error.message, "error");
        } else if(res.data.user && !res.data.session){
          showMsg(authMsg, "Check your email to confirm your account before logging in.", "success");
          authForm.reset();
        } else {
          showMsg(authMsg, "Account created.", "success");
        }
      });
    } else {
      authCall(authSubmitBtn, authMsg, function(){ return sb.auth.signInWithPassword({ email: email, password: password }); }, function(res){
        if(res.error){
          showMsg(authMsg, res.error.message, "error");
        } else {
          closeAuthModal();
        }
      });
    }
  });
  // --- Forgot password ---
  authForgotBtn.addEventListener("click", showForgotView);
  authBackToLoginBtn.addEventListener("click", showLoginView);
  authForgotForm.addEventListener("submit", function(e){
    e.preventDefault();
    var email = authForgotEmail.value.trim();
    authCall(authForgotSubmitBtn, authForgotMsg, function(){ return sb.auth.resetPasswordForEmail(email); }, function(res){
      if(res.error){
        showMsg(authForgotMsg, res.error.message, "error");
      } else {
        showMsg(authForgotMsg, "Check your email for a password reset link.", "success");
        authForgotForm.reset();
      }
    });
  });
  // --- Set / change password ---
  // The same form and handler serve two different entry points: someone
  // who clicked a "forgot password" reset link (Supabase creates a
  // temporary session just for this) and someone who's already properly
  // logged in and wants to change their password from the account view.
  // Either way, updateUser() is exactly the same call.
  authResetForm.addEventListener("submit", function(e){
    e.preventDefault();
    var password = authNewPassword.value;
    authCall(authResetSubmitBtn, authResetMsg, function(){ return sb.auth.updateUser({ password: password }); }, function(res){
      if(res.error){
        showMsg(authResetMsg, res.error.message, "error");
      } else {
        showMsg(authResetMsg, "Password updated.", "success");
        authResetForm.reset();
      }
    });
  });
  authChangePasswordBtn.addEventListener("click", showResetView);
  authSignOutBtn.addEventListener("click", function(){
    authCall(authSignOutBtn, authSignOutMsg, function(){ return sb.auth.signOut(); }, function(res){
      if(res.error){
        showMsg(authSignOutMsg, res.error.message, "error");
      } else {
        closeAuthModal();
      }
    });
  });
  sb.auth.onAuthStateChange(function(event, session){
    updateAuthUI(session);
    if(event === "PASSWORD_RECOVERY"){
      // Someone landed here via a password-reset email link -- open
      // straight into the "set a new password" view rather than
      // leaving them to notice they're now (temporarily) signed in
      // and have to hunt for how to actually finish resetting it.
      authModal.hidden = false;
      document.body.style.overflow = "hidden";
      showResetView();
    }
  });
  sb.auth.getSession().then(function(res){
    updateAuthUI(res.data.session);
    // v1.9.110: record when a signed-in user last used the site (the server writes at most hourly).
    if(res.data.session){ sb.rpc("touch_last_seen").then(function(){}, function(){}); }
  });
})();
</script>
"""

FOOTER_HTML = """<footer>
 Data from official national and international statistics sources. Series codes are shown with each metric;
 figures are the latest published observations and are subject to revision.
 Ideas or corrections are welcome.
 <div class="lnk-row"><a class="rk-btn sm" href="../contact">Get in touch</a><a class="rk-btn sm" href="../privacy">Privacy</a><a class="rk-btn sm" href="../terms">Terms</a></div>
</footer>
"""

def flag_emoji(alpha2):
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in alpha2.upper())

def header_for(slug):
    """Marks the current country's own link active in the real nav's
    country mega-menu, matching how every real country page marks
    itself, without needing 32 separate copies of the nav markup."""
    return HEADER_HTML_BASE.replace(f'href="../{slug}"', f'href="../{slug}" class="active"', 1)

def esc(s):
    return htmllib.escape(str(s), quote=True)



# ---------------------------------------------------------------------------
# Page building
# ---------------------------------------------------------------------------
ARROW_SVG = ('<svg viewBox="0 0 20 20" fill="none" aria-hidden="true"><path d="M4 10h11m-4.5-4.5L15 10l-4.5 4.5" '
             'stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>')

_BLOCK_CACHE = {}
def country_blocks(cslug):
    """Download data + Customise & export, taken verbatim from the country's
    own page at build time, so the indicator page runs exactly the code the
    country page runs (and follows any change to it on the next build).
    Returns (auth_script, customise_modal_html, customise_script)."""
    if cslug in _BLOCK_CACHE:
        return _BLOCK_CACHE[cslug]
    src = open(os.path.join(ROOT, f"{cslug}.html"), encoding="utf-8").read()
    auth = re.search(r"<script>\s*\(function\(\)\{\s*var SUPABASE_URL.*?</script>", src, re.S)
    modal = re.search(r'<div class="chart-modal" id="customizeModal" hidden>.*?(?=<script>\s*\(function\(\)\{\s*"use strict";\s*var G = \{ W:820)', src, re.S)
    cz = re.search(r'<script>\s*\(function\(\)\{\s*"use strict";\s*var G = \{ W:820.*?</script>', src, re.S)
    if not (auth and modal and cz):
        raise SystemExit(f"{cslug}.html: could not find the download/customise blocks to reuse")
    fix = lambda t: t.replace('href="contact"', 'href="../contact"').replace("href=\\\"contact\\\"", "href=\\\"../contact\\\"")
    out = (fix(auth.group(0)), fix(modal.group(0)), fix(cz.group(0)))
    _BLOCK_CACHE[cslug] = out
    return out

TRIMMED_AUTH_RE = re.compile(r"<script>\s*// The real, complete auth system extracted verbatim.*?</script>", re.S)

def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"

def head_html(title, desc, canonical, og_image, jsonld, extra_css=""):
    og = f'<meta property="og:image" content="{og_image}">\n<meta name="twitter:image" content="{og_image}">\n' if og_image else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canonical}">
<meta property="og:type" content="website">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
{og}<link rel="icon" type="image/png" sizes="32x32" href="../favicon-32.png">
<link rel="apple-touch-icon" href="../apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;600;700&display=swap">
<link href="https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;600;700&display=swap" rel="stylesheet" media="print" onload="this.media='all'">
<noscript><link href="https://fonts.googleapis.com/css2?family=Nunito+Sans:wght@400;600;700&display=swap" rel="stylesheet"></noscript>
<link rel="stylesheet" href="../style.css?v=69">
<link rel="stylesheet" href="../mobile.css?v=57">
<link rel="stylesheet" href="../indicator.css?v={KIT_VERSION}">
<script type="application/ld+json">
{jsonld}
</script>
</head>
<body>
"""

CONSENT_HTML = """<div id="cookieBanner" role="region" aria-label="Cookie consent">
 <div class="cookie-inner">
 <div>
 <p class="cookie-text"><strong>Cookies</strong><br>We use cookies to understand how the site is used.</p>
 </div>
 <div class="cookie-actions">
 <button type="button" class="btn ghost" id="cookieReject">Reject</button>
 <button type="button" class="btn" id="cookieAccept">Accept</button>
 <a class="btn ghost" href="../privacy">Privacy</a>
 </div>
 </div>
</div>"""

def page_tail(extra_js="", extra_html=""):
    return f"""<div class="ind-footwrap">{FOOTER_HTML}</div>
{extra_html}
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<script src="../indicator-kit.js?v={KIT_VERSION}"></script>
{extra_js}
<script src="../mobile.js?v=55"></script>
{CONSENT_HTML}
<script src="../consent.js?v=1" defer></script>
</body>
</html>
"""

LIGHTS_KEY = ('<p class="lightskey"><span><span class="led green" aria-hidden="true"></span>'
              'Up to date</span><span><span class="led orange" aria-hidden="true"></span>'
              'Awaiting update</span></p>')

def glow_cta(href, title, sub, compact=False):
    return (f'<a class="glow-cta{" compact" if compact else ""}" href="{href}">'
            f'<span class="glow-inner"><span class="glow-text"><span class="glow-title">{esc(title)}</span>'
            f'<span class="glow-sub">{esc(sub)}</span></span>'
            f'<span class="glow-go">{ARROW_SVG}</span></span></a>')

def rank_grid(meta, current_slug=None, country=None, rank_info=None, prefix="../rankings/"):
    items = []
    for rm in meta:
        cur = rm["slug"] == current_slug
        pos = (rank_info or {}).get(rm["slug"], {}).get(country) if country else None
        sub = f"{esc(country)} is {ordinal(pos)} of {rm['count']}" if (cur and pos) else f"{rm['count']} countries"
        item = (f'<a class="{"current" if cur else ""}" href="{prefix}{rm["slug"]}"{' aria-current="page"' if cur and not country else ""}>'
                f'<span>{esc(rm["title"])}<span class="n">{sub}</span></span>{ARROW_SVG}</a>')
        (items.insert(0, item) if cur and country else items.append(item))
    return '<div class="cmp-rankgrid">' + "".join(items) + "</div>"

def first_sentence(text):
    m = re.match(r"(.+?[.!?])(\s|$)", text or "")
    return m.group(1) if m else (text or "")

def sparkline_svg(pts):
    vals = [p[1] for p in pts]
    if len(vals) < 2:
        return ""
    lo, hi = min(vals), max(vals)
    span = (hi - lo) or 1
    W, H, pad = 96, 28, 3
    step = (W - 2 * pad) / (len(vals) - 1)
    xy = [(pad + i * step, pad + (H - 2 * pad) * (1 - (v - lo) / span)) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in xy)
    lx, ly = xy[-1]
    return (f'<svg viewBox="0 0 {W} {H}" aria-hidden="true"><polyline class="rk-spark" points="{line}"/>'
            f'<circle class="rk-spark-dot" cx="{lx:.1f}" cy="{ly:.1f}" r="2.4"/></svg>')

def trailing_years(pts, years=5):
    end = period_end_date(pts[-1][0])
    cut = date(end.year - years, end.month, min(end.day, 28))
    f = [p for p in pts if period_end_date(p[0]) > cut]
    return f if len(f) >= 2 else pts[-2:]

FREQ_WORD = {"days": "Daily", "months": "Monthly", "quarters": "Quarterly", "years": "Annual"}


def quarter_window_label(period, freq, raw):
    """'Q3 2025 to Q2 2026' for a rolling four-quarter figure, so a GDP
    total is never mistaken for a calendar year that hasn't ended."""
    m = re.match(r"^(\d{4})-Q([1-4])$", period)
    if raw or freq != "quarters" or not m:
        return None
    y, q = int(m.group(1)), int(m.group(2))
    sy, sq = (y - 1, q + 1) if q < 4 else (y, 1)
    return f"{fmt_period_label(f'{sy}-Q{sq}')} to {fmt_period_label(period)}"


def dataset_description(country, label, description, pts):
    """v2.0.24: Google requires a Dataset description of 50 to 5,000 characters. Short metric
    descriptions (e.g. the trade ones, about 30 characters) get the country, the indicator and the
    span of the history around them; long ones are cut at a sentence end."""
    d = (description or "").strip()
    if len(d) < 50:
        d = f"{country} {label}. {d} Full published history from {fmt_period_label(pts[0][0])}.".replace(". .", ".").replace("  ", " ")
    if len(d) > 5000:
        d = d[:4990].rsplit(". ", 1)[0] + "."
    return d


def build_country_catalogue(country, data, sources):
    """Every indicator page this country gets, in registry order."""
    series = data.get("series", {})
    out = []
    for m in METRICS:
        r = resolve(country, series, sources, m)
        if not r:
            continue
        key, s, pts = r
        unit = s.get("unit", "")
        out.append(dict(m=m, key=key, s=s, pts=pts, unit=unit,
                        title=metric_title(m, country, key, unit),
                        up=metric_up(m, country, unit)))
    return out


def _year_total_gdp(series, country, year):
    """A year's GDP from its published observations: the annual figure, the
    sum of its four quarters, or (US, Japan, published at an annual rate)
    their average. None unless every period of the year is published."""
    freq = series.get("freq", "")
    pts = {p[0]: p[1] for p in clean_points(series)}
    if freq == "years":
        return pts.get(str(year))
    qs = [pts.get(f"{year}-Q{q}") for q in (1, 2, 3, 4)]
    if any(v is None for v in qs):
        return None
    return sum(qs) / 4 if country in GDP_RAW_COUNTRIES else sum(qs)


def _prev_quarter(p):
    y, q = int(p[:4]), int(p[-1])
    return f"{y - 1}-Q4" if q == 1 else f"{y}-Q{q - 1}"


def _real_qoq_row(country, info, Y, target=None):
    """Ranking row for quarter-on-quarter real GDP growth in `target` (default Y-Q4), or a
    string saying why the country is not ranked ("" = say nothing)."""
    rs = info["data"].get("series", {}).get("gdp_real")
    if not rs:
        return "no real GDP series to compute growth from" if info["by_slug"].get("gdp-growth-rate") else ""
    freq = rs.get("freq", "")
    # v1.9.131: where the country publishes q/q SA growth itself, rank that figure, the same one its
    # GDP Growth Rate page shows (PH, NZ were recomputed from levels and differed by 0.1)
    _gs = info["data"].get("series", {}).get("gdp_growth") or {}
    _pub_ok = (_gs.get("freq") == "quarters" and "QoQ" in _gs.get("label", "") and "annualis" not in _gs.get("label", "").lower()
               and adjustment_of(f"{_gs.get('label', '')} {info['sources'].get('gdp_growth', {}).get('source', '')}", "gdp_growth", "quarters") == "Seasonally adjusted")
    if freq != "quarters" or (_pub_ok and (target or f"{Y}-Q4") in {p for p, _ in clean_points(_gs)}):
        # Same measure published directly: a seasonally adjusted,
        # quarter-on-quarter growth rate (not annualised, not year on year).
        gs = info["data"].get("series", {}).get("gdp_growth") or {}
        glab = gs.get("label", "")
        gsrc = info["sources"].get("gdp_growth", {}).get("source", "")
        if (gs.get("freq") == "quarters" and "QoQ" in glab and "annualis" not in glab.lower()
                and adjustment_of(f"{glab} {gsrc}", "gdp_growth", "quarters") == "Seasonally adjusted"):
            g = {p: v for p, v in clean_points(gs)}
            target = target or f"{Y}-Q4"
            TY = int(target[:4])
            if target not in g:
                return f"no {fmt_period_label(target)} figure yet, latest is {fmt_period_label(max(g))}"
            prev_p = _prev_quarter(target)
            val, prev = g[target], g.get(prev_p)
            src_pub, src_series = short_source(gsrc)
            dlt = rounded_delta(val - prev, "%", "gdp_growth") if prev is not None else None
            return dict(country=country, freq="quarters", key="gdp_growth", unit="%", src_pub=src_pub, src_series=src_series,
                        latest_period=max(g), value=val, value_str=fmt_num(val, "%", "gdp_growth", country, "cell"),
                        change=dlt if dlt is not None else 0.0,
                        change_str=(fmt_num(dlt, "%", "gdp_growth", country, "delta") if dlt and abs(dlt) > 1e-9 else ("No change" if dlt is not None else "n/a")),
                        period=target, prev_period=prev_p,
                        spark=[(p, v) for p, v in sorted(g.items()) if p <= target and int(p[:4]) > TY - 5])
        if freq == "quarters":
            pass   # published series lacked the target quarter: fall through to computing from levels
        else:
            how = {"years": "annually", "months": "monthly"}.get(freq, freq)
            return f"real GDP is published {how}, not quarterly"
    src = info["sources"].get("gdp_real", {}).get("source", "")
    if adjustment_of(f"{rs.get('label', '')} {src}", "gdp_real", freq) != "Seasonally adjusted":
        return "real GDP is not seasonally adjusted, so quarter-on-quarter growth would mostly reflect the seasons"
    d = {p: v for p, v in clean_points(rs)}

    def qg(p):
        q = _prev_quarter(p)
        return (d[p] / d[q] - 1) * 100 if p in d and q in d and d[q] else None
    target = target or f"{Y}-Q4"
    TY = int(target[:4])
    val = qg(target)
    if val is None:
        latest = max(d) if d else None
        return f"no {fmt_period_label(target)} figure yet" + (f", latest is {fmt_period_label(latest)}" if latest else "")
    prev_p = _prev_quarter(target)
    prev = qg(prev_p)
    spark = [(p, round(qg(p), 2)) for p in sorted(d) if p <= target and int(p[:4]) > TY - 5 and qg(p) is not None]
    src_pub, src_series = short_source(src)
    val = round(val, 2)
    dlt = rounded_delta(val - prev, "%", "gdp_growth") if prev is not None else None
    return dict(country=country, freq="quarters", key="gdp_growth", unit="%", src_pub=src_pub, src_series=src_series,
                latest_period=max(d), value=val, value_str=fmt_num(val, "%", "gdp_growth", country, "cell"),
                change=dlt if dlt is not None else 0.0,
                change_str=(fmt_num(dlt, "%", "gdp_growth", country, "delta") if dlt and abs(dlt) > 1e-9 else ("No change" if dlt is not None else "n/a")),
                period=target, spark=spark, prev_period=prev_p)


GROWTH_COVERAGE = 0.75   # share of eligible countries that must have published a quarter before it is ranked


def growth_target_quarter(catalogue_by_country, Y):
    """v1.9.5: the newest quarter that at least GROWTH_COVERAGE of the countries
    with a usable growth series have published, so the growth ranking is as
    recent as it can be while every row still covers the same quarter.
    Falls back to Y-Q4 (the old rule) if no quarter qualifies."""
    today = date.today()
    q, y = (today.month - 1) // 3 + 1, today.year
    cands = []
    for _ in range(8):
        cands.append(f"{y}-Q{q}")
        q, y = (q - 1, y) if q > 1 else (4, y - 1)
    have = {c: {t for t in cands if isinstance(_real_qoq_row(c, info, Y, t), dict)}
            for c, info in catalogue_by_country.items()}
    eligible = sum(1 for v in have.values() if v)
    for t in cands:
        if eligible and sum(1 for v in have.values() if t in v) >= GROWTH_COVERAGE * eligible:
            return t
    return f"{Y}-Q4"


def rank_rows(ranking, catalogue_by_country):
    """Rows for one ranking: (ranked rows sorted high to low, unranked notes)."""
    m = METRIC_BY_SLUG[ranking["metric"]]
    rows, unranked = [], []
    Y = flow_year()
    gq = growth_target_quarter(catalogue_by_country, Y) if ranking.get("common_quarter") else None
    for country, info in catalogue_by_country.items():
        entry = info["by_slug"].get(m["slug"])
        if ranking.get("from_real"):
            # One definition for every row: quarter-on-quarter growth of
            # seasonally adjusted quarterly real GDP, as Compare computes
            # growth from gdp_real. Each country's own gdp_growth series
            # mixes measures (QoQ, QoQ annualised, YoY, annual), so it is
            # not used here.
            row = _real_qoq_row(country, info, Y, gq)
            if isinstance(row, str):
                if row:
                    unranked.append((country, row))
            else:
                rows.append(row)
            continue
        if ranking.get("fx_change") and not entry:
            if country in FX_EURO_MEMBERS:
                unranked.append((country, "uses the euro, ranked once as the Eurozone"))
            elif country == "US":
                unranked.append((country, "the US dollar is the reference currency"))
            continue
        if not entry:
            continue
        s, pts, unit, key = entry["s"], entry["pts"], entry["unit"], entry["key"]
        freq = s.get("freq", "")
        src_pub, src_series = short_source(info["sources"].get(key, {}).get("source", ""))
        # Freshness follows the series' newest release, not the (fixed)
        # reference year a flow ranking shows.
        base = dict(country=country, freq=freq, key=key, unit=unit, src_pub=src_pub, src_series=src_series,
                    latest_period=pts[-1][0])
        if ranking.get("freqs") and freq not in ranking["freqs"]:
            want = FREQ_WORD.get(ranking["freqs"][0], "").lower()
            unranked.append((country, f"published {FREQ_WORD.get(freq, freq).lower()}, not {want}"))
            continue
        if ranking.get("units") and not any(u in unit for u in ranking["units"]):
            unranked.append((country, "published in currency, not as a share of GDP"))
            continue

        if ranking.get("fx_change"):
            # From the block exactly as published (not the inverted page
            # series): the same arithmetic Compare's fxChangeSeries() runs.
            _fx = info["data"].get("fx_to_usd") or {}
            _raw = [(p, v) for p, v in annual_history(_fx.get("history")) if v]
            _rfreq = "years" if _raw and re.fullmatch(r"\d{4}", str(_raw[-1][0])) else "months"
            avgs = {y: fx_year_average(_raw, _rfreq, y) for y in range(Y - 6, Y + 1)}
            if avgs[Y] is None or avgs[Y - 1] is None:
                unranked.append((country, f"no complete {Y} average yet"))
                continue
            strong_up = _fx.get("direction") == "multiply"
            chg = {y: fx_value_change(avgs[y], avgs[y - 1], strong_up)
                   for y in range(Y - 5, Y + 1) if avgs[y] is not None and avgs[y - 1] is not None}
            val = chg[Y]
            prev = chg.get(Y - 1)
            d = round(val - prev, 1) if prev is not None else None
            rows.append(dict(base, unit="%", value=val, value_str=fmt_num(val, "%", "", country, "cell"),
                             change=d if d is not None else 0.0,
                             change_str=(fmt_num(d, "%", "", country, "delta") if d else ("No change" if d == 0 else "n/a")),
                             period=str(Y), prev_period=str(Y - 1), spark=sorted(chg.items())))
            continue

        if ranking.get("usd"):
            if not info["data"].get("fx_to_usd") and not gdp_in_usd(country, info["data"]):   # v2.1.5: Cuba
                unranked.append((country, "no single exchange rate to convert to US dollars"))
                continue
            val = _year_total_gdp(s, country, Y)
            prior = _year_total_gdp(s, country, Y - 1)
            if val is None:
                unranked.append((country, f"{Y} not yet complete"))
                continue
            fx = info["data"].get("fx_to_usd")
            if gdp_in_usd(country, info["data"]):
                usd = val
            elif fx:
                usd = to_usd_value(val, str(Y), fx)
            else:
                usd = None
            if usd is None:
                unranked.append((country, "no exchange rate to convert to US dollars"))
                continue
            chg = (val / prior - 1) * 100 if prior else None
            yearly = [(str(y), _year_total_gdp(s, country, y)) for y in range(Y - 5, Y + 1)]
            spark = [p for p in yearly if p[1] is not None]
            rows.append(dict(base, value=usd * scale_of(unit) / 1e9,
                             value_str=fmt_num(usd, usd_unit(unit), key, country, "cell", True),
                             change=chg, change_str=(fmt_num(chg, "%", "", "", "delta").replace("pp", "%") if chg is not None else "n/a"),
                             period=str(Y), spark=spark))
            continue

        if ranking.get("flow"):
            target = f"{Y}-Q4" if freq == "quarters" else str(Y)
            idx = next((i for i, p in enumerate(pts) if p[0] == target), None)
            if idx is None or idx == 0:
                latest = fmt_period_label(pts[-1][0])
                unranked.append((country, f"no {fmt_period_label(target)} figure yet, latest is {latest}"))
                continue
            period, val = pts[idx]
            prev_p, prev = pts[idx - 1]
            spark = trailing_years(pts[:idx + 1], 5)
        else:
            period, val = pts[-1]
            prev_p, prev = pts[-2]
            if is_rolling3m(country, key) and freq == "months" and len(pts) >= 4:
                # v1.9.13: the ONS rates are rolling three-month averages, so the comparison is the previous
                # NON-overlapping three months (as on the indicator and country pages), not the overlapping
                # window one month earlier, and it is labelled as a range (see chg_title).
                prev_p, prev = pts[-4]
            spark = trailing_years(pts, 5)
        d = rounded_delta(val - prev, unit, key)
        rows.append(dict(base, value=val, value_str=fmt_num(val, unit, key, country, "cell"),
                         change=d, change_str=fmt_num(d, unit, key, country, "delta") if abs(d) > 1e-9 else "No change",
                         period=period, spark=spark, prev_period=prev_p))
    rows.sort(key=lambda r: -r["value"])
    return rows, unranked



# ---------------------------------------------------------------------------
# "In context" (v1.6.48): a few plain sentences worked out from the series
# itself, so each page says something no other page on the site says: the
# change on a year earlier, how unusual the latest reading is, the five-year
# range, the long-run average for rates and indices, and the country's place
# in the matching ranking. Every number comes from the points on the page.
# ---------------------------------------------------------------------------
THE_COUNTRIES = {"UK", "US", "Netherlands", "Eurozone", "United Arab Emirates", "Dominican Republic"}
PER_YEAR = {"months": 12, "quarters": 4, "years": 1}

def in_country(country):
    return ("the " if country in THE_COUNTRIES else "") + country

def _year_earlier_point(pts):
    lp = str(pts[-1][0])
    m = re.fullmatch(r"(\d{4})(.*)", lp)
    if not m:
        return None
    want = f"{int(m.group(1)) - 1}{m.group(2)}"
    for p, v in reversed(pts[:-1]):
        if str(p) == want:
            return p, v
        if str(p) < want:
            return None
    return None

def _change_words(a, b, unit, key, country):
    """'rose by +0.4pp' style, without a doubled sign."""
    if unit_kind(unit) == "fx":
        if not a:
            return None
        pc = (b - a) / a * 100
        if abs(round(pc, 1)) < 0.05:
            return "was unchanged"
        return ("rose" if pc > 0 else "fell") + " by " + _fixed(abs(pc), 1) + "%"
    d = rounded_delta(b - a, unit, key)
    if abs(d) < 1e-9:
        return "was unchanged"
    return ("rose" if d > 0 else "fell") + " by " + fmt_num(abs(d), unit, key, country, "delta").lstrip("+")

RANK_BTN_MARK = "\x00RANKBTN\x00"

def context_sentences(country, label, key, pts, unit, freq, rank=None):
    out = []
    if len(pts) < 3:
        return out
    lp, lv = pts[-1]
    val = lambda v: fmt_num(v, unit, key, country)
    per = fmt_rolling3m if (is_rolling3m(country, key) and freq == "months") else fmt_period_label
    where = in_country(country)
    ya = _year_earlier_point(pts) if freq in PER_YEAR and freq != "years" else (pts[-2] if freq == "years" else None)
    if ya:
        words = _change_words(ya[1], lv, unit, key, country)
        if words:
            span = "over the year to" if freq != "years" else "in"
            art = "" if label in ACRONYMS else "the "
            out.append(f"In {where}, {art}{label} {words} {span} {per(lp)}, from {val(ya[1])} in {per(ya[0])}.")
    prior = pts[:-1]
    hi = max(v for _, v in prior)
    lo = min(v for _, v in prior)
    if lv > hi:
        out.append(f"That is the highest reading in a record that starts in {per(pts[0][0])}.")
    elif lv < lo:
        out.append(f"That is the lowest reading in a record that starts in {per(pts[0][0])}.")
    else:
        gap = PER_YEAR.get(freq, 1) * 2
        up = lv >= pts[-2][1]
        for i in range(len(prior) - 1, -1, -1):
            p, v = prior[i]
            if (up and v > lv) or (not up and v < lv):
                if len(prior) - i > gap:
                    out.append(f"It is the {'highest' if up else 'lowest'} reading since {per(p)}.")
                break
    win = trailing_years(pts, 5)
    if len(win) >= 4 and win[0][0] != pts[0][0]:
        wl = min(win, key=lambda x: x[1]); wh = max(win, key=lambda x: x[1])
        if wl[1] != wh[1]:
            out.append(f"Over the past five years it has ranged from {val(wl[1])} in {per(wl[0])} to {val(wh[1])} in {per(wh[0])}.")
    if unit_kind(unit) in ("pct", "index") and len(pts) >= 20:
        avg = sum(v for _, v in pts) / len(pts)
        rel = "above" if lv > avg else "below"
        if abs(rounded_delta(lv - avg, unit, key)) >= 1e-9:
            out.append(f"Its average since {per(pts[0][0])} is {val(avg)}, and the latest reading is {rel} that.")
    if rank:
        pos, count, title, slug = rank
        out.append(f'{in_country(country)[0].upper() + in_country(country)[1:]} is {ordinal(pos)} of {count} countries in our {esc(title)} ranking.' + RANK_BTN_MARK + slug + "|" + title)
    return out


def render_indicator(country, info, entry, rank_info, all_rankings_meta, n_indicators):
    iso2, cslug, alpha2, region = COUNTRIES[country]
    m, key, s, pts, unit = entry["m"], entry["key"], entry["s"], entry["pts"], entry["unit"]
    title = entry["title"]
    sources = info["sources"]
    meta = sources.get(key, {})
    description = meta.get("description", "")
    source_text = meta.get("source", "")
    data_file = data_file_for(iso2)
    page_slug = f"{cslug}-{m['slug']}"
    canonical = f"{SITE_URL}/indicators/{page_slug}"
    freq = s.get("freq", "")

    latest_p, latest_v = pts[-1]
    prev_p, prev_v = pts[-2]
    roll = is_rolling3m(country, key) and freq == "months" and len(pts) >= 4
    if roll:
        prev_p, prev_v = pts[-4]
    plab = fmt_rolling3m if roll else fmt_period_label
    latest_str = fmt_num(latest_v, unit, key, country)
    d = rounded_delta(latest_v - prev_v, unit, key)
    flat = abs(d) < 1e-9
    ddir = "flat" if flat else ("good" if (d > 0) == entry["up"] else "bad")
    arrow = "\u25AC" if flat else ("\u25B2" if d > 0 else "\u25BC")
    dstr = "No change" if flat else fmt_num(d, unit, key, country, "delta")
    if unit_kind(unit) == "fx" and not flat and prev_v:
        # Exchange rates: the change as a %, the same way every tile shows it.
        pc = (latest_v - prev_v) / prev_v * 100
        dstr = ("\u2212" if pc < 0 else "+") + _fixed(abs(pc), 2) + "%"
    fresh = is_fresh(freshness_period(country, key, latest_p, freq), freq)
    led_title = f"Latest release: {plab(latest_p)}" if fresh else f"Awaiting next release. Last data: {plab(latest_p)}"
    updated = (info["data"].get("updated") or "")[:10]

    # Convert to USD$ / Adjust for inflation: GDP only, as on the country pages.
    toggles_html, real_pts, real_unit, fx, real_anchor = "", None, None, None, None
    if m["slug"] == "gdp":
        rr = resolve(country, info["data"]["series"], sources, METRIC_BY_SLUG["real-gdp"])
        if rr:
            real_pts, real_unit = rr[2], rr[1].get("unit", "")
            real_anchor = rr[1].get("usd_anchor")   # v1.9.138: constant anchor-year prices for US$
        if not gdp_in_usd(country, info["data"]):
            fx = info["data"].get("fx_to_usd")
            # v2.0.25: the freshness stamp is not used on the page and changed on every run, rewriting all 61
            # GDP pages (and dating them as changed in the sitemap) when nothing a reader sees had moved.
            if fx:
                fx = {k: v for k, v in fx.items() if k != "confirmed_at"}
        btns = []
        # v1.9.139: Convert to USD$ first, then Adjust for inflation, then Per capita (same order on every surface)
        if fx:
            btns.append('<button type="button" class="mtoggle" id="indToggleDollar" aria-pressed="false"><span class="mtoggle-switch" aria-hidden="true"></span>Convert to USD$</button>')
        if real_pts:
            btns.append('<button type="button" class="mtoggle" id="indToggleReal" aria-pressed="false"><span class="mtoggle-switch" aria-hidden="true"></span>Adjust for inflation</button>')
        if btns:
            toggles_html = '<div class="ind-toggles" aria-label="Display options">' + "".join(btns) + "</div>"

    # v1.9.123 Per capita: currency metrics only (percapita.js ELIGIBLE), where population exists.
    # Each period is divided by that year's population only; years without one are dropped and named.
    pc_pop = None
    if key in PC_ELIGIBLE and re.search(r"(tn|bn|m|k)$", re.sub(r"\s*\(.*\)\s*$", "", str(unit or ""))):
        pop = (info["data"].get("series", {}).get("population") or {}).get("points") or []
        pop = [[str(y), v] for y, v in pop if v]
        if pop:
            pc_pop = pop
            pc_btn = ('<button type="button" class="mtoggle" id="indTogglePc" aria-pressed="false">'
                      '<span class="mtoggle-switch" aria-hidden="true"></span>Per capita</button>')
            if toggles_html:
                toggles_html = toggles_html[:-len("</div>")] + pc_btn + "</div>"
            else:
                toggles_html = '<div class="ind-toggles" aria-label="Display options">' + pc_btn + "</div>"
            toggles_html += '<p class="ind-pc-note" id="indPcNote" style="margin:-6px 0 14px;font-size:13px;color:var(--ink2,#5A6167)" hidden></p>'

    # v2.0.19 Convert to PPP: the GDP family only (ppp.js), where merge_population.py wrote a checked
    # "ppp" series. Joined to Convert to USD$ as one pill; the two are never on together.
    ppp_pts, ppp_anchor = None, None
    ppp_s = info["data"].get("series", {}).get("ppp") or {}
    if key in PPP_ELIGIBLE and ppp_s.get("points"):
        ppp_pts = [[str(y), v] for y, v in ppp_s["points"] if v]
        ppp_anchor = (ppp_s.get("real_anchor") or {}).get("gdp_real") or None
        ppp_btn = ('<button type="button" class="mtoggle" id="indTogglePpp" aria-pressed="false">'
                   '<span class="mtoggle-switch" aria-hidden="true"></span>Convert to PPP</button>')
        dollar_btn_re = re.compile(r'(<button type="button" class="mtoggle" id="indToggleDollar".*?</button>)')
        if toggles_html and dollar_btn_re.search(toggles_html):
            toggles_html = dollar_btn_re.sub(lambda mm: '<span class="mtoggle-pair">' + mm.group(1) + ppp_btn + '</span>', toggles_html, count=1)
        elif toggles_html:
            toggles_html = toggles_html.replace('<div class="ind-toggles" aria-label="Display options">', '<div class="ind-toggles" aria-label="Display options">' + ppp_btn, 1)
        else:
            toggles_html = '<div class="ind-toggles" aria-label="Display options">' + ppp_btn + "</div>"
        toggles_html += '<p class="ind-pc-note" id="indPppNote" style="margin:-6px 0 14px;font-size:13px;color:var(--ink2,#5A6167)" hidden></p>'

    cfg = dict(key=key, country=country, unit=unit, freq=freq, upIsGood=entry["up"], chart=m["chart"],
               annualise=bool(m.get("ann")), gdpRaw=country in GDP_RAW_COUNTRIES, dataUrl=f"../{(info['data'].get('_bond_daily_file') if key == 'bond_yield_10y' and info['data'].get('_bond_daily_file') else data_file)}",
               points=pts, realPoints=real_pts, realUnit=real_unit, realKey=("gdp_real" if real_pts else None), realAnchor=real_anchor, fx=fx,
               population=pc_pop, ppp=ppp_pts, pppRealAnchor=ppp_anchor)
    # v1.9.131: raw quarters, so US$ converts each quarter at its own rate before the four-quarter sum
    if fx and m.get("ann") and country not in GDP_RAW_COUNTRIES:
        cfg["rawPoints"] = [[str(a), b] for a, b in (info["data"]["series"].get(key) or {}).get("points", []) if b is not None]

    # related tiles, grouped by category
    tiles, last_cat = [], None
    for e in info["catalogue"]:
        if e is entry:
            continue
        if e["m"]["cat"] != last_cat:
            last_cat = e["m"]["cat"]
            tiles.append(f'<div class="ind-cat">{esc(last_cat)}</div>')
        lp, lv = e["pts"][-1]
        tiles.append(f'<a href="{cslug}-{e["m"]["slug"]}"><span class="r-name">{esc(e["title"])}</span>'
                     f'<span class="r-val">{esc(fmt_num(lv, e["unit"], e["key"], country))}</span>'
                     f'<span class="r-per">{esc((fmt_rolling3m if is_rolling3m(country, e["key"]) else fmt_period_label)(lp))}</span></a>')
    related_html = "\n".join(tiles)

    this_rk = RANKING_BY_METRIC.get(m["slug"])
    rk_grid = rank_grid(all_rankings_meta, this_rk["slug"] if this_rk else None, country, rank_info)
    n_label = f"{n_indicators} live indicators" if n_indicators > 1 else "Live indicators"
    cta = glow_cta(f"../{cslug}", f"Explore the full {country} economy",
                   f"{n_label} on one dashboard, from growth and prices to jobs, trade and public finances. Updated automatically from official sources.")

    meta_label = lower_keep_acronyms(re.sub(r"\s*\([^)]*\)", "", title).strip())
    page_title = f"{country} {title}: {latest_str} ({plab(latest_p)}) | The Economic Atlas"
    meta_desc = f"{country} {meta_label} was {latest_str} in {plab(latest_p)}. {first_sentence(description)} Live chart and full history from {fmt_period_label(pts[0][0])}."
    if len(meta_desc) > 300:
        meta_desc = meta_desc[:297] + "..."
    jsonld = json.dumps({
        "@context": "https://schema.org", "@type": "Dataset",
        "name": f"{country} {title}", "description": dataset_description(country, meta_label, description, pts), "url": canonical,
        "temporalCoverage": f"{iso_period(pts[0][0])}/{iso_period(latest_p, end=True)}",
        "spatialCoverage": place(country),
        "creator": creator_for(source_text), "publisher": CREATOR, "license": LICENSE,
        "isAccessibleForFree": True,
        "distribution": {"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{SITE_URL}/{data_file}"},
        "variableMeasured": title,
    }, ensure_ascii=False, indent=2)
    og_image = f"{SITE_URL}/og/{page_slug}.png"

    auth_full, cz_modal, cz_script = country_blocks(cslug)
    # A rolling four-quarter GDP total is four published quarters added up,
    # not a forecast of an unfinished year; say which four.
    adj = adjustment_of(source_text, key, freq)
    src_pub, src_series = short_source(source_text)
    win = quarter_window_label(latest_p, freq, country in GDP_RAW_COUNTRIES) if m.get("ann") else None
    window_html = f'<p class="ind-when">Latest four quarters: <strong>{esc(win)}</strong></p>' if win else ""
    adj_html = f'<p class="ind-adj">{esc(adj)}</p>' if adj else ""
    # Source, series, frequency, unit, adjustment, latest observation and
    # revision status, in one place, so the question doesn't need asking.
    # Exchange rates and bond yields are market prices: nothing revises
    # them later, and there is no seasonal adjustment to report.
    market = unit_kind(unit) == "fx" or key.startswith("bond_")
    defs = [("Source", src_pub or source_text), ("Series", src_series or "See the citation below"),
            ("Frequency", FREQ_WORD.get(freq, "")), ("Unit", _clean_unit(unit) or "index"),
            ("Seasonal adjustment", adj or ("Not applicable: a market price" if market else "Not stated in the source citation")),
            ("Latest observation", plab(latest_p)),
            ("Revision status", "Market price, not revised" if market else "Latest published estimate, subject to revision")]
    defs_html = "".join(f'<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>' for k, v in defs)
    rk_ctx = None
    if this_rk:
        pos = (rank_info or {}).get(this_rk["slug"], {}).get(country)
        rm = next((r for r in all_rankings_meta if r["slug"] == this_rk["slug"]), None)
        if pos and rm:
            rk_ctx = (pos, rm["count"], rm["title"], rm["slug"])
    ctx = context_sentences(country, meta_label, key, pts, unit, freq, rk_ctx)
    ctx_items, ctx_btns = [], []
    for sentence in ctx:
        # v1.9.66: no links inside running text; the ranking gets its own button below the paragraphs
        if RANK_BTN_MARK in sentence:
            sentence, tail = sentence.split(RANK_BTN_MARK, 1)
            rslug, rtitle = tail.split("|", 1)
            ctx_btns.append(f'<a class="rk-btn" href="../rankings/{rslug}">Open the {esc(rtitle)} ranking</a>')
        ctx_items.append(esc(sentence))
    ctx_html = ("" if not ctx_items else
                f'<section class="ind-section" aria-labelledby="ctxHead">\n    <h2 id="ctxHead">{esc(country)} {esc(title)} in context</h2>\n'
                f'    <p class="ind-section-sub">Worked out from the published series shown above.</p>\n'
                + "".join(f"    <p class=\"ind-ctx\">{c}</p>\n" for c in ctx_items)
                + (f'    <div class="lnk-row">{"".join(ctx_btns)}</div>\n' if ctx_btns else "") + "  </section>")
    rest = description[len(first_sentence(description)):].strip()
    about_p = f"<p>{esc(rest)}</p>" if rest else ""
    html_out = head_html(page_title, meta_desc, canonical, og_image, jsonld)
    hdr = header_for(cslug)
    hdr, n_auth = TRIMMED_AUTH_RE.subn(lambda _m: auth_full, hdr)
    if n_auth != 1:
        raise SystemExit("header auth block not found for replacement")
    html_out += hdr
    html_out += f"""<main class="ind-wrap">
  <header class="ind-head">
    <h1>{esc(country)} {esc(title)}</h1>
    <p class="ind-lede">{esc(first_sentence(description))}</p>
  </header>
  <div class="ind-stat">
    <p class="ind-figure"><span class="led {'green' if fresh else 'orange'}" id="indLed" title="{esc(led_title)}" role="img" aria-label="{esc(led_title)}"></span><span id="indFigure">{esc(latest_str)}</span></p>
    <div class="ind-meta">
      <p class="ind-delta {ddir}" id="indDelta"><span aria-hidden="true">{arrow}</span> {esc(dstr)} <span class="ind-delta-vs">vs {esc(plab(prev_p))}</span></p>
      <p class="ind-when"><strong id="indPeriod">{esc(plab(latest_p))}</strong> &middot; {esc("Three-month average" if roll else FREQ_WORD.get(freq, '') + " data")}</p>
      {window_html}
      {adj_html}
    </div>
  </div>
  {LIGHTS_KEY}
  {cta}
  {toggles_html}
  <section class="panel ind-panel" aria-labelledby="chartTitle">
    <div class="ind-panelhead">
      <h2 id="chartTitle">{esc(title)}</h2>
      <div class="ind-ranges" role="group" aria-label="Time range">
        <button type="button" data-range="max" class="active" aria-pressed="true">Max</button><button type="button" data-range="10" aria-pressed="false">10Y</button><button type="button" data-range="5" aria-pressed="false">5Y</button><button type="button" data-range="1" aria-pressed="false">1Y</button>
      </div>
    </div>
    <p class="range" id="indRange">{esc(fmt_period_label(pts[0][0]))} to {esc(plab(latest_p))}</p>
    <div class="ind-chart"><canvas id="indChart" role="img" aria-label="{esc(country)} {esc(title)}, {esc(fmt_period_label(pts[0][0]))} to {esc(plab(latest_p))}"></canvas></div>
    <div class="lockedactions" id="indActions"></div>
    <p class="src">Source: {esc(source_text)}</p>
  </section>
  {ctx_html}
  <section class="ind-section" aria-labelledby="defHead">
    <h2 id="defHead">How this series is defined</h2>
    <p class="ind-section-sub">Everything you need to check the figure against the source.</p>
    <dl class="ind-defs">{defs_html}</dl>
  </section>
  <div class="ind-about">
    {about_p}
    <p class="ind-src">Data refreshed {esc(updated)}. Figures are the latest published observations and can be revised.</p>
  </div>
  <section class="ind-section" aria-labelledby="relHead">
    <h2 id="relHead">More {esc(country)} indicators</h2>
    <p class="ind-section-sub">Latest readings. Open any one for its full history.</p>
    <div class="ind-related">
{related_html}
    </div>
  </section>
  <section class="ind-section" aria-labelledby="rkHead">
    <h2 id="rkHead">Rankings</h2>
    <p class="ind-section-sub">See every country we track, side by side.</p>
    {rk_grid}
    <div class="ind-secondary">
      <a class="rk-btn" href="../compare">Compare countries over time</a>
      <a class="rk-btn" href="../embed/{page_slug}">Embed this chart</a>
    </div>
  </section>
</main>
"""
    cfg["title"] = f"{country} {title}"
    cfg["srcNote"] = source_text
    boot = f"<script>EATLAS_IND.initIndicator({json.dumps(cfg, ensure_ascii=False)});</script>"
    if pc_pop:
        boot = f'<script src="../percapita.js?v={PERCAPITA_VERSION}"></script>\n' + boot
    if ppp_pts:
        boot = f'<script src="../ppp.js?v={PPP_VERSION}"></script>\n' + boot
    html_out += page_tail(boot + "\n" + cz_script, cz_modal)
    return page_slug, html_out


def render_ranking(ranking, rows, unranked, all_rankings_meta, catalogue_by_country):
    m = METRIC_BY_SLUG[ranking["metric"]]
    canonical = f"{SITE_URL}/rankings/{ranking['slug']}"
    usd = ranking.get("usd")
    vals = [r["value"] for r in rows]
    hi, lo = (max(vals), min(vals)) if len(vals) > 1 else (None, None)
    bar_max = max(abs(v) for v in vals) if vals else 1

    body = []
    for i, r in enumerate(rows, 1):
        c = r["country"]
        cslug = COUNTRIES[c][1]
        cls = ""
        fresh = is_fresh(freshness_period(c, r.get("key"), r["latest_period"], r["freq"]), r["freq"])
        led = f'<span class="led {"green" if fresh else "orange"}" aria-hidden="true" style="width:7px;height:7px;margin-right:5px;vertical-align:1px"></span>'
        tag = FREQ_WORD.get(r["freq"], "")
        width = abs(r["value"]) / bar_max * 100 if bar_max else 0
        chg_title = f' title="Nominal change on a year earlier, in {esc(c)}\'s own currency"' if usd else (f' title="Change on {esc((fmt_rolling3m if is_rolling3m(r["country"], r.get("key")) and r.get("freq") == "months" else fmt_period_label)(r.get("prev_period", "")))}"' if r.get("prev_period") else "")
        chg_attr = "" if r["change"] is None else f"{r['change']:.6g}"
        body.append(
            f'<tr data-rank="{i}" data-country="{esc(c)}" data-value="{r["value"]:.6g}" data-change="{chg_attr}" data-period="{period_end_date(r["period"]).isoformat()}" data-source="{esc(r["src_pub"])}">'
            f'<td class="rank">{i}</td>'
            f'<td class="country"><a class="rk-cty" href="../indicators/{cslug}-{m["slug"]}">{esc(c)}</a><span class="rk-region">{esc(COUNTRIES[c][3])}</span></td>'
            f'<td class="num val{cls}">{esc(r["value_str"])}<span class="rk-bar"><span class="{"neg" if r["value"] < 0 else ""}" style="width:{width:.1f}%"></span></span></td>'
            f'<td class="num chg"{chg_title}>{esc(r["change_str"])}</td>'
            f'<td class="num">{led}{esc((fmt_rolling3m if is_rolling3m(r["country"], r.get("key")) and r.get("freq") == "months" else fmt_period_label)(r["period"]))}<span class="measuretag">{esc(tag)}</span></td>'
            f'<td class="trend">{sparkline_svg(r["spark"])}</td>'
            f'<td class="src">{esc(r["src_pub"])}<span class="src-series">{esc(r["src_series"])}</span></td>'
            f'</tr>')
    table = "\n".join(body)

    summary = ""
    if len(rows) >= 3:
        med = rows[len(rows) // 2]
        summary = (f'<div class="rk-summary">'
                   f'<div><span class="s-lab">Highest</span><span class="s-val">{esc(rows[0]["value_str"])}</span><span class="s-who">{esc(rows[0]["country"])}, {esc(fmt_period_label(rows[0]["period"]))}</span></div>'
                   f'<div><span class="s-lab">Middle of the {len(rows)}</span><span class="s-val">{esc(med["value_str"])}</span><span class="s-who">{esc(med["country"])}, {esc(fmt_period_label(med["period"]))}</span></div>'
                   f'<div><span class="s-lab">Lowest</span><span class="s-val">{esc(rows[-1]["value_str"])}</span><span class="s-who">{esc(rows[-1]["country"])}, {esc(fmt_period_label(rows[-1]["period"]))}</span></div>'
                   f'</div>')

    unranked_html = ""
    if unranked:
        parts = "; ".join(f"{esc(c)} ({esc(why)})" for c, why in sorted(unranked))
        tail = " Each still has its own country page." if ranking.get("fx_change") else " Each still has its own page."
        unranked_html = f'<p class="rk-unranked">Not ranked here: {parts}.{tail}</p>'

    metric_word = lower_keep_acronyms(re.sub(r"\s*\([^)]*\)", "", m["title"]))
    if m["slug"] == "gdp":
        metric_word = "GDP"
    compare_concept = RANKING_CONCEPT_OVERRIDE.get(ranking["metric"], m["keys"][0])
    cta_text = ("Compare currency changes against the US dollar over time" if ranking.get("fx_change")
                else f"Compare {metric_word} over time")
    cta = glow_cta(f"../compare?countries=all&metric={compare_concept}", f"{cta_text} in Compare",
                   "Pick any countries and any years, then chart, map and rank them side by side, same period for every country.")
    chg_head = "1-year change (nominal)" if usd else "Change"
    Y = flow_year()
    if ranking.get("fx_change"):
        chg_head = f"vs {Y - 1}'s change"
        head_txt = f"{len(rows)} currencies, {Y}"
        note_txt = (f"Every figure is {Y}'s average rate against {Y - 1}'s, the last two completed years, so every currency "
                    "is measured over the same period. Change shows how much faster or slower the move was than the year before, "
                    "in percentage points. Click any column to sort.")
    elif ranking.get("common_quarter") and rows:
        _q = fmt_period_label(rows[0]["period"])
        head_txt = f"{len(rows)} countries, {_q}"
        note_txt = (f"Every figure is for {_q}, the latest quarter that most countries have published, so every country "
                    "is measured over the same quarter. Countries that have not published it yet are listed below the table. "
                    "Click any column to sort.")
    elif ranking.get("flow"):
        head_txt = f"{len(rows)} countries, {Y}"
        note_txt = (f"Every figure is for {Y}, the last completed year. A year still in progress is never shown for a flow, "
                    "because a part-year total isn't comparable. Click any column to sort.")
    else:
        head_txt = f"{len(rows)} countries, latest reading"
        note_txt = "Each country's latest published reading, with the period it refers to. Periods can differ between countries. Click any column to sort."

    latest_all = max((r["period"] for r in rows), key=lambda p: period_end_date(p)) if rows else ""
    top = rows[0] if rows else None
    page_title = f"{ranking['title']} ({len(rows)} Countries, Latest Data) | The Economic Atlas"
    meta_desc = (f"{ranking['title']}: {top['country']} is highest at {top['value_str']}. " if top else "") + ranking["lede"]
    if len(meta_desc) > 300:
        meta_desc = meta_desc[:297] + "..."
    jsonld = json.dumps({
        "@context": "https://schema.org", "@type": "Dataset",
        "name": ranking["title"], "description": ranking["lede"], "url": canonical,
        "spatialCoverage": [place(r["country"]) for r in rows],
        "creator": CREATOR, "publisher": CREATOR, "license": LICENSE, "isAccessibleForFree": True,
        "variableMeasured": m["title"],
    }, ensure_ascii=False, indent=2)

    html_out = head_html(page_title, meta_desc, canonical, f"{SITE_URL}/og/rankings-{ranking['slug']}.png", jsonld)
    html_out += HEADER_HTML_BASE
    html_out += f"""<main class="ind-wrap rk-wrap">
  <header class="ind-head">
    <h1>{esc(ranking['title'])}</h1>
    <p class="ind-lede">{esc(ranking['lede'])}</p>
  </header>
  <div style="height:24px"></div>
  {summary}
  {cta}
  {LIGHTS_KEY}
  <section class="rk-card" aria-labelledby="rkTableHead">
    <div class="rk-cardhead">
      <h2 id="rkTableHead">{head_txt}</h2>
      <p class="rk-note">{note_txt}</p>
    </div>
    <div class="rk-scroll">
      <table class="rk-table" id="rkTable">
        <thead><tr>
          <th scope="col" data-sort="rank" class="sorted asc" aria-sort="ascending">#</th>
          <th scope="col" data-sort="country" data-type="text">Country</th>
          <th scope="col" class="num" data-sort="value" aria-sort="none">{esc(ranking['col'])}</th>
          <th scope="col" class="num" data-sort="change" aria-sort="none">{chg_head}</th>
          <th scope="col" class="num" data-sort="period" aria-sort="none">Period</th>
          <th scope="col">5-year trend</th>
          <th scope="col" data-sort="source" data-type="text">Source</th>
        </tr></thead>
        <tbody>
{table}
        </tbody>
      </table>
    </div>
    {unranked_html}
  </section>
  <p class="rk-unranked">Figures come from national statistics offices, central banks, Eurostat, the OECD, the IMF and the World Bank, the same sources cited on each country's page, and refresh several times a day. For the same year across every country, use Compare.</p>
  <section class="ind-section" aria-labelledby="moreRk">
    <h2 id="moreRk">More rankings</h2>
    <p class="ind-section-sub">Every comparable indicator we carry, ranked across countries.</p>
    {rank_grid(all_rankings_meta, ranking["slug"], prefix="")}
  </section>
</main>
"""
    html_out += page_tail("<script>EATLAS_IND.initRanking();</script>")
    return html_out


EMBED_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{country_name} {metric_title} - Live | The Economic Atlas</title>
<meta name="robots" content="noindex">
<link rel="icon" type="image/png" sizes="32x32" href="../favicon-32.png">
<style>
  *{{box-sizing:border-box}}
  html,body{{margin:0;padding:0;font-family:"Avenir Next","Avenir","Nunito Sans",system-ui,sans-serif;color:#171B1E;background:transparent}}
  body.standalone{{background:#F5F6F3;min-height:100vh;display:flex;align-items:flex-start;justify-content:center;padding:40px 20px;}}
  .w{{padding:18px 20px 14px;border:1px solid #E4E6E1;border-radius:12px;max-width:100%;background:#fff;box-shadow:0 1px 2px rgba(0,0,0,.04);}}
  body.standalone .w{{width:380px;box-shadow:0 2px 12px rgba(0,0,0,.06);}}
  .w-title{{font-size:.82rem;font-weight:700;opacity:.7;letter-spacing:.01em;margin-bottom:8px}}
  .w-value{{font-size:1.9rem;font-weight:800;margin:2px 0;color:#1E4566;font-variant-numeric:tabular-nums}}
  .w-period{{font-size:.72rem;opacity:.6;margin-bottom:10px}}
  .w-chart-outer{{width:100%;aspect-ratio:1.618/1;position:relative;}}
  .w-badge{{display:flex;align-items:center;gap:5px;font-size:.72rem;opacity:.65;text-decoration:none;color:#171B1E;margin-top:10px}}
  .w-badge:hover{{opacity:1}}
  #chart svg{{display:block;width:100%;height:100%}}
</style>
</head>
<body>
<div class="w">
  <div class="w-title">{country_name} &middot; {metric_title}</div>
  <div class="w-value" id="val">{latest_str}</div>
  <div class="w-period" id="per">Latest: {latest_period}</div>
  <div class="w-chart-outer" id="chart"></div>
  <a class="w-badge" href="{indicator_url}" target="_blank" rel="noopener">Powered by The Economic Atlas &#8599;</a>
</div>
<script>if(window.self === window.top){{ document.body.classList.add("standalone"); }}</script>
<script src="../indicator-kit.js?v={kit_version}"></script>
<script>
(function(){{
  var CFG = {cfg};
  var F = window.EATLAS_FMT;
  fetch(CFG.dataUrl).then(function(r){{ return r.json(); }}).then(function(d){{
    var s = (d.series && d.series[CFG.key]) || (d.key === CFG.key && d.points ? d : null);
    if(!s || !s.points) return;
    var pts = s.points.filter(function(p){{ return p && p[1] != null; }});
    if(CFG.annualise) pts = F.annualise(pts, s.freq, CFG.gdpRaw);
    if(pts.length < 2) return;
    pts = pts.slice(-24);
    var last = pts[pts.length-1];
    document.getElementById("val").textContent = F.fmtNum(last[1], {{unit: CFG.unit, key: CFG.key, country: CFG.country}});
    var M = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"], mm = /^(\\d{{4}})-(\\d{{2}})$/.exec(last[0]);
    // v1.9.131: a three-month rolling figure (UK labour market) is labelled as its three months, as the static text is
    document.getElementById("per").textContent = "Latest: " + (CFG.rolling3m && mm
      ? (function(){{ var c = +mm[2], y = +mm[1], s = c - 1, sy = y, e = c + 1, ey = y; if(s < 1){{ s = 12; sy--; }} if(e > 12){{ e = 1; ey++; }} return M[s-1] + (sy !== ey ? " " + sy : "") + "\\u2013" + M[e-1] + " " + ey; }})()
      : F.fmtPeriod(last[0]));
    var vals = pts.map(function(p){{ return p[1]; }});
    var lo = Math.min.apply(null, vals), hi = Math.max.apply(null, vals), span = (hi-lo) || 1;
    var W=340, H=210, pad=6, step=(W-2*pad)/(pts.length-1);
    var xy = pts.map(function(p,i){{ return [pad+i*step, pad+(H-2*pad)*(1-(p[1]-lo)/span)]; }});
    var line = xy.map(function(c){{ return c[0].toFixed(1)+","+c[1].toFixed(1); }}).join(" ");
    var area = line + " " + (W-pad).toFixed(1)+","+(H-pad) + " " + pad+","+(H-pad);
    var l = xy[xy.length-1];
    document.getElementById("chart").innerHTML = '<svg viewBox="0 0 '+W+' '+H+'" preserveAspectRatio="none">'
      + '<polygon points="'+area+'" fill="#37659E" fill-opacity="0.08"/>'
      + '<polyline points="'+line+'" fill="none" stroke="#37659E" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>'
      + '<circle cx="'+l[0].toFixed(1)+'" cy="'+l[1].toFixed(1)+'" r="3.5" fill="#1E4566"/></svg>';
  }}).catch(function(){{}});
}})();
</script>
</body>
</html>
"""


DOC_ASSET_VERSION = "1"    # doc.css / doc.js, shared with methodology.html (bump with the files)


def render_methodology_page(catalogue_by_country):
    """/methodology-by-economy: what each economy's series are. A root page, so the shell's one-folder-deep paths
    are rewritten; the gate checks every local link still resolves. Looks and behaves like the site's other
    pages: ind-head title, panel cards, rk-btn chips, rk-scroll tables, with doc.css and doc.js (no inline styling)."""
    canonical = f"{SITE_URL}/methodology-by-economy"
    sections, summary = mbe.build(catalogue_by_country, COUNTRIES, adjustment_of, is_rolling3m, FX_EURO_MEMBERS,
                                  GROWTH_COVERAGE)
    n = summary["economies"]
    by_region = {}
    for country in sorted(catalogue_by_country):
        by_region.setdefault(COUNTRIES[country][3], []).append(country)
    chips = ('<button type="button" class="rk-btn doc-chip current" data-region="" aria-pressed="true">All</button>' +
             "".join(f'<button type="button" class="rk-btn doc-chip" data-region="{esc(r)}" aria-pressed="false">{esc(r)}</button>'
                     for r in sorted(by_region)))
    pct = int(round(GROWTH_COVERAGE * 100))
    built_on = date.today()
    built = f"{built_on.day} {built_on.strftime('%B %Y')}"
    page_title = "Methodology by Economy: What Each Series Is | The Economic Atlas"
    meta_desc = (f"For each of the {n} economies we track: which series feeds every indicator, how often it updates, "
                 "whether it is seasonally adjusted, and what we do not track.")
    jsonld = json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": "Methodology by Economy",
                         "description": meta_desc, "url": canonical,
                         "isPartOf": {"@type": "WebSite", "name": "The Economic Atlas", "url": SITE_URL}},
                        ensure_ascii=False, indent=2)
    out = head_html(page_title, meta_desc, canonical, f"{SITE_URL}/og/rankings-{RANKINGS[0]['slug']}.png", jsonld)
    out = out.replace("</head>", f'<link rel="stylesheet" href="../doc.css?v={DOC_ASSET_VERSION}">\n</head>', 1)
    out += HEADER_HTML_BASE
    out += f"""<main class="ind-wrap doc-wrap">
  <header class="ind-head">
    <h1>Methodology by economy</h1>
    <p class="ind-lede">For each of the {n} economies we track: the series behind every indicator, how often it updates, whether the source says it is seasonally adjusted, and what we do not track. This page is rebuilt from the same data as the indicator pages, so it describes what is on the site now.</p>
    <p class="rk-note">Generated from the site's data files on {built}.</p>
    <div class="doc-actions"><a class="btn" href="methodology">General methodology</a></div>
  </header>
  <nav class="panel ind-panel doc-toc" aria-label="On this page">
    <h2>On this page</h2>
    <ul>
      <li><a href="#how-to-read">How to read this page</a></li>
      <li><a href="#gaps">Where the site has gaps</a></li>
      <li><a href="#economies">The {n} economies</a></li>
    </ul>
  </nav>
  <section class="panel ind-panel doc-sec" id="how-to-read">
    <h2>How to read this page</h2>
    <ul>
      <li><strong>Series</strong> is the series' own label: the measure, the publisher's identifier and, where the publisher states it, the seasonal adjustment. Select an indicator to see its chart and citation.</li>
      <li><strong>Adjustment</strong> is shown only when the label or the publisher's documented convention establishes it. Otherwise it says Not stated; we do not guess. Interest rates are Not applicable.</li>
      <li><strong>Not tracked</strong> means we hold no series for that core indicator. Nothing is estimated or filled in. Euro area members share the euro's own exchange rate, and the US dollar is the base currency, so neither is listed as missing for them.</li>
      <li>The GDP growth ranking compares every economy for one quarter: the newest quarter that at least {pct}% of the economies with a usable growth series have published.</li>
    </ul>
  </section>
  <section class="panel ind-panel doc-sec" id="gaps">
    <h2>Where the site has gaps</h2>
    {mbe.render_gap_table(summary)}
  </section>
  <section class="doc-sec doc-list" id="economies">
    <h2>The {n} economies</h2>
    <div class="doc-tools">
      <div class="doc-searchbox">
        <svg class="doc-search-icon" viewBox="0 0 20 20" width="16" height="16" aria-hidden="true" focusable="false"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="1.8"/><path d="M13 13l4.5 4.5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>
        <label class="sr-only" for="docFilter">Find an economy</label>
        <input class="doc-search" id="docFilter" type="search" placeholder="Search economies" autocomplete="off" spellcheck="false">
        <button type="button" class="doc-search-clear" id="docClear" aria-label="Clear search" hidden>&times;</button>
      </div>
      <span class="doc-count" id="docCount" aria-live="polite"></span>
    </div>
    <div class="doc-chips" role="group" aria-label="Filter by region">{chips}</div>
    <p class="doc-empty" id="docEmpty" hidden>No economy matches that. Try a shorter name, or choose All.</p>
    {sections}
  </section>
</main>
"""
    out += page_tail()
    # a text page needs neither the charting library nor the indicator kit; it needs doc.js
    out = out.replace('<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>\n', "", 1)
    out = out.replace(f'<script src="../indicator-kit.js?v={KIT_VERSION}"></script>\n', "", 1)
    out = out.replace("</body>", f'<script src="../doc.js?v={DOC_ASSET_VERSION}" defer></script>\n</body>', 1)
    return out.replace('"../', '"')


def fmt_utc(ts):
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})", ts or "")
    if not m:
        return "Not recorded"
    d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    return f"{d.day} {d.strftime('%b %Y')}, {m.group(4)}:{m.group(5)} UTC"


def parse_release(text):
    try:
        return datetime.strptime((text or "").strip(), "%d %B %Y").date()
    except ValueError:
        return None


AWAITING_CAP_DAYS = {"months": 180, "quarters": 270, "years": 1000}   # past this, a slow publisher's series is behind again
AWAITING_CONFIRM_DAYS = 3                                               # and it must have been checked against its source lately


def load_awaiting():
    """(economy, key) -> publisher, from awaiting_sources.json: series whose source publishes later than the normal window."""
    out = {}
    for e in load_json("awaiting_sources.json").get("series", []):
        for k in e["keys"]:
            out[(e["economy"], k)] = e["publisher"]
    return out


def awaiting_ok(period_from, freq, confirmed_at, today):
    """A late series on a slow source counts as awaiting only while it is recently confirmed and inside the cap."""
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", str(confirmed_at or ""))
    if not m or (today - date(int(m.group(1)), int(m.group(2)), int(m.group(3)))).days > AWAITING_CONFIRM_DAYS:
        return False
    return (today - period_end_date(period_from)).days <= AWAITING_CAP_DAYS.get(freq, 0)


def data_status(catalogue_by_country):
    """Per economy: last checked, series on the site, how many are current. Plus every late series and the overlay notes.
    Late uses the same rule as the indicator pages (is_fresh)."""
    today = date.today()
    slow = load_awaiting()
    rows, behind, awaiting, overlays = [], [], [], []
    for country in sorted(catalogue_by_country):
        info = catalogue_by_country[country]
        data, series = info["data"], info["data"].get("series", {})
        cur = late = wait = 0
        upcoming = []
        for e in info["catalogue"]:
            s = series.get(e["key"], {})
            freq, period = s.get("freq", ""), e["pts"][-1][0]
            measured = freshness_period(country, e["key"], period, freq)
            if is_fresh(measured, freq):
                cur += 1
            else:
                shown = (fmt_rolling3m if freq == "months" and is_rolling3m(country, e["key"]) else fmt_period_label)(period)
                row = dict(country=country, key=e["key"], title=e["title"], period=period, shown=shown, freq=freq,
                           next=s.get("next") or "", publisher=slow.get((country, e["key"]), ""))
                if (country, e["key"]) in slow and awaiting_ok(measured, freq, s.get("confirmed_at"), today):
                    wait += 1
                    awaiting.append(row)
                else:
                    late += 1
                    behind.append(row)
            d = parse_release(s.get("next"))
            if d and d >= today:
                upcoming.append(d)
        nxt = min(upcoming) if upcoming else None
        rows.append(dict(country=country, updated=data.get("updated"), series=len(info["catalogue"]), current=cur,
                         awaiting=wait, late=late, next=f"{nxt.day} {nxt.strftime('%B %Y')}" if nxt else "Not published"))
        for key, note in sorted((data.get("overlay_notes") or {}).items()):
            overlays.append(dict(country=country, key=key, label=series.get(key, {}).get("label", key),
                                 status=note.get("status", ""), detail=note.get("detail", ""), run=note.get("run")))
    return rows, behind, awaiting, overlays


def render_data_status_page(catalogue_by_country):
    """/data-status: is every series current, when was each economy last checked, what is due next. A root page built
    on every run, so it stays true without anyone editing it; the gate recomputes its numbers from the data files."""
    canonical = f"{SITE_URL}/data-status"
    rows, behind, awaiting, overlays = data_status(catalogue_by_country)
    n, total = len(rows), sum(r["series"] for r in rows)
    cur, late = sum(r["current"] for r in rows), sum(r["late"] for r in rows)
    wait = sum(r["awaiting"] for r in rows)
    made_on = date.today()
    generated = f"{made_on.day} {made_on.strftime('%B %Y')}"
    page_title = "Data Status: What Is Current and What Is Due | The Economic Atlas"
    meta_desc = ("Whether every series on The Economic Atlas is up to date, when each economy was last checked against "
                 "its sources, and what is due next. Rebuilt automatically.")
    jsonld = json.dumps({"@context": "https://schema.org", "@type": "WebPage", "name": "Data Status",
                         "description": meta_desc, "url": canonical,
                         "isPartOf": {"@type": "WebSite", "name": "The Economic Atlas", "url": SITE_URL}},
                        ensure_ascii=False, indent=2)
    word = lambda f: FREQ_WORD.get(f, "Not stated")
    if behind:
        late_rows = "".join(
            f'<tr data-economy="{esc(b["country"])}" data-key="{esc(b["key"])}"><th scope="row">{esc(b["country"])}</th>'
            f'<td>{esc(b["title"])}</td><td>{esc(b["shown"])}</td><td>{word(b["freq"])}</td>'
            f'<td>{esc(b["next"] or "Not published")}</td></tr>' for b in behind)
        behind_html = ('<div class="rk-scroll"><table class="doc-table ds-behind"><thead><tr><th>Economy</th><th>Series</th>'
                       '<th>Latest figure</th><th>Frequency</th><th>Next release</th></tr></thead><tbody>'
                       + late_rows + "</tbody></table></div>")
    else:
        behind_html = "<p>No series is behind schedule.</p>"
    if awaiting:
        wait_rows = "".join(
            f'<tr data-economy="{esc(b["country"])}" data-key="{esc(b["key"])}"><th scope="row">{esc(b["country"])}</th>'
            f'<td>{esc(b["title"])}</td><td>{esc(b["shown"])}</td><td>{word(b["freq"])}</td>'
            f'<td>{esc(b["publisher"])}</td><td>{esc(b["next"] or "Not published")}</td></tr>' for b in awaiting)
        awaiting_html = ('<div class="rk-scroll"><table class="doc-table ds-awaiting"><thead><tr><th>Economy</th><th>Series</th>'
                         '<th>Latest figure</th><th>Frequency</th><th>Source</th><th>Next release</th></tr></thead><tbody>'
                         + wait_rows + "</tbody></table></div>")
    else:
        awaiting_html = "<p>No series is waiting on a slow publisher.</p>"
    econ_rows = "".join(
        f'<tr data-economy="{esc(r["country"])}"><th scope="row">{esc(r["country"])}</th><td>{esc(fmt_utc(r["updated"]))}</td>'
        f'<td>{r["series"]}</td><td>{r["current"]}</td><td>{r["awaiting"]}</td><td>{r["late"]}</td><td>{esc(r["next"])}</td></tr>' for r in rows)
    if overlays:
        ov_rows = "".join(
            f'<tr data-economy="{esc(o["country"])}" data-key="{esc(o["key"])}"><th scope="row">{esc(o["country"])}</th>'
            f'<td>{esc(o["label"])}</td><td>{esc(o["status"].capitalize())}</td><td>{esc(o["detail"])}</td>'
            f'<td>{esc(fmt_utc(o["run"]))}</td></tr>' for o in overlays)
        overlay_html = ('<p>For these series the IMF figures run behind, so newer quarters from the OECD are applied once '
                        'they agree with the IMF over the quarters both publish.</p>'
                        '<div class="rk-scroll"><table class="doc-table ds-overlay"><thead><tr><th>Economy</th><th>Series</th>'
                        '<th>Status</th><th>Detail</th><th>Checked</th></tr></thead><tbody>' + ov_rows + "</tbody></table></div>")
    else:
        overlay_html = "<p>No series currently takes newer quarters from a second source.</p>"
    out = head_html(page_title, meta_desc, canonical, f"{SITE_URL}/og/rankings-{RANKINGS[0]['slug']}.png", jsonld)
    out = out.replace("</head>", f'<link rel="stylesheet" href="doc.css?v={DOC_ASSET_VERSION}">\n</head>', 1)   # root page
    out += HEADER_HTML_BASE
    out += f"""<main class="ind-wrap doc-wrap">
  <header class="ind-head">
    <h1>Data status</h1>
    <p class="ind-lede">Whether every series on the site is up to date, when each economy was last checked against its sources, and what is due next. This page is rebuilt automatically each time the data refreshes.</p>
    <p class="rk-note">Generated from the site's data files on {generated}.</p>
    <div class="doc-actions"><a class="btn" href="../contact">Report a problem</a> <a class="btn" href="../methodology-by-economy">Methodology by economy</a></div>
  </header>
  <section class="panel ind-panel doc-sec" id="summary">
    <h2>Summary</h2>
    <p id="dsSummary">{total} series across {n} economies: {cur} up to date, {wait} awaiting the publisher's next release, {late} behind schedule.</p>
    <p>A series is up to date when its newest figure ends within 75 days for monthly data, 150 days for quarterly data or 660 days for annual data.</p>
    <p>Some sources always publish later than that. A series from one of them is awaiting the publisher's next release when it was checked against its source in the last {AWAITING_CONFIRM_DAYS} days and holds the newest figure published there. If it falls further behind than that source normally does, it counts as behind schedule.</p>
  </section>
  <section class="panel ind-panel doc-sec" id="awaiting">
    <h2>Awaiting the publisher's next release</h2>
    {awaiting_html}
  </section>
  <section class="panel ind-panel doc-sec" id="behind">
    <h2>Behind schedule</h2>
    {behind_html}
  </section>
  <section class="panel ind-panel doc-sec" id="economies">
    <h2>By economy</h2>
    <p>Last checked is when the site last asked that economy's sources for new figures.</p>
    <div class="rk-scroll"><table class="doc-table ds-economies"><thead><tr><th>Economy</th><th>Last checked</th><th>Series</th><th>Up to date</th><th>Awaiting</th><th>Behind</th><th>Next release</th></tr></thead><tbody>{econ_rows}</tbody></table></div>
  </section>
  <section class="panel ind-panel doc-sec" id="overlays">
    <h2>Newer quarters from a second source</h2>
    {overlay_html}
  </section>
</main>
"""
    out += page_tail()
    for tag in ('<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>\n',
                f'<script src="../indicator-kit.js?v={KIT_VERSION}"></script>\n'):
        out = out.replace(tag, "", 1)   # a text page needs neither the charting library nor the indicator kit
    status_html = out.replace('"../', '"')
    return status_html


def render_rankings_index(ranking_pages, rankings_meta):
    """/rankings: the way in from the ribbon. Every ranking, each with who
    currently leads it, so the page answers something on its own rather than
    being a menu."""
    canonical = f"{SITE_URL}/rankings"
    cards = []
    for rk, rows, _unranked in ranking_pages:
        top = rows[0]
        cards.append(
            f'<a class="rkx-card" href="{rk["slug"]}">'
            f'<span class="rkx-name">{esc(rk["title"].replace(" by Country", ""))}</span>'
            f'<span class="rkx-lead"><span class="rkx-val">{esc(top["value_str"])}</span>'
            f'<span class="rkx-who">{esc(top["country"])}, {esc(fmt_period_label(top["period"]))}</span></span>'
            f'<span class="rkx-meta">{len(rows)} countries &middot; {esc(rk["col"])}</span>'
            f'{ARROW_SVG}</a>')
    page_title = "Economic Rankings by Country: GDP, Inflation, Debt and More | The Economic Atlas"
    meta_desc = ("Every country we track, ranked on the indicators that can be compared like for like: GDP, growth, "
                 "inflation, unemployment, interest rates, bond yields, government debt, budget balance, the current "
                 "account, FDI and business confidence.")
    jsonld = json.dumps({
        "@context": "https://schema.org", "@type": "CollectionPage",
        "name": "Economic Rankings by Country", "description": meta_desc, "url": canonical,
        "hasPart": [{"@type": "Dataset", "name": rk["title"], "url": f"{SITE_URL}/rankings/{rk['slug']}",
                     "description": rk["lede"], "creator": CREATOR, "license": LICENSE,
                     "variableMeasured": METRIC_BY_SLUG[rk["metric"]]["title"],
                     "spatialCoverage": [r["country"] for r in rows]}
                    for rk, rows, _u in ranking_pages],
    }, ensure_ascii=False, indent=2)
    html_out = head_html(page_title, meta_desc, canonical, f"{SITE_URL}/og/rankings-{ranking_pages[0][0]['slug']}.png", jsonld)
    # No ribbon item is marked active anywhere else on the site (Compare
    # doesn't highlight itself either), so these pages don't either.
    html_out += HEADER_HTML_BASE
    html_out += f"""<main class="ind-wrap rk-wrap">
  <header class="ind-head">
    <h1>Economic Rankings by Country</h1>
    <p class="ind-lede"><span class="ind-dt">Every economy we track, ranked on like-for-like measures and updated automatically from official sources.</span><span class="ind-ph">Every economy ranked on like-for-like measures.</span></p>
  </header>
  <div style="height:26px"></div>
  <div class="rkx-grid">{''.join(cards)}</div>
  {glow_cta("../compare", "Build your own comparison in Compare",
            "Pick any countries, any indicators and any years, then chart, map and rank them side by side.")}
  <p class="rk-unranked">Figures come from national statistics offices, central banks, Eurostat, the OECD, the IMF and the World Bank, the same sources cited on each country's own page. Each ranking names the source behind every country's figure.</p>
</main>
"""
    html_out += page_tail("<script>EATLAS_IND.initRanking();</script>")
    return html_out


def legacy_redirect_html(target_slug):
    url = f"{SITE_URL}/rankings/{target_slug}"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="UTF-8">
<title>Moved | The Economic Atlas</title>
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url=/rankings/{target_slug}">
<meta name="robots" content="noindex">
</head><body><p>This ranking has moved.</p><p><a class="rk-btn" href="/rankings/{target_slug}">Open {url}</a></p>
<script>location.replace("/rankings/{target_slug}");</script></body></html>
"""


SITEMAP_GENERATED = ("/indicators/", "/embed/", "/rankings")
SITEMAP_ROOT_SKIP = {"404.html"}


def root_page_listable(fname):
    """A root .html page belongs in the sitemap unless it is the 404 page,
    a redirect stub (meta refresh) or marked noindex."""
    if fname in SITEMAP_ROOT_SKIP or not fname.endswith(".html"):
        return False
    with open(os.path.join(ROOT, fname), encoding="utf-8") as f:
        head = f.read(4000)
    return 'http-equiv="refresh"' not in head and "noindex" not in head


def rewrite_sitemap(urls, today):
    """Rebuild sitemap.xml: every listable root page (existing lastmod and
    changefreq kept; new pages dated today) plus the generated indicator and
    ranking URLs. Each <loc> appears exactly once. A generated page keeps its
    previous lastmod unless its content changed this run (v1.6.48), so the
    dates tell crawlers which pages actually moved."""
    path = os.path.join(ROOT, "sitemap.xml")
    old, old_gen = {}, {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for l in f.read().splitlines():
                m = re.search(r"<loc>([^<]+)</loc>", l)
                if not m:
                    continue
                if any(g in m.group(1) for g in SITEMAP_GENERATED):
                    lm = re.search(r"<lastmod>([^<]+)</lastmod>", l)
                    if lm:
                        old_gen[m.group(1)] = lm.group(1)
                else:
                    old.setdefault(m.group(1), l)
    statics = []
    for fname in sorted(os.listdir(ROOT)):
        if not root_page_listable(fname):
            continue
        stem = fname[:-5]
        u = f"{SITE_URL}/" if stem == "index" else f"{SITE_URL}/{stem}"
        if fname in CHANGED:     # v1.9.28: a country page whose key figures moved this run
            statics.append(f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq></url>")
        else:
            statics.append(old.get(u) or f"  <url><loc>{u}</loc><lastmod>{today}</lastmod><changefreq>daily</changefreq></url>")
    statics.sort(key=lambda l: (f"<loc>{SITE_URL}/</loc>" not in l, l))
    seen, new = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            rel = u[len(SITE_URL) + 1:]
            rel = os.path.join(rel, "index.html") if rel == "rankings" else rel + ".html"
            lastmod = today if (rel in CHANGED or u not in old_gen) else old_gen[u]
            new.append(f"  <url><loc>{u}</loc><lastmod>{lastmod}</lastmod><changefreq>daily</changefreq></url>")
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out + statics + new + ["</urlset>"]) + "\n")


# Currencies shared by several tracked economies: the euro area members use
# the Eurozone's own EUR/USD series, so they get no exchange-rate page or
# ranking row of their own (it would be the same series repeated).
FX_EURO_MEMBERS = {"Austria", "France", "Germany", "Ireland", "Italy", "Netherlands", "Spain", "Belgium", "Portugal", "Finland", "Greece", "Slovakia", "Croatia", "Bulgaria", "Lithuania", "Estonia", "Latvia", "Slovenia", "Luxembourg", "Cyprus", "Malta"}
FX_SYMBOL = {"GBP": "\u00a3", "EUR": "\u20ac", "JPY": "\u00a5", "CAD": "C$", "AUD": "A$",
             "BRL": "R$", "MXN": "MX$", "INR": "\u20b9", "KRW": "\u20a9", "CNY": "CN\u00a5",
             "THB": "\u0e3f", "TRY": "\u20ba", "IDR": "Rp", "SGD": "S$", "ARS": "AR$", "CLP": "CLP$", "COP": "COL$", "MYR": "RM", "NZD": "NZ$", "PHP": "\u20b1", "TWD": "NT$", "VND": "\u20ab", "NGN": "\u20a6", "EGP": "E\u00a3", "PEN": "S/", "HKD": "HK$", "PKR": "Rs", "RUB": "\u20bd", "CRC": "\u20a1", "UAH": "\u20b4", "BDT": "\u09f3", "KES": "KSh", "AED": "AED", "KZT": "\u20b8", "DZD": "DA", "QAR": "QR", "KWD": "KD", "ETB": "Br", "DOP": "RD$", "GHS": "GH\u20b5", "GTQ": "Q", "UZS": "so\u02bbm", "OMR": "RO", "AOA": "Kz", "LKR": "Rs", "RSD": "RSD", "XOF": "CFA", "TZS": "TSh", "UYU": "$U", "AZN": "\u20bc", "UGX": "USh", "JOD": "JD", "TND": "DT", "PYG": "\u20b2", "BHD": "BD", "NPR": "Rs", "HNL": "L", "GEL": "\u20be", "BAM": "KM", "ZMW": "ZK", "ALL": "Lek", "AMD": "\u058f", "MNT": "\u20ae", "JMD": "J$", "MKD": "MKD"}

def fx_symbol(code):
    return FX_SYMBOL.get(code, code + "\u00a0")

def synth_fx_series(country, data):
    """The exchange-rate series for this country's indicator page: US$ per
    unit of home currency (per 100/1,000/10,000 units where fx_config says
    so), so a rise is always a stronger home currency. Built from the
    fx_to_usd block the country's fetch script stores; a rate published the
    other way round is inverted exactly (N / published rate) and the
    citation says so. Month-end values for daily sources, World Bank annual
    averages otherwise."""
    import fx_config as FXC
    fx = data.get("fx_to_usd") or {}
    hist = annual_history(fx.get("history"))   # v2.0.38: not this year's BIS months
    if country in FX_EURO_MEMBERS or not hist or fx.get("direction") not in ("multiply", "divide"):
        return None
    code = str(fx.get("pair", "")).split("/")[0]
    if len(code) != 3 or code not in FXC.NAME:
        return None
    n = FXC.SCALE.get(code, 1)
    annual = bool(re.fullmatch(r"\d{4}", str(hist[-1][0])))
    if fx["direction"] == "multiply":
        pts = [[p, round(v * n, 6)] for p, v in hist if v]
    else:
        pts = [[p, float(f"{n / v:.6g}")] for p, v in hist if v]
    start = FXC.SERIES_START.get(code)
    if start:
        pts = [p for p in pts if str(p[0]) >= start[0]]
    unit = f"{FXC.quote_symbol('USD', code)} per {FXC.home_unit(code)}"
    return {"label": f"{FXC.NAME[code]} in US dollars", "unit": unit + (" (annual average)" if annual else " (end of month)"),
            "freq": "years" if annual else "months", "points": pts}

def fx_year_average(pts, freq, year):
    """A calendar year's average rate: the published annual figure, or the
    mean of all twelve monthly figures. None unless the year is complete."""
    d = {p: v for p, v in pts}
    if freq == "years":
        return d.get(str(year))
    vals = [d.get(f"{year}-{m:02d}") for m in range(1, 13)]
    return None if any(v is None for v in vals) else sum(vals) / 12

def fx_value_change(now, before, strong_up):
    """% change in the local currency's value against the US dollar."""
    return (now / before - 1) * 100 if strong_up else (before / now - 1) * 100


ACRONYMS = {"GDP", "CPI", "CPIH", "HICP", "FDI", "PCE", "PPI", "US", "UK", "QoQ", "YoY", "MoM"}


def lower_keep_acronyms(text):
    """Lower-case a title for use mid-sentence, keeping acronyms such as GDP
    and CPI in capitals (v1.6.38: descriptions read "Germany gdp was ...")."""
    return " ".join(w if w in ACRONYMS else w.lower() for w in text.split(" "))


def _year_ago(period):
    m = re.match(r"^(\d{4})-Q(\d)$", period)
    if m: return f"{int(m.group(1)) - 1}-Q{m.group(2)}"
    m = re.match(r"^(\d{4})-(\d{2})$", period)
    if m: return f"{int(m.group(1)) - 1}-{m.group(2)}"
    m = re.match(r"^(\d{4})$", period)
    if m: return str(int(m.group(1)) - 1)
    return None


def _js_round1(x):
    """+(x).toFixed(1) as the country pages compute it."""
    return float(Decimal(repr(x)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def yoy_points(series):
    """Mirror of yoyGDP() on the country pages: each period against the same
    period a year earlier, matched by period, one decimal."""
    by = {p: v for p, v in series.get("points", []) if v is not None}
    out = []
    for p, v in series.get("points", []):
        prior = _year_ago(p)
        base = by.get(prior) if prior else None
        if v is not None and base:
            out.append([p, _js_round1((v / base - 1) * 100)])
    return out


def trade_intensity_points(country, exp, imp, gdp):
    """Mirror of tradeIntensity() on the UK and US pages: a year's exports
    plus imports over that year's GDP. The US page averages its four
    annual-rate GDP quarters and converts $bn to $m; the UK page sums its
    four quarterly levels (both series in pounds million)."""
    def by_year(pts):
        m = {}
        for p, v in pts:
            m.setdefault(p[:4], []).append(v)
        return m
    X = {y: sum(a) for y, a in by_year(exp["points"]).items() if len(a) == 12}
    M = {y: sum(a) for y, a in by_year(imp["points"]).items() if len(a) == 12}
    G4 = {y: a for y, a in by_year(gdp["points"]).items() if len(a) == 4}
    out = []
    for y in sorted(G4):
        if y in X and y in M:
            if country == "US":
                v = (X[y] + M[y]) / ((sum(G4[y]) / 4) * 1000) * 100
            else:
                v = 100 * (X[y] + M[y]) / sum(G4[y])
            out.append([y, _js_round1(v)])
    return out


TRADE_INTENSITY_COUNTRIES = {"UK", "US"}


def add_derived(country, data, sources):
    """Series the country pages calculate in the browser and show as tiles,
    added here so each tile has its own indicator page (v1.6.38):
    gdp_growth_yoy from real GDP (unless the country publishes it), and
    trade intensity for the UK and US. Citations are built from the source
    lines of the series they come from. The data files are not changed."""
    series = dict(data.get("series", {}))
    sources = dict(sources)
    real = series.get("gdp_real")
    if "gdp_growth_yoy" not in series and real and real.get("points"):
        pts = yoy_points(real)
        base_src = (sources.get("gdp_real") or {}).get("source", "")
        if len(pts) >= 2 and base_src:
            series["gdp_growth_yoy"] = {"label": "Real GDP growth, year on year (calculated)", "unit": "%",
                                        "freq": real.get("freq", "quarters"), "points": pts}
            sources["gdp_growth_yoy"] = {
                "description": "How much bigger or smaller the economy is than a year earlier, adjusted for inflation: each period's real GDP against the same period a year before.",
                "source": "Calculated from real GDP, each period against the same period a year earlier. Real GDP: " + base_src}
    if country in TRADE_INTENSITY_COUNTRIES and all(k in series for k in ("exports", "imports", "gdp_level")):
        pts = trade_intensity_points(country, series["exports"], series["imports"], series["gdp_level"])
        srcs = [(sources.get(k) or {}).get("source", "") for k in ("exports", "imports", "gdp_level")]
        if len(pts) >= 2 and all(srcs):
            series["trade_intensity"] = {"label": "Trade intensity", "unit": "%", "freq": "years", "points": pts}
            sources["trade_intensity"] = {
                "description": "Exports plus imports as a share of GDP over each calendar year: how open the economy is to trade.",
                "source": "Calculated: a full year's exports plus imports, divided by that year's GDP. Exports: " + srcs[0] + " Imports: " + srcs[1] + " GDP: " + srcs[2]}
    # v1.9.115: population, merged into every data file by merge_population.py from one World
    # Bank series; its citation is the same everywhere, so it is built here rather than added
    # 61 times to data-metric-sources.json.
    # v1.9.125: an economy whose population comes from elsewhere (Cyprus: Eurostat, the same area as its
    # GDP) is cited from its own series, never as World Bank.
    pser = series.get("population") or {}
    other = pser.get("source") and pser.get("source") != "World Bank"
    pop_cite = (pser.get("source") + " \u00b7 " + pser.get("label", "")) if other else "World Bank \u00b7 Population, total (SP.POP.TOTL)"
    if "gdp_per_capita" in series and "gdp_per_capita" not in sources:
        gsrc = (sources.get("gdp_level") or {}).get("source", "")
        sources["gdp_per_capita"] = {
            "description": "The economy's output in a full calendar year divided by the number of people living there that year: the usual measure of average living standards.",
            "source": "Calculated: GDP for each complete calendar year divided by that year's population. GDP: " + gsrc
                      + " Population: " + pop_cite + "."}
    if "population" in series and "population" not in sources:
        sources["population"] = ({
            "description": "The number of people living in the same area as the economy's GDP figures, at mid-year.",
            "source": pop_cite + "."} if other else {
            "description": "The total number of people living in the economy at mid-year, from the World Bank's estimates (everyone counted, whatever their legal status or citizenship).",
            "source": "World Bank \u00b7 Population, total (SP.POP.TOTL), mid-year estimates, annual."})
    data = dict(data, series=series)
    return data, sources


def build_all(sources_all):
    catalogue_by_country = {}
    for country, (iso2, cslug, alpha2, region) in COUNTRIES.items():
        # v2.0.29: a preview economy has no public output at all (no indicator page,
        # embed, OG card, manifest entry or key figures); its page and data live in
        # the private "preview" bucket (tools/preview_publish.py).
        if country in PREVIEW:
            continue
        path = os.path.join(ROOT, data_file_for(iso2))
        if not os.path.exists(path):
            print(f"  {country}: missing data file, skipped")
            continue
        data = load_json(data_file_for(iso2))
        fxs = synth_fx_series(country, data)
        if fxs:
            data.setdefault("series", {})["fx_usd"] = fxs
        # v1.9.131: the 10-year yield tile reads the daily file (data-bond-XX.json), so the indicator
        # page, embed and ranking use the same daily series and the same latest figure.
        bpath = os.path.join(ROOT, f"data-bond-{iso2}.json")
        if os.path.exists(bpath) and "bond_yield_10y" in data.get("series", {}):
            bd = load_json(f"data-bond-{iso2}.json")
            if bd.get("points"):
                data["series"]["bond_yield_10y"] = {**data["series"]["bond_yield_10y"], "freq": "days",
                                                    "points": bd["points"], "label": bd.get("title") or data["series"]["bond_yield_10y"].get("label")}
                data["_bond_daily_file"] = f"data-bond-{iso2}.json"
        sources = sources_all.get(country, {})
        data, sources = add_derived(country, data, sources)
        CURRENT_SERIES_LABELS[country] = {k: (v or {}).get("label", "") for k, v in data.get("series", {}).items()}
        cat = build_country_catalogue(country, data, sources)
        catalogue_by_country[country] = dict(data=data, sources=sources, catalogue=cat,
                                             by_slug={e["m"]["slug"]: e for e in cat})

    # rankings first, so indicator pages can say where each country sits
    rank_info, rankings_meta, ranking_pages = {}, [], []
    public = {c: v for c, v in catalogue_by_country.items() if c not in PREVIEW}   # v2.0.27: preview economies are not ranked
    for rk in RANKINGS:
        rows, unranked = rank_rows(rk, public)
        if len(rows) < 3:
            print(f"  ranking {rk['slug']}: only {len(rows)} rows, skipped")
            continue
        rank_info[rk["slug"]] = {r["country"]: i for i, r in enumerate(rows, 1)}
        rankings_meta.append(dict(slug=rk["slug"], title=rk["title"], metric=rk["metric"], count=len(rows)))
        ranking_pages.append((rk, rows, unranked))

    return catalogue_by_country, rank_info, rankings_meta, ranking_pages


# What a page says, minus the refresh stamp that changes on every run. Two
# versions with the same signature are the same page to a reader, so the
# sitemap keeps its old lastmod; anything else is a real change, dated today.
REFRESH_STAMP_RE = re.compile(r"Data refreshed \d{4}-\d{2}-\d{2}\.")

def page_signature(text):
    return REFRESH_STAMP_RE.sub("Data refreshed.", text)

CHANGED = set()

# ---- v1.9.28: static key figures on the country pages, llms.txt and per-country JSON feeds -------------------------
# The country pages draw every figure with JavaScript, so a reader that does not run scripts (most AI crawlers) saw
# headings and no numbers. The generator now writes one marked block into each country page: every live indicator
# with its latest value, period and source, as plain HTML. Only the text between the two markers is the bot's; the
# rest of the page is unchanged. The block's date moves only when a figure moves, so unchanged pages stay unchanged.
KF_START, KF_END = "<!-- KEY-FIGURES:START (generated by generate_indicator_pages.py; edits here are overwritten) -->", "<!-- KEY-FIGURES:END -->"
KF_RE = re.compile(re.escape(KF_START) + r".*?" + re.escape(KF_END), re.S)
KF_DATE_RE = re.compile(r'<time class="kf-date" datetime="(\d{4}-\d{2}-\d{2})">[^<]*</time>')
KF_HEADLINE = ("gdp-annual-growth-rate", "gdp-growth-rate", "inflation-rate", "unemployment-rate", "interest-rate", "government-debt")
KF_CSS = ("<style>.kf-wrap{margin-top:28px;margin-bottom:8px}.kf{padding:0}.kf>summary{list-style:none;cursor:pointer;"
          "display:flex;align-items:baseline;gap:12px;flex-wrap:wrap;padding:16px 24px;border-radius:14px}"
          ".kf>summary::-webkit-details-marker{display:none}.kf>summary:focus-visible{outline:2px solid var(--blue);outline-offset:2px}"
          ".kf>summary h2{font-size:13px;font-weight:600;letter-spacing:.09em;text-transform:uppercase;color:var(--ink);margin:0}"
          ".kf-meta{font-size:12.5px;color:var(--ink2)}.kf>summary::after{content:'';margin-left:auto;align-self:center;width:8px;height:8px;"
          "border-right:2px solid var(--ink2);border-bottom:2px solid var(--ink2);transform:rotate(45deg);transition:transform .15s}"
          ".kf[open]>summary::after{transform:rotate(-135deg)}.kf-body{padding:0 24px 18px}.kf-body p{color:var(--ink2);font-size:13px;"
          "margin:0 0 12px;line-height:1.5}.kf-scroll{overflow-x:auto}.kf table{border-collapse:collapse;width:100%;font-size:13.5px}"
          ".kf th,.kf td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--hair);color:var(--ink);font-weight:400}"
          ".kf thead th{font-size:12px;font-weight:600;color:var(--ink2)}.kf .kf-cat th{font-size:12px;font-weight:600;letter-spacing:.06em;"
          "text-transform:uppercase;color:var(--ink2);padding-top:16px}.kf td.kf-v{white-space:nowrap;font-variant-numeric:tabular-nums}"
          ".kf a{color:var(--ink);text-decoration:none}.kf a:hover{color:var(--navy-2);text-decoration:underline}"
          "@media (prefers-reduced-motion:reduce){.kf>summary::after{transition:none}}</style>")


KF_THE = {"United Kingdom", "United States", "Netherlands", "Philippines", "Eurozone", "Czech Republic", "United Arab Emirates", "Dominican Republic"}


def kf_name(name):
    return f"the {name}" if name in KF_THE else name


def kf_label(title):
    """Indicator title in running text: lower case outside acronyms, any bracketed unit kept as written."""
    paren = re.search(r"\s*(\([^)]*\))", title)
    base = lower_keep_acronyms(re.sub(r"\s*\([^)]*\)", "", title).strip())
    return base + (f" {paren.group(1)}" if paren else "")


KF_PUBLISHERS = [   # (text to find, name shown); the one that appears earliest in the citation wins
    ("Office for National Statistics", "ONS"), ("ONS", "ONS"), ("Bank of England", "Bank of England"),
    ("Federal Reserve", "Federal Reserve"), ("BEA", "BEA"), ("BLS", "BLS"), ("Cabinet Office", "Cabinet Office"),
    ("Statistics Bureau of Japan", "Statistics Bureau of Japan"), ("ECB", "ECB"), ("Eurostat", "Eurostat"),
    ("OECD", "OECD"), ("IMF", "IMF"), ("World Bank", "World Bank"), ("BIS", "BIS"),
    ("Census and Statistics Department", "Census and Statistics Department"), ("DOSM", "DOSM"),
    ("Department of Statistics Malaysia", "DOSM"), ("Philippine Statistics Authority", "PSA"), ("PSA", "PSA"),
    ("Central Reserve Bank of Peru", "Central Reserve Bank of Peru"), ("BCRP", "Central Reserve Bank of Peru"),
    ("INDEC", "INDEC"), ("Statistics Iceland", "Statistics Iceland"), ("Central Bank of Nigeria", "Central Bank of Nigeria"),
    ("Central Bank of the Republic of China", "Central Bank of the Republic of China (Taiwan)"),
    ("MoSPI", "MoSPI"), ("GASTAT", "GASTAT"),
]


KF_FRED_ORIGIN = [   # FRED series id pattern -> who publishes the figures FRED mirrors
    (r"CP0000", "Eurostat"), (r"CLVMNAC|CPMNAC", "Eurostat"), (r"IRLTLT01|LRUN|LRHU|IRSTCI|[A-Z]{3}IRLTLT01", "OECD"),
    (r"NGDPR|NGDPN", "IMF"), (r"ECB", "ECB"), (r"FEDFUNDS|DFF", "Federal Reserve"), (r"GFDE|MTSDS", "US Treasury"),
]


def kf_publisher(source_text):
    """A short publisher name for the Source column: the earliest known publisher named in the citation,
    marked as via FRED when FRED supplied it."""
    t = source_text or ""
    hits = []
    for k, name in KF_PUBLISHERS:
        m = re.search(r"(?<![A-Za-z0-9])" + re.escape(k) + r"(?![A-Za-z0-9])", t)   # whole words: NGDPSAXD is not PSA
        if m:
            hits.append((m.start(), name))
    fred = re.search(r"FRED series\s+([A-Z0-9]+)", t)
    if hits:
        name = min(hits)[1]
    elif fred:
        sid = fred.group(1)
        name = next((n for pre, n in KF_FRED_ORIGIN if re.match(pre, sid)), "FRED")
    else:
        name = re.split(r"[,(]", re.sub(r"^(Calculated|Derived|Computed) from\s+", "", t))[0].strip()[:60] or "See the indicator page"
    if "FRED" in t and name not in ("FRED", "Federal Reserve"):
        name += " via FRED"
    return name


def kf_period(country, e):
    p = e["pts"][-1][0]
    return (fmt_rolling3m if is_rolling3m(country, e["key"]) else fmt_period_label)(p)


def country_display_name(page_html, country):
    m = re.search(r"<h1[^>]*>([^<]+)</h1>", page_html)
    return unescape(m.group(1)).strip() if m else country


def kf_summary(country, name, info):
    by = info["by_slug"]
    seen, parts = set(), []
    for slug in KF_HEADLINE:
        if slug == "gdp-growth-rate" and "gdp-annual-growth-rate" in seen:
            continue
        e = by.get(slug)
        if not e:
            continue
        seen.add(slug)
        parts.append(f'{kf_label(e["title"])} {fmt_num(e["pts"][-1][1], e["unit"], e["key"], country)} ({kf_period(country, e)})')
    if not parts:
        return ""
    return f"Latest official figures for {kf_name(name)}: " + "; ".join(parts) + "."


def render_key_figures(country, name, cslug, info, stamp):
    rows, last_cat = [], None
    for e in info["catalogue"]:
        if e["m"]["cat"] != last_cat:
            last_cat = e["m"]["cat"]
            rows.append(f'<tr class="kf-cat"><th colspan="4" scope="colgroup">{esc(last_cat)}</th></tr>')
        pub = kf_publisher((info["sources"].get(e["key"]) or {}).get("source", ""))
        rows.append(f'<tr><th scope="row"><a class="rk-cty" href="indicators/{cslug}-{e["m"]["slug"]}">{esc(e["title"])}</a></th>'
                    f'<td class="kf-v">{esc(fmt_num(e["pts"][-1][1], e["unit"], e["key"], country))}</td>'
                    f'<td>{esc(kf_period(country, e))}</td><td>{esc(pub)}</td></tr>')
    summary = kf_summary(country, name, info)
    n_rows = sum(1 for r in rows if 'scope="row"' in r)
    return (f'{KF_START}\n<div class="wrap kf-wrap">{KF_CSS}<details class="panel kf" id="key-figures">'
            f'<summary><h2>All latest figures for {esc(kf_name(name))}</h2>'
            f'<span class="kf-meta">{n_rows} indicators, as of <time class="kf-date" datetime="{stamp}">{esc(fmt_day(stamp))}</time></span></summary>'
            '<div class="kf-body">'
            + (f'<p class="kf-summary">{esc(summary)}</p>' if summary else "")
            + '<p>Select a name for its full history.</p>'
            + '<div class="kf-scroll"><table><thead><tr><th scope="col">Indicator</th><th scope="col">Latest</th>'
              '<th scope="col">Period</th><th scope="col">Source</th></tr></thead><tbody>'
            + "".join(rows) + f"</tbody></table></div></div></details></div>\n{KF_END}")


def fmt_day(iso):
    y, m, d = (int(x) for x in iso.split("-"))
    return f"{d} {MONTHS_SHORT[m - 1]} {y}"


MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def inject_key_figures(page_html, block_for_stamp, today):
    """Put the block in (or replace it); keep the old date when no figure changed. Returns the new page text."""
    old = KF_RE.search(page_html)
    stamp = today
    if old:
        dm = KF_DATE_RE.search(old.group(0))
        if dm and block_for_stamp(dm.group(1)) == old.group(0):
            stamp = dm.group(1)                      # nothing moved: same block, same date, same page
    block = block_for_stamp(stamp)
    if old:
        text = page_html[:old.start()] + block + page_html[old.end():]
    else:
        i = page_html.find("<footer")
        if i < 0:
            raise ValueError("no <footer> to place the key figures before")
        text = page_html[:i] + block + "\n" + page_html[i:]
    # The page's Dataset carries the same date. Hand-written Datasets already end with a dateModified, so that one
    # is updated in place; a second key would leave the stale date winning when the JSON is read (v1.9.29 fix).
    text = re.sub(r'\n  "dateModified": "\d{4}-\d{2}-\d{2}",(?=\n  "isAccessibleForFree")', "", text, count=1)
    if re.search(r'"dateModified": "\d{4}-\d{2}-\d{2}"', text):
        text = re.sub(r'"dateModified": "\d{4}-\d{2}-\d{2}"', f'"dateModified": "{stamp}"', text, count=1)
    else:
        text = text.replace('  "isAccessibleForFree": true,', f'  "dateModified": "{stamp}",\n  "isAccessibleForFree": true,', 1)
    return text


NEWDATA_RE = re.compile(r'<div class="newdata" id="newdata" hidden(?: data-expect="1")?>')
NEWDATA_DAYS = 2      # as the page's renderNewDataBanner: a series first seen under 2 days ago


def mark_newdata_expected(page_html, data, now=None):
    """v1.9.127: the green "Latest:" banner is filled in by the page script after the data loads, which pushed
    the whole page down (desktop CLS 0.19). When this hourly run sees a fresh release, the banner is marked
    data-expect so style.css reserves its row from the first paint; the script then fills it in place, or
    removes the mark if nothing is fresh any more by the time the page is opened."""
    now = now or datetime.now(timezone.utc)
    series = (data or {}).get("series", {})
    fresh = False
    for k, m in ((data or {}).get("new_points_meta") or {}).items():
        try:
            seen = datetime.fromisoformat(str(m.get("first_seen", "")).replace("Z", "+00:00"))
        except ValueError:
            continue
        if k in series and (now - seen).total_seconds() < NEWDATA_DAYS * 86400:
            fresh = True
            break
    tag = '<div class="newdata" id="newdata" hidden' + (' data-expect="1">' if fresh else '>')
    return NEWDATA_RE.sub(tag, page_html, count=1)


def write_country_key_figures(catalogue_by_country, today):
    done = []
    for country, info in sorted(catalogue_by_country.items()):
        cslug = COUNTRIES[country][1]
        rel = f"{cslug}.html"
        path = os.path.join(ROOT, rel)
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            page = f.read()
        name = country_display_name(page, country)
        text = inject_key_figures(page, lambda st: render_key_figures(country, name, cslug, info, st), today)
        text = mark_newdata_expected(text, info["data"])
        write_page(rel, text)
        done.append((country, name, cslug))
    return done


def feed_for(country, name, cslug, info):
    items = []
    for e in info["catalogue"]:
        src = (info["sources"].get(e["key"]) or {}).get("source", "")
        pub, code = kf_publisher(src), short_source(src)[1]
        items.append({"indicator": e["title"], "category": e["m"]["cat"], "key": e["key"],
                      "latest_value": e["pts"][-1][1], "latest_period": e["pts"][-1][0], "period_label": kf_period(country, e),
                      "display": fmt_num(e["pts"][-1][1], e["unit"], e["key"], country), "unit": e["unit"],
                      "frequency": (info["data"]["series"].get(e["key"]) or {}).get("freq", ""),
                      "source": src, "publisher": pub, "series_code": code,
                      "page": f"{SITE_URL}/indicators/{cslug}-{e['m']['slug']}"})
    return {"economy": name, "page": f"{SITE_URL}/{cslug}", "data_checked": info["data"].get("updated"),
            "licence_note": "Figures are republished from the official sources named; cite the source and The Economic Atlas.",
            "indicators": items}


def write_feeds(catalogue_by_country, done):
    os.makedirs(os.path.join(ROOT, "feeds"), exist_ok=True)
    for country, name, cslug in done:
        body = json.dumps(feed_for(country, name, cslug, catalogue_by_country[country]), ensure_ascii=False, indent=1)
        # data_checked moves every run; leave the file alone unless a figure moved
        path = os.path.join(ROOT, "feeds", f"{cslug}.json")
        if os.path.exists(path):
            try:
                old = json.load(open(path, encoding="utf-8"))
                new = json.loads(body)
                if old.get("indicators") == new["indicators"] and old.get("economy") == new["economy"]:
                    continue
            except Exception:
                pass
        with open(path, "w", encoding="utf-8") as f:
            f.write(body + "\n")


def render_llms_txt(done, catalogue_by_country, rankings_meta):
    n_ind = sum(len(catalogue_by_country[c]["catalogue"]) for c, _, _ in done)
    lines = [
        "# The Economic Atlas",
        "",
        f"> Official economic statistics for {len(done)} economies (GDP, growth, inflation, unemployment, interest rates, "
        "trade, public finances and more), republished from the statistics offices, central banks and international "
        "bodies that publish them and refreshed automatically. Data only: no forecasts, commentary or advice.",
        "",
        "Every figure names its source and series code. These are not our numbers: the source is the authority, and "
        "figures can be revised by the publisher. When citing, name the original source and The Economic Atlas, with the page link.",
        "",
        "## How the site is organised",
        "",
        f"- Country pages: {SITE_URL}/<country>, for example {SITE_URL}/uk. Each has a plain-HTML table of its latest figures (id key-figures).",
        f"- Indicator pages ({n_ind}): {SITE_URL}/indicators/<country>-<indicator>, for example {SITE_URL}/indicators/uk-inflation-rate, with the latest value, full history and source.",
        f"- Rankings ({len(rankings_meta)}): {SITE_URL}/rankings, every economy ranked on indicators that compare like for like.",
        f"- Machine-readable latest figures, one JSON file per economy: {SITE_URL}/feeds/<country>.json, for example {SITE_URL}/feeds/uk.json.",
        f"- Methodology by economy: {SITE_URL}/methodology-by-economy",
        f"- Data status (what is current and what is waiting on a publisher): {SITE_URL}/data-status",
        f"- About, sources and how to cite: {SITE_URL}/about",
        "",
        "## Economies",
        "",
    ]
    for country, name, cslug in sorted(done, key=lambda t: t[1]):
        lines.append(f"- [{name}]({SITE_URL}/{cslug}): latest figures as JSON at {SITE_URL}/feeds/{cslug}.json")
    lines += ["", "## Rankings", ""]
    for rk in rankings_meta:
        lines.append(f"- [{rk['title']}]({SITE_URL}/rankings/{rk['slug']})")
    return "\n".join(lines) + "\n"


def write_page(rel, text):
    """Write a generated page; remember it if its content really changed."""
    path = os.path.join(ROOT, rel)
    old = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            old = f.read()
    if old is None or page_signature(old) != page_signature(text):
        CHANGED.add(rel)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def main():
    sources_all = load_json("data-metric-sources.json")
    for d in ("indicators", "embed", "og", "rankings"):
        os.makedirs(os.path.join(ROOT, d), exist_ok=True)

    catalogue_by_country, rank_info, rankings_meta, ranking_pages = build_all(sources_all)

    urls, generated = [], 0
    public_catalogue = {c: v for c, v in catalogue_by_country.items() if c not in PREVIEW}   # v2.0.27
    for country, info in catalogue_by_country.items():
        iso2, cslug = COUNTRIES[country][0], COUNTRIES[country][1]
        n = len(info["catalogue"])
        for entry in info["catalogue"]:
            page_slug, html_out = render_indicator(country, info, entry, rank_info, rankings_meta, n)
            if country in PREVIEW:
                html_out = _preview.mark(html_out)   # v2.0.27: noindex + preview bar, left out of the sitemap below
            write_page(os.path.join("indicators", f"{page_slug}.html"), html_out)
            lp = entry["pts"][-1]
            embed = EMBED_TEMPLATE.format(
                country_name=esc(country), metric_title=esc(entry["title"]),
                latest_str=esc(fmt_num(lp[1], entry["unit"], entry["key"], country)),
                latest_period=esc((fmt_rolling3m if is_rolling3m(country, entry["key"]) else fmt_period_label)(lp[0])), indicator_url=f"{SITE_URL}/indicators/{page_slug}",
                kit_version=KIT_VERSION,
                cfg=json.dumps(dict(dataUrl=f"../{(info['data'].get('_bond_daily_file') if entry['key'] == 'bond_yield_10y' and info['data'].get('_bond_daily_file') else data_file_for(iso2))}",
                                    key=entry["key"], unit=entry["unit"], country=country,
                                    annualise=bool(entry["m"].get("ann")), gdpRaw=country in GDP_RAW_COUNTRIES,
                                    rolling3m=is_rolling3m(country, entry["key"])), ensure_ascii=False))   # v1.9.131
            with open(os.path.join(ROOT, "embed", f"{page_slug}.html"), "w", encoding="utf-8") as f:
                f.write(embed)
            if country not in PREVIEW:
                urls.append(f"{SITE_URL}/indicators/{page_slug}")
            # Embeds are chart widgets for other sites: noindex and out of
            # the sitemap, so search engines rank the indicator page instead.
            generated += 1

    for rk, rows, unranked in ranking_pages:
        write_page(os.path.join("rankings", f"{rk['slug']}.html"),
                   render_ranking(rk, rows, unranked, rankings_meta, public_catalogue))
        urls.append(f"{SITE_URL}/rankings/{rk['slug']}")

    write_page(os.path.join("rankings", "index.html"), render_rankings_index(ranking_pages, rankings_meta))
    write_page("methodology-by-economy.html", render_methodology_page(public_catalogue))
    write_page("data-status.html", render_data_status_page(public_catalogue))
    urls.append(f"{SITE_URL}/rankings")

    for old, new in LEGACY_RANKING_REDIRECTS.items():
        with open(os.path.join(ROOT, f"{old}.html"), "w", encoding="utf-8") as f:
            f.write(legacy_redirect_html(new))

    # the index other scripts read (country pages' tile links, Compare's buttons)
    manifest = {
        "rankings": rankings_meta,
        "indicators": {c: [e["m"]["slug"] for e in info["catalogue"]] for c, info in catalogue_by_country.items()},
        "keys": {c: {e["key"]: e["m"]["slug"] for e in info["catalogue"]} for c, info in catalogue_by_country.items()},
    }
    with open(os.path.join(ROOT, "indicators", "manifest.json"), "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=1)

    today_iso = date.today().isoformat()
    kf_done = write_country_key_figures(catalogue_by_country, today_iso)
    kf_public = [d for d in kf_done if d[0] not in PREVIEW]   # v2.0.27: no feed or llms.txt line for a preview economy
    write_feeds(public_catalogue, kf_public)
    write_page("llms.txt", render_llms_txt(kf_public, public_catalogue, rankings_meta))
    rewrite_sitemap(urls, today_iso)
    print(f"Generated {generated} indicator pages, {generated} embeds and {len(ranking_pages)} rankings.")

if __name__ == "__main__":
    main()
