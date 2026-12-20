"""Goods trade by partner for the v2.0.29 economies (IMF IMTS), shared by
fetch_<cc>_trade_partners.py. Same output as fetch_ru_trade_partners.py.

International sources only: the IMF's International Merchandise Trade
Statistics, annual, US dollars, no key. Exports FOB, imports CIF, as the
IMF records them. Aggregates (G..., GX..., TX...) are left out.

Coverage guard (v2.0.29, 20 Dec 2026): for several economies the IMF's partner
detail adds up to far less than the country's real trade (the United Arab
Emirates' partner exports sum to about half of its merchandise exports;
Kuwait's to about a tenth), so a partner map would mislead. The file is
written only if, for the year used, both flows' partner sums fall within
COVER_LO..COVER_HI of the WTO's annual merchandise totals (World Bank
TX/TM.VAL.MRCH.CD.WT). Otherwise nothing is written and the page keeps
saying "Not yet available".
"""
from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

import requests

UA = {"User-Agent": "economic-atlas/0.1 (+https://theeconomicatlas.com)", "Accept": "text/csv"}
IMTS = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/IMTS/~/"
        "{iso3}.XG_FOB_USD+MG_CIF_USD.*.A")
WB = "https://api.worldbank.org/v2/country/{iso3}/indicator/{code}?format=json&per_page=200"
MIN_PARTNERS = 100
COVER_LO, COVER_HI = 0.85, 1.15

