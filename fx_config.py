"""
One place that says, for every country page, which exchange rates it shows
and how each is written. Used by fetch_fx_daily.py (builds the data) and
generate_indicator_pages.py (builds the exchange-rate indicator pages), so
the two can never disagree about a symbol, a unit or which way a rate runs.

Convention (v1.6.16): every rate is quoted as dollars, euros or pounds per
unit of the HOME currency, so a rising number always means a stronger home
currency. Where one unit is worth a tiny amount, the rate is given per a
round number of units instead ("$0.64 per ¥100"), fixed per currency so the
label never changes as the rate moves.
"""

# Federal Reserve H.10 daily series on FRED. "usd_per_unit" says which way
# the Fed publishes it: True = US$ per 1 unit (EUR, GBP, AUD), False = units
# per US$1 (everything else).
H10 = {
    "EUR": ("DEXUSEU", True), "GBP": ("DEXUSUK", True), "AUD": ("DEXUSAL", True),
    "CAD": ("DEXCAUS", False), "JPY": ("DEXJPUS", False), "BRL": ("DEXBZUS", False),
    "CHF": ("DEXSZUS", False), "DKK": ("DEXDNUS", False), "INR": ("DEXINUS", False),
    "KRW": ("DEXKOUS", False), "MXN": ("DEXMXUS", False), "NOK": ("DEXNOUS", False),
    "SEK": ("DEXSDUS", False), "SGD": ("DEXSIUS", False), "THB": ("DEXTHUS", False),
    "CNY": ("DEXCHUS", False),
    "ZAR": ("DEXSFUS", False),
    "MYR": ("DEXMAUS", False),
    "NZD": ("DEXUSNZ", True),
    "TWD": ("DEXTAUS", False),
    "HKD": ("DEXHKUS", False),
}

# Currencies with no free official daily or monthly series: World Bank
# PA.NUS.FCRF annual average, read from the country's own data file
# (fx_to_usd, local currency per US$).
ANNUAL = {"ARS", "CLP", "COP", "IDR", "ILS", "MAD", "PLN", "TRY", "CZK", "HUF", "RON", "SAR", "PHP", "VND", "NGN", "EGP", "PEN", "ISK", "PKR", "RUB", "CRC", "UAH", "BDT", "KES", "AED", "KZT", "DZD", "QAR", "KWD", "ETB", "DOP", "GHS", "GTQ", "UZS", "OMR", "AOA", "LKR", "RSD", "XOF", "TZS", "UYU", "AZN", "UGX", "JOD", "TND", "PYG", "BHD", "NPR", "HNL", "GEL", "BAM", "ZMW", "ALL", "AMD", "MNT", "JMD", "MKD", "CUP"}

SYMBOL = {"USD": "$", "EUR": "\u20ac", "GBP": "\u00a3", "JPY": "\u00a5", "CAD": "C$", "AUD": "A$",
          "MXN": "MX$", "BRL": "R$", "SGD": "S$", "INR": "\u20b9", "KRW": "\u20a9", "IDR": "Rp",
          "ILS": "\u20aa", "ZAR": "R", "CNY": "CN\u00a5",
          "THB": "\u0e3f", "TRY": "\u20ba", "ARS": "AR$", "CLP": "CLP$", "COP": "COL$", "MYR": "RM", "NZD": "NZ$", "PHP": "\u20b1", "TWD": "NT$", "VND": "\u20ab", "NGN": "\u20a6", "EGP": "E\u00a3", "PEN": "S/", "HKD": "HK$", "PKR": "Rs", "RUB": "\u20bd", "CRC": "\u20a1", "UAH": "\u20b4", "BDT": "\u09f3", "KES": "KSh", "AED": "AED", "KZT": "\u20b8", "DZD": "DA", "QAR": "QR", "KWD": "KD", "ETB": "Br", "DOP": "RD$", "GHS": "GH\u20b5", "GTQ": "Q", "UZS": "so\u02bbm", "OMR": "RO", "AOA": "Kz", "LKR": "Rs", "RSD": "RSD", "XOF": "CFA", "TZS": "TSh", "UYU": "$U", "AZN": "\u20bc", "UGX": "USh", "JOD": "JD", "TND": "DT", "PYG": "\u20b2", "BHD": "BD", "NPR": "Rs", "HNL": "L", "GEL": "\u20be", "BAM": "KM", "ZMW": "ZK", "ALL": "Lek", "AMD": "\u058f", "MNT": "\u20ae", "JMD": "J$", "MKD": "MKD"}
