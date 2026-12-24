"""Monthly source check (trial): compares published Eurostat values with the current API. It only reports; it never changes files.

Usage: python monitor/check_sources.py [report.md]
Baseline: monitor/baseline.json. "values" are shown on the "Dane w liczbach" / "Key figures" page; "omitted" are known values
left out on purpose, reported only when they change. Standard library only."""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
BASELINE = Path(__file__).with_name("baseline.json")
FLAGS = {"": "ostateczna", "p": "wstępna (p)", "e": "szacunek (e)", "b": "przerwa w szeregu (b)", "d": "inna definicja (d)"}


def fetch(series: dict) -> dict:
    """Raw JSON-stat answer for one series: all years since the oldest published one."""
    query = [("format", "JSON"), ("lang", "EN"), *series["filters"].items(), *(("geo", g) for g in series["geo"]),
             ("sinceTimePeriod", min(series["values"]))]
    request = urllib.request.Request(f"{API}{series['dataset']}?{urllib.parse.urlencode(query)}", headers={"User-Agent": "source-monitor/1.0"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def parse(data: dict, filters: dict) -> dict[tuple[str, str], tuple[float, str]]:
    """{(year, geo): (value, flag)}; raises ValueError when the table layout is not the expected one."""
    index = {d: data["dimension"][d]["category"]["index"] for d in data["id"]}
    for dim, size in zip(data["id"], data["size"]):
        if dim not in ("geo", "time") and (size != 1 or filters.get(dim) not in index[dim]):
            raise ValueError(f"nieoczekiwany wymiar {dim} ({size})")
    if not set(filters) <= set(data["id"]) or not {"geo", "time"} <= set(data["id"]):
        raise ValueError(f"zmienione wymiary tabeli: {data['id']}")
    out = {}
    for geo in index["geo"]:
        for year in index["time"]:
            pos = 0
            for dim, size in zip(data["id"], data["size"]):
                pos = pos * size + (index[dim][{"geo": geo, "time": year}[dim]] if dim in ("geo", "time") else 0)
            if (value := data["value"].get(str(pos))) is not None:
                out[year, geo] = (value, data.get("status", {}).get(str(pos), ""))
    return out


def compare(series: dict, current: dict[tuple[str, str], tuple[float, str]]) -> list[tuple[str, str, str, str, str]]:
    """Differences as (year, geo, old, new, kind)."""
    show = lambda pair: f"{pair[0]} – {FLAGS.get(pair[1], pair[1])}"
    flat = lambda part: {(y, g): tuple(v) for y, geos in series.get(part, {}).items() for g, v in geos.items()}
    rows, published, omitted = [], flat("values"), flat("omitted")
    for key, old in published.items():
        new = current.get(key)
        if new is None:
            rows.append((*key, show(old), "brak w API", "wartość zniknęła — zachowaj dotychczasową"))
        elif new[0] != old[0]:
            rows.append((*key, show(old), show(new), "rewizja wartości"))
        elif new[1] != old[1]:
            rows.append((*key, show(old), show(new), "zmiana statusu"))
    newest = max(series["values"])
    for key, new in sorted(current.items()):
        if key[0] > newest and key not in omitted:
            rows.append((*key, "—", show(new), "nowy rok danych"))
        elif key in omitted and new != omitted[key]:
            rows.append((*key, f"pominięta: {show(omitted[key])}", show(new), "zmiana pominiętej wartości"))
    return rows


def report(baseline: dict, get=fetch) -> str:
    lines = ["# Miesięczne sprawdzenie źródeł (tryb próbny)", "", "Raport tylko pokazuje różnice. Niczego nie zmienia na stronie.", ""]
    for series in baseline["series"]:
        lines += [f"## {series['name']}", "", f"Jednostka: {series['unit']}. Zakres: {series['scope']}. Tabela: [{series['dataset']}]({series['url']}).", ""]
        try:
            data = get(series)
            rows = compare(series, parse(data, series["filters"]))
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as error:
            lines += [f"**Do ręcznego sprawdzenia:** {type(error).__name__}: {error}. Zachowaj dotychczasowe wartości.", ""]
            continue
        lines += [f"Aktualizacja w Eurostacie: {data.get('updated', 'brak daty')}.", ""]
        if rows:
            lines += ["| Rok | Obszar | Na stronie | W źródle | Rodzaj zmiany |", "|---|---|---|---|---|", *("| " + " | ".join(r) + " |" for r in rows), ""]
        else:
            lines += ["Bez zmian.", ""]
        if series.get("omitted"):
            lines += [f"Celowo pominięte na stronie: {', '.join(sorted(series['omitted']))} ({series['omitted_reason']}).", ""]
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    text = report(json.loads(BASELINE.read_text(encoding="utf-8")))
    print(text)
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("a", encoding="utf-8") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
