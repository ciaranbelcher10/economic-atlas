"""Fetch Russia's goods trade by partner from the IMF and write
data-ru-trade-partners.json, consumed by the trade partner map on russia.html.

International sources only (decision of 26 Nov 2026): the IMF's
International Merchandise Trade Statistics (IMTS), annual, US dollars, no API
key. Exports are FOB, imports CIF, as the IMF records them. Since 2022 the
IMF's figures for Russia rest largely on partner-reported (mirror) data; the
page says so. Aggregates (codes beginning G, GX or TX) are left out, and so
are historical economies with no ISO code (ANT, CSK, SCG, YUG).

Run:  python3 fetch_ru_trade_partners.py
Same output format as the Comtrade fetchers (fetch_pk_trade_partners.py).
"""
from __future__ import annotations

import csv
import io
import json
import sys
from datetime import datetime, timezone

import requests

URL = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/IMTS/~/"
       "RUS.XG_FOB_USD+MG_CIF_USD.*.A")
OUT_FILE = "data-ru-trade-partners.json"
UA = {"User-Agent": "economic-atlas/0.1 (+https://theeconomicatlas.com)", "Accept": "text/csv"}
MIN_PARTNERS = 100

# ISO alpha-3 -> (ISO numeric, display name). Generated 13 Dec 2026 from the
# codes the IMF returned for Russia; a partner not listed is skipped and named
# in the log.
ISO = {
    "ABW": ("533", "Aruba"),
    "AFG": ("004", "Afghanistan"),
    "AGO": ("024", "Angola"),
    "AIA": ("660", "Anguilla"),
    "ALB": ("008", "Albania"),
    "ARE": ("784", "United Arab Emirates"),
    "ARG": ("032", "Argentina"),
    "ARM": ("051", "Armenia"),
    "ASM": ("016", "American Samoa"),
    "ATG": ("028", "Antigua and Barbuda"),
    "AUS": ("036", "Australia"),
    "AUT": ("040", "Austria"),
    "AZE": ("031", "Azerbaijan"),
    "BDI": ("108", "Burundi"),
    "BEL": ("056", "Belgium"),
    "BEN": ("204", "Benin"),
    "BFA": ("854", "Burkina Faso"),
    "BGD": ("050", "Bangladesh"),
    "BGR": ("100", "Bulgaria"),
    "BHR": ("048", "Bahrain"),
    "BHS": ("044", "Bahamas"),
    "BIH": ("070", "Bosnia and Herzegovina"),
    "BLR": ("112", "Belarus"),
    "BLZ": ("084", "Belize"),
    "BMU": ("060", "Bermuda"),
    "BOL": ("068", "Bolivia"),
    "BRA": ("076", "Brazil"),
    "BRB": ("052", "Barbados"),
    "BRN": ("096", "Brunei"),
    "BTN": ("064", "Bhutan"),
    "BWA": ("072", "Botswana"),
    "CAF": ("140", "Central African Republic"),
    "CAN": ("124", "Canada"),
    "CHE": ("756", "Switzerland"),
    "CHL": ("152", "Chile"),
    "CHN": ("156", "China"),
    "CIV": ("384", "Côte d'Ivoire"),
    "CMR": ("120", "Cameroon"),
    "COD": ("180", "DR Congo"),
    "COG": ("178", "Congo"),
    "COL": ("170", "Colombia"),
    "COM": ("174", "Comoros"),
    "CPV": ("132", "Cabo Verde"),
    "CRI": ("188", "Costa Rica"),
    "CUB": ("192", "Cuba"),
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
    "GHA": ("288", "Ghana"),
    "GIB": ("292", "Gibraltar"),
    "GIN": ("324", "Guinea"),
    "GMB": ("270", "Gambia"),
    "GNB": ("624", "Guinea-Bissau"),
    "GNQ": ("226", "Equatorial Guinea"),
    "GRC": ("300", "Greece"),
    "GRD": ("308", "Grenada"),
    "GRL": ("304", "Greenland"),
    "GTM": ("320", "Guatemala"),
    "GUM": ("316", "Guam"),
    "GUY": ("328", "Guyana"),
    "HKG": ("344", "Hong Kong"),
    "HND": ("340", "Honduras"),
    "HRV": ("191", "Croatia"),
    "HTI": ("332", "Haiti"),
    "HUN": ("348", "Hungary"),
    "IDN": ("360", "Indonesia"),
    "IND": ("356", "India"),
    "IRL": ("372", "Ireland"),
    "IRN": ("364", "Iran"),
    "IRQ": ("368", "Iraq"),
    "ISL": ("352", "Iceland"),
    "ISR": ("376", "Israel"),
    "ITA": ("380", "Italy"),
    "JAM": ("388", "Jamaica"),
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
    "LKA": ("144", "Sri Lanka"),
    "LSO": ("426", "Lesotho"),
    "LTU": ("440", "Lithuania"),
    "LUX": ("442", "Luxembourg"),
    "LVA": ("428", "Latvia"),
    "MAC": ("446", "Macao"),
    "MAR": ("504", "Morocco"),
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
    "MOZ": ("508", "Mozambique"),
    "MRT": ("478", "Mauritania"),
    "MSR": ("500", "Montserrat"),
    "MUS": ("480", "Mauritius"),
    "MWI": ("454", "Malawi"),
    "MYS": ("458", "Malaysia"),
    "NAM": ("516", "Namibia"),
    "NCL": ("540", "New Caledonia"),
    "NER": ("562", "Niger"),
    "NGA": ("566", "Nigeria"),
    "NIC": ("558", "Nicaragua"),
    "NLD": ("528", "Netherlands"),
    "NOR": ("578", "Norway"),
    "NPL": ("524", "Nepal"),
    "NRU": ("520", "Nauru"),
    "NZL": ("554", "New Zealand"),
    "OMN": ("512", "Oman"),
    "PAK": ("586", "Pakistan"),
    "PAN": ("591", "Panama"),
    "PER": ("604", "Peru"),
    "PHL": ("608", "Philippines"),
    "PLW": ("585", "Palau"),
    "PNG": ("598", "Papua New Guinea"),
    "POL": ("616", "Poland"),
    "PRK": ("408", "North Korea"),
    "PRT": ("620", "Portugal"),
    "PRY": ("600", "Paraguay"),
    "PYF": ("258", "French Polynesia"),
    "QAT": ("634", "Qatar"),
    "ROU": ("642", "Romania"),
    "RWA": ("646", "Rwanda"),
    "SAU": ("682", "Saudi Arabia"),
    "SDN": ("729", "Sudan"),
    "SEN": ("686", "Senegal"),
    "SGP": ("702", "Singapore"),
    "SLB": ("090", "Solomon Islands"),
    "SLE": ("694", "Sierra Leone"),
    "SLV": ("222", "El Salvador"),
    "SMR": ("674", "San Marino"),
    "SOM": ("706", "Somalia"),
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
    "TCD": ("148", "Chad"),
    "TGO": ("768", "Togo"),
    "THA": ("764", "Thailand"),
    "TJK": ("762", "Tajikistan"),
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
    "URY": ("858", "Uruguay"),
    "USA": ("840", "United States"),
    "UZB": ("860", "Uzbekistan"),
    "VAT": ("336", "Holy See"),
    "VCT": ("670", "Saint Vincent and the Grenadines"),
    "VEN": ("862", "Venezuela"),
    "VNM": ("704", "Vietnam"),
    "VUT": ("548", "Vanuatu"),
    "WSM": ("882", "Samoa"),
    "YEM": ("887", "Yemen"),
    "ZAF": ("710", "South Africa"),
    "ZMB": ("894", "Zambia"),
    "ZWE": ("716", "Zimbabwe")
}