NAME = {"USD": "US dollar", "EUR": "euro", "GBP": "pound", "JPY": "yen", "CAD": "Canadian dollar",
        "AUD": "Australian dollar", "MXN": "Mexican peso", "BRL": "Brazilian real", "SGD": "Singapore dollar",
        "INR": "Indian rupee", "KRW": "South Korean won", "IDR": "Indonesian rupiah", "ILS": "Israeli shekel",
        "ZAR": "South African rand", "CHF": "Swiss franc", "DKK": "Danish krone", "SEK": "Swedish krona",
        "NOK": "Norwegian krone", "PLN": "Polish zloty", "MAD": "Moroccan dirham", "THB": "Thai baht",
        "ARS": "Argentine peso", "CLP": "Chilean peso", "COP": "Colombian peso", "TRY": "Turkish lira",
        "CNY": "Chinese yuan",
        "MYR": "Malaysian ringgit",
        "NZD": "New Zealand dollar",
        "CZK": "Czech koruna",
        "HUF": "Hungarian forint",
        "RON": "Romanian leu",
        "SAR": "Saudi riyal",
        "PHP": "Philippine peso",
        "TWD": "New Taiwan dollar",
        "VND": "Vietnamese dong",
        "NGN": "Nigerian naira",
        "EGP": "Egyptian pound",
        "PEN": "Peruvian sol",
        "HKD": "Hong Kong dollar",
        "ISK": "Icelandic krona",
        "PKR": "Pakistani rupee",
        "RUB": "Russian rouble",
        "CRC": "Costa Rican col\u00f3n",
        "UAH": "Ukrainian hryvnia",
        "BDT": "Bangladeshi taka",
        "KES": "Kenyan shilling",
        "AED": "UAE dirham",
        "KZT": "Kazakh tenge",
        "DZD": "Algerian dinar",
        "QAR": "Qatari riyal",
        "KWD": "Kuwaiti dinar",
        "ETB": "Ethiopian birr",
        "DOP": "Dominican peso",
        "GHS": "Ghanaian cedi",
        "GTQ": "Guatemalan quetzal",
        "UZS": "Uzbek som",
        "OMR": "Omani rial",
        "AOA": "Angolan kwanza",
        "LKR": "Sri Lankan rupee",
        "RSD": "Serbian dinar",
        "XOF": "West African CFA franc",
        "TZS": "Tanzanian shilling",
        "UYU": "Uruguayan peso",
        "AZN": "Azerbaijani manat",
        "UGX": "Ugandan shilling",
        "JOD": "Jordanian dinar",
        "TND": "Tunisian dinar",
        "PYG": "Paraguayan guaran\u00ed",
        "BHD": "Bahraini dinar",
        "NPR": "Nepalese rupee",
        "HNL": "Honduran lempira",
        "GEL": "Georgian lari",
        "BAM": "Bosnian convertible mark",
        "ZMW": "Zambian kwacha",
        "ALL": "Albanian lek",
        "AMD": "Armenian dram",
        "MNT": "Mongolian tugrik",
        "JMD": "Jamaican dollar",
        "MKD": "Macedonian denar",
        "CUP": "Cuban peso"}
QUOTE_NAME = {"USD": "US dollars", "EUR": "euros", "GBP": "pounds"}

# Units of home currency per quoted figure, where one unit is worth very little.
SCALE = {"JPY": 100, "INR": 100, "HUF": 100, "THB": 100, "TRY": 100, "KRW": 1000, "ARS": 1000,
         "CLP": 1000, "COP": 1000, "IDR": 10000, "PHP": 100, "TWD": 100, "VND": 10000, "NGN": 1000, "EGP": 100, "ISK": 100, "PKR": 100, "RUB": 100, "CRC": 1000, "UAH": 100, "BDT": 100, "KES": 100, "KZT": 1000, "DZD": 100, "ETB": 100, "DOP": 100, "UZS": 10000, "AOA": 1000, "LKR": 100, "RSD": 100, "XOF": 1000, "TZS": 1000, "UYU": 100, "UGX": 10000, "PYG": 10000, "NPR": 100, "HNL": 100, "ZMW": 100, "ALL": 100, "AMD": 1000, "MNT": 10000, "JMD": 100, "MKD": 100}

