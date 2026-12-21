"""Banguat (Guatemala) Junta Monetaria policy-rate sessions -> data-calendar-gt.json.

v2.0.34, new. The page "Calendario de sesiones de Junta Monetaria Tasa de Interés Líder
de Política Monetaria" holds a one-column table headed "Fecha", one decision date per
row, written "25 de noviembre de 2026". The decision is announced the same day.
"""
from __future__ import annotations

import html
import re
import sys
from datetime import date

import requests

from calendar_common import UA
from fetch_calendar_cal34_common import check, event, write

URL = "https://banguat.gob.gt/es/page/calendario-de-sesiones-de-junta-monetaria-tasa-de-interes-lider-de-politica-monetaria"
OUT = "data-calendar-gt.json"
NAME = "Banco de Guatemala policy rate decision"
SRC = "banguat.gob.gt Calendario de sesiones de Junta Monetaria"
MES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
       "septiembre", "octubre", "noviembre", "diciembre"]


def text(markup: str) -> str:
    s = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", markup, flags=re.I)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s)).replace("\xa0", " "))


def parse(markup: str) -> tuple[list[dict], list[str]]:
    t = text(markup)
    i = t.find("Calendario de sesiones de Junta Monetaria")
    if i < 0:
        return [], ["no 'Calendario de sesiones de Junta Monetaria' heading (changed page?)"]
    j = t.find("Fecha", i)
    if j < 0:
        return [], ["no 'Fecha' column"]
    seg = t[j:j + 3000]
    end = seg.find("Regresar")
    seg = seg[:end] if end > 0 else seg
    events, problems = [], []
    for d, m, y in re.findall(r"(\d{1,2}) de ([a-záéíóú]+) de (\d{4})", seg, re.I):
        if m.lower() not in MES:
            problems.append(f"month not read: {m!r}")
            continue
        try:
            events.append(event(date(int(y), MES.index(m.lower()), int(d)), "Guatemala", NAME, SRC))
        except ValueError:
            problems.append(f"impossible date {d} {m} {y}")
    return events, problems + check(events, 12)


def fetch():
    r = requests.get(URL, headers=UA, timeout=40)
    r.raise_for_status()
    return parse(r.content.decode("utf-8", "replace"))


if __name__ == "__main__":
    sys.exit(write(OUT, "Guatemala", "Banguat", fetch))
