"""Report final Eurostat observations for registered gaps. No data edits."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from urllib.parse import urlencode

from check_sources import API, BASELINE, FLAGS, fetch, parse

REGISTRY = Path(__file__).with_name("gaps.json")
DATASETS = {"spr_exp_func", "spr_exp_pens"}


def source_link(series: dict, year: str, geo: str) -> str:
    query = {
        "format": "JSON", "lang": "EN", **series["filters"],
        "geo": geo, "time": year,
    }
    return f"{API}{series['dataset']}?{urlencode(query)}"


def report(baseline: dict, registry: dict, get=fetch) -> str:
    """Return a Markdown summary, separating confirmed numbers from open gaps."""
    candidates = []
    issues = []
    regions = registry["esspros_geo"]
    for series in baseline["series"]:
        if series["dataset"] not in DATASETS:
            continue
        name = series["name"]
        years = series["values"]
        # Already published or deliberately omitted cells are outside this check.
        excluded = {
            (year, geo)
            for section in ("values", "omitted")
            for year, values in series.get(section, {}).items()
            for geo in values
        }
        wanted = [(year, geo) for year in years for geo in regions if (year, geo) not in excluded]
        if not wanted:
            continue
        request = {**series, "geo": sorted({geo for _, geo in wanted})}
        try:
            values = parse(get(request), series["filters"])
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
            issues.append(f"{name} — odczyt źródła się nie powiódł ({type(error).__name__}).")
            continue
        for year, geo in wanted:
            key = (year, geo)
            label = f"{name}, {regions[geo]}, {year}"
            observation = values.get(key)
            if observation is None:
                issues.append(f"{label} — brak obserwacji w odpowiedzi Eurostatu.")
                continue
            value, status = observation
            if status != "":
                issues.append(f"{label} — obserwacja oznaczona flagą Eurostatu: {FLAGS.get(status, status)}.")
                continue
            if type(value) not in (int, float) or not math.isfinite(value):
                issues.append(f"{label} — wartość nieprawidłowa.")
                continue
            link = source_link(series, year, geo)
            candidates.append(
                f"| {name} | {regions[geo]} | {year} | {value} | {series['unit']} "
                f"| bez flagi Eurostatu | [{series['dataset']}]({link}) |"
            )

    lines = ["## Dane do uzupełnienia luk", "",
             "Eurostat ESSPROS, te same definicje i lata co w tabeli projektu. "
             "Kandydaci oczekują na ręczną akceptację.", ""]
    if candidates:
        lines += ["| Wskaźnik | Kraj | Rok | Wartość | Jednostka | Status | Obserwacja źródłowa |",
                  "|---|---|---|---:|---|---|---|", *candidates, ""]
    else:
        lines += ["Nie znaleziono potwierdzonych wartości w automatycznie sprawdzanym zakresie.", ""]
    lines += ["### Otwarte luki i diagnostyka", ""]
    lines.extend(f"- {item}" for item in issues)
    lines.extend(f"- {item} — wymaga osobnego źródła i ręcznej kontroli." for item in registry["manual"])
    return "\n".join(lines) + "\n"


def main() -> None:
    text = report(
        json.loads(BASELINE.read_text(encoding="utf-8-sig")),
        json.loads(REGISTRY.read_text(encoding="utf-8-sig")),
    )
    sys.stdout.reconfigure(encoding="utf-8")
    print(text)
    if len(sys.argv) > 1:
        with Path(sys.argv[1]).open("a", encoding="utf-8") as summary:
            summary.write("\n" + text)


if __name__ == "__main__":
    main()