# Where a currency was redenominated or replaced after hyperinflation, the
# World Bank still reports the whole history in today's units, so the early
# years run to absurd sizes ($72 trillion per ARS 1,000 in 1963) and flatten
# everything since. Charts start when the current currency began; the
# figures themselves are untouched and the chart description says why.
# v1.8.4: where the Dollarise view can start earlier than the Markets FX chart.
# Only for a currency whose earlier years the World Bank already restates in
# today's units, so every converted figure is valid; the Markets chart keeps
# SERIES_START because the currency's own value in dollars spans orders of
# magnitude. Turkey: PA.NUS.FCRF and Turkstat's GDP are both in new lira
# (1 TRY = 1,000,000 old lira) back to 1995, and the lira was a market rate
# (managed until it floated in February 2001), so 1995 to 2004 convert
# correctly; a 2005 floor dropped them for chart-scaling reasons only.
DOLLARISE_START = {
    "TRY": ("1995", "Turkstat's GDP and the World Bank rate, both restated in new lira"),
}

SERIES_START = {
    "ARS": ("1992", "the current peso, introduced in 1992"),
    "CLP": ("1976", "the current peso, reintroduced in 1975"),
    "ILS": ("1986", "the new shekel, introduced in 1985"),
    "PLN": ("1995", "the redenominated zloty of 1995"),
    "TRY": ("2005", "the new lira of 2005"),
    # v1.7.51: Vietnam ran multiple official rates until the March 1989
    # reform; the World Bank figures for 1983 to 1988 (1.0 to 612 dong per
    # US$) are not market rates and pushed the axis to $10,000 per 10,000 dong.
    "VND": ("1989", "the unified exchange rate of the 1989 reform",
            "earlier official rates were not market rates"),
    # v1.7.53 (run 1 audit, 12 Oct 2026): the naira was fixed until 1986 and
    # held at 21.9 per US$ from 1994 to 1998 while the market rate was far
    # weaker; the official and market rates were unified in 1999.
    "NGN": ("1999", "the unified exchange rate of 1999",
            "earlier official rates were fixed, not market rates"),
    # The pound was administratively fixed (0.7 per US$ through the 1980s)
    # until the rates were unified in 1991.
    "EGP": ("1991", "the unified exchange rate of 1991",
            "earlier official rates were fixed, not market rates"),
    # v1.7.57 (live review, 16 Oct 2026): the three World Bank-annual pages
    # added in v1.7.56 were missing here, so their Markets charts ran back
    # into older units (Peru: $10,000 per S/1 in 1988) and flattened every
    # year since. Each start matches the page's own fx_to_usd floor;
    # tools/fx_floor_gate.py now checks the two agree.
    "PEN": ("1991", "the sol, introduced in 1991",
            "earlier years are in intis, restated in today's soles"),
    "ISK": ("1981", "the new krona of 1981",
            "earlier years are in old kronur, 100 to one new krona"),
    "PKR": ("1982", "the managed float of January 1982",
            "earlier official rates were fixed, not market rates"),
    # v2.0.28: the World Bank series restates pre-1998 roubles (1,000 old to
    # one new) and the early 1990s rates span orders of magnitude.
    "RUB": ("1996", "the rouble from 1996",
            "earlier years were redenominated in 1998 and span orders of magnitude"),
    # v2.0.29 (20 Dec 2026): each start matches the page's fx_to_usd floor.
    "UAH": ("1996", "the hryvnia, introduced in 1996",
            "earlier years are in karbovanets, restated in today's hryvnias"),
    "KZT": ("1994", "the tenge, introduced in November 1993",
            "earlier years are restated from roubles"),
    "KWD": ("1992", "1992",
            "there are no figures for 1990 and 1991, during and after the Iraqi invasion"),
    "GHS": ("2000", "2000",
            "earlier years span orders of magnitude after the 1980s and 1990s inflation"),
    "UZS": ("2018", "the unified exchange rate of September 2017",
            "earlier official rates were not market rates"),
    "AOA": ("2000", "the kwanza of December 1999",
            "earlier years are restated from older kwanzas and span orders of magnitude"),
    # v2.0.31
    "AED": ("1973", "the dirham, introduced in 1973", "earlier World Bank years are for the currency used before"),
    "QAR": ("1973", "the Qatari riyal, introduced in 1973", "earlier World Bank years are for the currency used before"),
    "OMR": ("1970", "the rial, introduced in 1970", "earlier World Bank years are for the currency used before"),
    # v2.0.36 (22 Dec 2026): each start matches the page's fx_to_usd floor.
    "RSD": ("2001", "the unified exchange rate of late 2000", "earlier official rates were not market rates"),
    "TZS": ("1994", "the market-based exchange rate introduced in 1993", "earlier official rates were not market rates"),
    "UYU": ("1993", "the current peso, introduced in 1993", "earlier years are restated from older pesos"),
    "AZN": ("1996", "the end of the early 1990s inflation", "earlier years span orders of magnitude"),
    "UGX": ("1994", "the market-based exchange rate introduced in 1993", "earlier years span orders of magnitude"),
    "PYG": ("1990", "the unified exchange rate of the 1989 reform", "earlier official rates were fixed, not market rates"),
    "HNL": ("2000", "market rates", "the World Bank's figures for the 1990s are not market rates"),
    "GEL": ("1996", "the lari, introduced in October 1995", "1996 is its first full year"),
    "BAM": ("1998", "the convertible mark, introduced in 1998", "there are no earlier rates for it"),
    "ZMW": ("1995", "the years after the high inflation of the early 1990s", "earlier years span orders of magnitude"),
    "ALL": ("1993", "the floating exchange rate of 1992", "earlier official rates were not market rates"),
    "AMD": ("1995", "the dram, introduced in November 1993", "1994 was a year of very high inflation"),
    "MNT": ("1994", "the floating exchange rate of 1993", "earlier official rates were not market rates"),
    "JMD": ("1992", "the exchange rate freed in September 1991", "earlier official rates were not market rates"),
    "MKD": ("1994", "the denar as redenominated in 1993", "earlier years are restated from the older denar"),
}