def main() -> int:
    try:
        r = requests.get(URL, headers=UA, timeout=180)
        print(f"  [imf] IMTS RUS status={r.status_code}")
        r.raise_for_status()
        rows = list(csv.DictReader(io.StringIO(r.text)))
    except Exception as exc:
        print(f"FAIL  imts  {exc}: leaving any previous file in place")
        return 0
    flows: dict = {}
    for row in rows:
        try:
            v = float(row.get("OBS_VALUE") or "")
        except ValueError:
            continue
        flows.setdefault(row["TIME_PERIOD"], {}).setdefault(row["INDICATOR"], {})[row["COUNTERPART_COUNTRY"]] = v
    years = sorted(y for y, f in flows.items()
                   if len(f.get("XG_FOB_USD", {})) >= MIN_PARTNERS and len(f.get("MG_CIF_USD", {})) >= MIN_PARTNERS)
    if not years:
        print("FAIL  imts  no year with both flows for enough partners: leaving any previous file in place")
        return 0
    year = years[-1]
    exp, imp = flows[year]["XG_FOB_USD"], flows[year]["MG_CIF_USD"]
    skipped = []
    partners = []
    for code in sorted(set(exp) | set(imp)):
        if not (len(code) == 3 and code.isalpha()):   # G001 world, G200 regions, TX899 not specified
            continue
        if code not in ISO:
            skipped.append(code)
            continue
        e, i = exp.get(code, 0.0), imp.get(code, 0.0)
        if e + i <= 0:
            continue
        num, name = ISO[code]
        partners.append({"name": name, "code": num, "exports_usd": round(e, 0), "imports_usd": round(i, 0),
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
    out = {
        "updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "period": year,
        "reporter": "Russia",
        "currency": "USD",
        "source": "IMF International Merchandise Trade Statistics (IMTS)",
        "partners": partners,
    }
    with open(OUT_FILE, "w") as f:
        json.dump(out, f)
    print(f"  ok  imts  {len(partners)} partners, period {year}")
    print(f"\nWrote {OUT_FILE} with {len(partners)} partners.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