# ISO alpha-3 -> (ISO numeric, display name): the Russia and Costa Rica tables
# (13 Dec 2026), completed from ISO 3166 (pycountry) on 20 Dec 2026.
ISO = {
    "ABW": ("533", "Aruba"),
    "AFG": ("004", "Afghanistan"),
    "AGO": ("024", "Angola"),
    "AIA": ("660", "Anguilla"),
    "ALA": ("248", "Åland Islands"),
    "ALB": ("008", "Albania"),
    "AND": ("020", "Andorra"),
    "ARE": ("784", "United Arab Emirates"),
    "ARG": ("032", "Argentina"),
    "ARM": ("051", "Armenia"),
    "ASM": ("016", "American Samoa"),
    "ATA": ("010", "Antarctica"),
    "ATF": ("260", "French Southern Territories"),
    "ATG": ("028", "Antigua and Barbuda"),
    "AUS": ("036", "Australia"),
    "AUT": ("040", "Austria"),
    "AZE": ("031", "Azerbaijan"),
    "BDI": ("108", "Burundi"),
    "BEL": ("056", "Belgium"),
    "BEN": ("204", "Benin"),
    "BES": ("535", "Bonaire, Sint Eustatius and Saba"),
    "BFA": ("854", "Burkina Faso"),
    "BGD": ("050", "Bangladesh"),
    "BGR": ("100", "Bulgaria"),
    "BHR": ("048", "Bahrain"),
    "BHS": ("044", "Bahamas"),
    "BIH": ("070", "Bosnia and Herzegovina"),
    "BLM": ("652", "Saint Barthélemy"),
    "BLR": ("112", "Belarus"),
    "BLZ": ("084", "Belize"),
    "BMU": ("060", "Bermuda"),
    "BOL": ("068", "Bolivia"),
    "BRA": ("076", "Brazil"),
    "BRB": ("052", "Barbados"),
    "BRN": ("096", "Brunei"),
    "BTN": ("064", "Bhutan"),
    "BVT": ("074", "Bouvet Island"),
    "BWA": ("072", "Botswana"),
    "CAF": ("140", "Central African Republic"),
    "CAN": ("124", "Canada"),
    "CCK": ("166", "Cocos (Keeling) Islands"),
    "CHE": ("756", "Switzerland"),
    "CHL": ("152", "Chile"),
    "CHN": ("156", "China"),
    "CIV": ("384", "Côte d'Ivoire"),
    "CMR": ("120", "Cameroon"),
    "COD": ("180", "DR Congo"),
    "COG": ("178", "Congo"),
    "COK": ("184", "Cook Islands"),
    "COL": ("170", "Colombia"),
    "COM": ("174", "Comoros"),
    "CPV": ("132", "Cabo Verde"),
    "CRI": ("188", "Costa Rica"),
    "CUB": ("192", "Cuba"),
    "CUW": ("531", "Curaçao"),
    "CXR": ("162", "Christmas Island"),
    "CYM": ("136", "Cayman Islands"),
    "CYP": ("196", "Cyprus"),
    "CZE": ("203", "Czechia"),
    "DEU": ("276", "Germany"),
    "DJI": ("262", "Djibouti"),
    "DMA": ("212", "Dominica"),
    "DNK": ("208", "Denmark"),
    "DOM": ("214", "Dominican Republic"),
    "DZA": ("012", "Algeria"),
    "ECU": ("218", "Ecuador"),
    "EGY": ("818", "Egypt"),
    "ERI": ("232", "Eritrea"),
    "ESH": ("732", "Western Sahara"),
    "ESP": ("724", "Spain"),
    "EST": ("233", "Estonia"),
    "ETH": ("231", "Ethiopia"),
    "FIN": ("246", "Finland"),
    "FJI": ("242", "Fiji"),
    "FLK": ("238", "Falkland Islands (Malvinas)"),
    "FRA": ("250", "France"),
    "FRO": ("234", "Faroe Islands"),
    "FSM": ("583", "Micronesia"),
    "GAB": ("266", "Gabon"),
    "GBR": ("826", "United Kingdom"),
    "GEO": ("268", "Georgia"),
    "GGY": ("831", "Guernsey"),
    "GHA": ("288", "Ghana"),
    "GIB": ("292", "Gibraltar"),
    "GIN": ("324", "Guinea"),
    "GLP": ("312", "Guadeloupe"),
    "GMB": ("270", "Gambia"),
    "GNB": ("624", "Guinea-Bissau"),
    "GNQ": ("226", "Equatorial Guinea"),
    "GRC": ("300", "Greece"),
    "GRD": ("308", "Grenada"),
    "GRL": ("304", "Greenland"),
    "GTM": ("320", "Guatemala"),
    "GUF": ("254", "French Guiana"),
    "GUM": ("316", "Guam"),
    "GUY": ("328", "Guyana"),
    "HKG": ("344", "Hong Kong"),
    "HMD": ("334", "Heard Island and McDonald Islands"),
    "HND": ("340", "Honduras"),
    "HRV": ("191", "Croatia"),
    "HTI": ("332", "Haiti"),
    "HUN": ("348", "Hungary"),
    "IDN": ("360", "Indonesia"),
    "IMN": ("833", "Isle of Man"),
    "IND": ("356", "India"),
    "IOT": ("086", "British Indian Ocean Territory"),
    "IRL": ("372", "Ireland"),
    "IRN": ("364", "Iran"),
    "IRQ": ("368", "Iraq"),
    "ISL": ("352", "Iceland"),
    "ISR": ("376", "Israel"),
    "ITA": ("380", "Italy"),
    "JAM": ("388", "Jamaica"),
    "JEY": ("832", "Jersey"),
    "JOR": ("400", "Jordan"),
    "JPN": ("392", "Japan"),
    "KAZ": ("398", "Kazakhstan"),
    "KEN": ("404", "Kenya"),
    "KGZ": ("417", "Kyrgyzstan"),
    "KHM": ("116", "Cambodia"),
    "KIR": ("296", "Kiribati"),
    "KNA": ("659", "Saint Kitts and Nevis"),
    "KOR": ("410", "South Korea"),
    "KWT": ("414", "Kuwait"),
    "LAO": ("418", "Laos"),
    "LBN": ("422", "Lebanon"),
    "LBR": ("430", "Liberia"),
    "LBY": ("434", "Libya"),
    "LCA": ("662", "Saint Lucia"),
    "LIE": ("438", "Liechtenstein"),
    "LKA": ("144", "Sri Lanka"),
    "LSO": ("426", "Lesotho"),
    "LTU": ("440", "Lithuania"),
    "LUX": ("442", "Luxembourg"),
    "LVA": ("428", "Latvia"),
    "MAC": ("446", "Macao"),
    "MAF": ("663", "Saint Martin (French part)"),
    "MAR": ("504", "Morocco"),
    "MCO": ("492", "Monaco"),
    "MDA": ("498", "Moldova"),
    "MDG": ("450", "Madagascar"),
    "MDV": ("462", "Maldives"),
    "MEX": ("484", "Mexico"),
    "MHL": ("584", "Marshall Islands"),
    "MKD": ("807", "North Macedonia"),
    "MLI": ("466", "Mali"),
    "MLT": ("470", "Malta"),
    "MMR": ("104", "Myanmar"),
    "MNE": ("499", "Montenegro"),
    "MNG": ("496", "Mongolia"),
    "MNP": ("580", "Northern Mariana Islands"),
    "MOZ": ("508", "Mozambique"),
    "MRT": ("478", "Mauritania"),
    "MSR": ("500", "Montserrat"),
    "MTQ": ("474", "Martinique"),
    "MUS": ("480", "Mauritius"),
    "MWI": ("454", "Malawi"),
    "MYS": ("458", "Malaysia"),
    "MYT": ("175", "Mayotte"),
    "NAM": ("516", "Namibia"),
    "NCL": ("540", "New Caledonia"),
    "NER": ("562", "Niger"),
    "NFK": ("574", "Norfolk Island"),
    "NGA": ("566", "Nigeria"),
    "NIC": ("558", "Nicaragua"),
    "NIU": ("570", "Niue"),
    "NLD": ("528", "Netherlands"),
    "NOR": ("578", "Norway"),
    "NPL": ("524", "Nepal"),
    "NRU": ("520", "Nauru"),
    "NZL": ("554", "New Zealand"),
    "OMN": ("512", "Oman"),
    "PAK": ("586", "Pakistan"),
    "PAN": ("591", "Panama"),
    "PCN": ("612", "Pitcairn"),
    "PER": ("604", "Peru"),
    "PHL": ("608", "Philippines"),
    "PLW": ("585", "Palau"),
    "PNG": ("598", "Papua New Guinea"),
    "POL": ("616", "Poland"),
    "PRI": ("630", "Puerto Rico"),
    "PRK": ("408", "North Korea"),
    "PRT": ("620", "Portugal"),
    "PRY": ("600", "Paraguay"),
    "PSE": ("275", "Palestine, State of"),
    "PYF": ("258", "French Polynesia"),
    "QAT": ("634", "Qatar"),
    "REU": ("638", "Réunion"),
    "ROU": ("642", "Romania"),
    "RUS": ("643", "Russia"),
    "RWA": ("646", "Rwanda"),
    "SAU": ("682", "Saudi Arabia"),
    "SDN": ("729", "Sudan"),
    "SEN": ("686", "Senegal"),
    "SGP": ("702", "Singapore"),
    "SGS": ("239", "South Georgia and the South Sandwich Islands"),
    "SHN": ("654", "Saint Helena, Ascension and Tristan da Cunha"),
    "SJM": ("744", "Svalbard and Jan Mayen"),
    "SLB": ("090", "Solomon Islands"),
    "SLE": ("694", "Sierra Leone"),
    "SLV": ("222", "El Salvador"),
    "SMR": ("674", "San Marino"),
    "SOM": ("706", "Somalia"),
    "SPM": ("666", "Saint Pierre and Miquelon"),
    "SRB": ("688", "Serbia"),
    "SSD": ("728", "South Sudan"),
    "STP": ("678", "Sao Tome and Principe"),
    "SUR": ("740", "Suriname"),
    "SVK": ("703", "Slovakia"),
    "SVN": ("705", "Slovenia"),
    "SWE": ("752", "Sweden"),
    "SWZ": ("748", "Eswatini"),
    "SXM": ("534", "Sint Maarten (Dutch part)"),
    "SYC": ("690", "Seychelles"),
    "SYR": ("760", "Syria"),
    "TCA": ("796", "Turks and Caicos Islands"),
    "TCD": ("148", "Chad"),
    "TGO": ("768", "Togo"),
    "THA": ("764", "Thailand"),
    "TJK": ("762", "Tajikistan"),
    "TKL": ("772", "Tokelau"),
    "TKM": ("795", "Turkmenistan"),
    "TLS": ("626", "Timor-Leste"),
    "TON": ("776", "Tonga"),
    "TTO": ("780", "Trinidad and Tobago"),
    "TUN": ("788", "Tunisia"),
    "TUR": ("792", "Türkiye"),
    "TUV": ("798", "Tuvalu"),
    "TWN": ("158", "Taiwan"),
    "TZA": ("834", "Tanzania"),
    "UGA": ("800", "Uganda"),
    "UKR": ("804", "Ukraine"),
    "UMI": ("581", "United States Minor Outlying Islands"),
    "URY": ("858", "Uruguay"),
    "USA": ("840", "United States"),
    "UZB": ("860", "Uzbekistan"),
    "VAT": ("336", "Holy See"),
    "VCT": ("670", "Saint Vincent and the Grenadines"),
    "VEN": ("862", "Venezuela"),
    "VGB": ("092", "Virgin Islands, British"),
    "VIR": ("850", "Virgin Islands, U.S."),
    "VNM": ("704", "Vietnam"),
    "VUT": ("548", "Vanuatu"),
    "WLF": ("876", "Wallis and Futuna"),
    "WSM": ("882", "Samoa"),
    "YEM": ("887", "Yemen"),
    "ZAF": ("710", "South Africa"),
    "ZMB": ("894", "Zambia"),
    "ZWE": ("716", "Zimbabwe")
}