EURO_MEMBERS = {"Austria", "France", "Germany", "Ireland", "Italy", "Netherlands", "Spain", "Belgium", "Portugal", "Finland", "Greece", "Slovakia", "Croatia", "Bulgaria", "Lithuania", "Estonia", "Latvia", "Slovenia", "Luxembourg", "Cyprus", "Malta"}

# country -> (home currency, data-file suffix, quote currencies in display order)
COUNTRY_FX = {
    "UK": ("GBP", "uk", ["USD", "EUR"]),
    "US": ("USD", "us", ["EUR", "GBP"]),
    "Eurozone": ("EUR", "ez", ["USD", "GBP"]),
    "Austria": ("EUR", "at", ["USD", "GBP"]), "France": ("EUR", "fr", ["USD", "GBP"]),
    "Germany": ("EUR", "de", ["USD", "GBP"]), "Ireland": ("EUR", "ie", ["USD", "GBP"]),
    "Italy": ("EUR", "it", ["USD", "GBP"]), "Netherlands": ("EUR", "nl", ["USD", "GBP"]),
    "Spain": ("EUR", "es", ["USD", "GBP"]),
    "Switzerland": ("CHF", "ch", ["EUR", "USD"]), "Denmark": ("DKK", "dk", ["EUR", "USD"]),
    "Sweden": ("SEK", "se", ["EUR", "USD"]), "Norway": ("NOK", "no", ["EUR", "USD"]),
    "Poland": ("PLN", "pl", ["EUR", "USD"]), "Morocco": ("MAD", "ma", ["EUR", "USD"]),
    "Japan": ("JPY", "jp", ["USD"]), "Canada": ("CAD", "ca", ["USD"]), "Australia": ("AUD", "au", ["USD"]),
    "Mexico": ("MXN", "mx", ["USD"]), "Brazil": ("BRL", "br", ["USD"]), "India": ("INR", "in", ["USD"]),
    "South Korea": ("KRW", "kr", ["USD"]), "Singapore": ("SGD", "sg", ["USD"]), "Thailand": ("THB", "th", ["USD"]),
    "China": ("CNY", "cn", ["USD"]),
    "South Africa": ("ZAR", "za", ["USD"]), "Argentina": ("ARS", "ar", ["USD"]), "Chile": ("CLP", "cl", ["USD"]),
    "Colombia": ("COP", "co", ["USD"]), "Indonesia": ("IDR", "id", ["USD"]), "Israel": ("ILS", "il", ["USD"]),
    "Turkey": ("TRY", "tr", ["USD"]),
    "Malaysia": ("MYR", "my", ["USD"]),
    "New Zealand": ("NZD", "nz", ["USD"]),
    "Belgium": ("EUR", "be", ["USD", "GBP"]),
    "Portugal": ("EUR", "pt", ["USD", "GBP"]),
    "Finland": ("EUR", "fi", ["USD", "GBP"]),
    "Greece": ("EUR", "gr", ["USD", "GBP"]),
    "Czechia": ("CZK", "cz", ["EUR", "USD"]),
    "Hungary": ("HUF", "hu", ["EUR", "USD"]),
    "Romania": ("RON", "ro", ["EUR", "USD"]),
    "Saudi Arabia": ("SAR", "sa", ["USD"]),
    "Slovakia": ("EUR", "sk", ["USD", "GBP"]),
    "Croatia": ("EUR", "hr", ["USD", "GBP"]),
    "Bulgaria": ("EUR", "bg", ["USD", "GBP"]),
    "Lithuania": ("EUR", "lt", ["USD", "GBP"]),
    "Estonia": ("EUR", "ee", ["USD", "GBP"]),
    "Latvia": ("EUR", "lv", ["USD", "GBP"]),
    "Slovenia": ("EUR", "si", ["USD", "GBP"]),
    "Luxembourg": ("EUR", "lu", ["USD", "GBP"]),
    "Cyprus": ("EUR", "cy", ["USD", "GBP"]),
    "Malta": ("EUR", "mt", ["USD", "GBP"]),
    "Philippines": ("PHP", "ph", ["USD"]),
    "Taiwan": ("TWD", "tw", ["USD"]),
    "Vietnam": ("VND", "vn", ["USD"]),
    "Nigeria": ("NGN", "ng", ["USD"]),
    "Egypt": ("EGP", "eg", ["USD"]),
    "Peru": ("PEN", "pe", ["USD"]),
    "Hong Kong": ("HKD", "hk", ["USD"]),
    "Iceland": ("ISK", "is", ["USD"]),
    "Pakistan": ("PKR", "pk", ["USD"]),
    "Russia": ("RUB", "ru", ["USD"]),
    "Costa Rica": ("CRC", "cr", ["USD"]),
    "Ukraine": ("UAH", "ua", ["USD"]),
    "Bangladesh": ("BDT", "bd", ["USD"]),
    "Kenya": ("KES", "ke", ["USD"]),
    "United Arab Emirates": ("AED", "ae", ["USD"]),
    "Kazakhstan": ("KZT", "kz", ["USD"]),
    "Algeria": ("DZD", "dz", ["USD"]),
    "Qatar": ("QAR", "qa", ["USD"]),
    "Kuwait": ("KWD", "kw", ["USD"]),
    "Ethiopia": ("ETB", "et", ["USD"]),
    "Dominican Republic": ("DOP", "do", ["USD"]),
    "Ghana": ("GHS", "gh", ["USD"]),
    "Guatemala": ("GTQ", "gt", ["USD"]),
    "Uzbekistan": ("UZS", "uz", ["USD"]),
    "Oman": ("OMR", "om", ["USD"]),
    "Angola": ("AOA", "ao", ["USD"]),
    "Sri Lanka": ("LKR", "lk", ["USD"]),
    "Serbia": ("RSD", "rs", ["USD"]),
    "C\u00f4te d'Ivoire": ("XOF", "ci", ["USD"]),
    "Tanzania": ("TZS", "tz", ["USD"]),
    "Uruguay": ("UYU", "uy", ["USD"]),
    "Azerbaijan": ("AZN", "az", ["USD"]),
    "Uganda": ("UGX", "ug", ["USD"]),
    "Jordan": ("JOD", "jo", ["USD"]),
    "Tunisia": ("TND", "tn", ["USD"]),
    "Paraguay": ("PYG", "py", ["USD"]),
    "Bahrain": ("BHD", "bh", ["USD"]),
    "Nepal": ("NPR", "np", ["USD"]),
    "Honduras": ("HNL", "hn", ["USD"]),
    "Georgia": ("GEL", "ge", ["USD"]),
    "Bosnia and Herzegovina": ("BAM", "ba", ["USD"]),
    "Zambia": ("ZMW", "zm", ["USD"]),
    "Albania": ("ALL", "al", ["USD"]),
    "Armenia": ("AMD", "am", ["USD"]),
    "Mongolia": ("MNT", "mn", ["USD"]),
    "Jamaica": ("JMD", "jm", ["USD"]),
    "North Macedonia": ("MKD", "mk", ["USD"]),
    "Cuba": ("CUP", "cu", []),
}

NBSP = "\u00a0"


def home_unit(code):
    """How one quoted lot of the home currency is written: '£1', '¥100', 'CHF 1'."""
    n = SCALE.get(code, 1)
    num = f"{n:,}"
    sym = SYMBOL.get(code)
    return (sym + num) if sym else (code + NBSP + num)


def quote_symbol(quote, home):
    """'$' normally, 'US$' when the home currency is itself a dollar or peso-$."""
    s = SYMBOL[quote]
    if quote == "USD" and "$" in (SYMBOL.get(home) or ""):
        return "US$"
    return s


def pair_key(home, quote):
    return f"fx_{home.lower()}_{quote.lower()}"


def data_file(suffix):
    return f"data-{suffix}.json"


def fx_file(suffix):
    return f"data-fx-{suffix}.json"