def wto_totals(iso3: str) -> dict:
    out = {}
    for flow, code in (("XG_FOB_USD", "TX.VAL.MRCH.CD.WT"), ("MG_CIF_USD", "TM.VAL.MRCH.CD.WT")):
        r = requests.get(WB.format(iso3=iso3, code=code), timeout=60, headers={"User-Agent": UA["User-Agent"]})
        r.raise_for_status()
        p = r.json()
        out[flow] = {str(d["date"]): float(d["value"]) for d in (p[1] or []) if d.get("value") is not None}
    return out


def build(iso3: str, name: str, rows: list, wto: dict) -> dict | None:
    flows: dict = {}
    for row in rows:
        try:
            v = float(row.get("OBS_VALUE") or "")
        except ValueError:
            continue
        code = row.get("COUNTERPART_COUNTRY", "")
        if not (len(code) == 3 and code.isalpha()):   # G001 world, G200 regions, TX899 not specified
            continue
        flows.setdefault(row["TIME_PERIOD"], {}).setdefault(row["INDICATOR"], {})[code] = v
    years = sorted(y for y, f in flows.items()
                   if len(f.get("XG_FOB_USD", {})) >= MIN_PARTNERS and len(f.get("MG_CIF_USD", {})) >= MIN_PARTNERS)
    if not years:
        print("FAIL  imts  no year with both flows for enough partners")
        return None
    year = years[-1]
    for flow in ("XG_FOB_USD", "MG_CIF_USD"):
        tot = wto[flow].get(year)
        cov = sum(v for c, v in flows[year][flow].items() if c in ISO) / tot if tot else None
        if cov is None or not COVER_LO <= cov <= COVER_HI:
            print(f"FAIL  imts  {year} {flow}: partner sum is "
                  + (f"{cov:.0%}" if cov is not None else "unmeasurable (no WTO total)")
                  + f" of the WTO total, outside {COVER_LO:.0%}-{COVER_HI:.0%}")
            return None
        print(f"  ok  imts  {year} {flow}: partner sum {cov:.0%} of the WTO total")
    exp, imp = flows[year]["XG_FOB_USD"], flows[year]["MG_CIF_USD"]
    skipped, partners = [], []
    for code in sorted(set(exp) | set(imp)):
        if code not in ISO:
            skipped.append(code)
            continue
        e, i = exp.get(code, 0.0), imp.get(code, 0.0)
        if e + i <= 0:
            continue
        num, nm = ISO[code]
        partners.append({"name": nm, "code": num, "exports_usd": round(e, 0), "imports_usd": round(i, 0),
                         "value_usd": round(e + i, 0)})
    if skipped:
        print(f"  [imts] skipped codes with no ISO entry: {', '.join(skipped)}")
    te = sum(p["exports_usd"] for p in partners)
    ti = sum(p["imports_usd"] for p in partners)
    tt = te + ti
    for p in partners:
        p["share_pct"] = round(p["value_usd"] / tt * 100, 1) if tt else 0.0
        p["export_share_pct"] = round(p["exports_usd"] / te * 100, 1) if te else 0.0
        p["import_share_pct"] = round(p["imports_usd"] / ti * 100, 1) if ti else 0.0
    partners.sort(key=lambda p: p["value_usd"], reverse=True)
    return {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "period": year, "reporter": name,
            "currency": "USD", "source": "IMF International Merchandise Trade Statistics (IMTS)", "partners": partners}


def run(iso3: str, name: str, out_file: str) -> int:
    try:
        r = requests.get(IMTS.format(iso3=iso3), headers=UA, timeout=180)
        print(f"  [imf] IMTS {iso3} status={r.status_code}")
        r.raise_for_status()
        rows = list(csv.DictReader(io.StringIO(r.text)))
        wto = wto_totals(iso3)
    except Exception as exc:
        print(f"FAIL  imts  {exc}: leaving any previous file in place")
        return 0
    out = build(iso3, name, rows, wto)
    if out is None:
        print(f"Not written: {out_file} (any previous file left in place)")
        return 0
    with open(out_file, "w") as f:
        json.dump(out, f)
    print(f"\nWrote {out_file} with {len(out['partners'])} partners, period {out['period']}.")
    return 0
