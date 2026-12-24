"""Offline tests: python -m unittest discover monitor"""
import unittest
import urllib.error

import check_sources as c

FILTERS = {"unit": "PC_GDP"}
SERIES = {"name": "Test", "unit": "%", "scope": "x", "dataset": "d", "url": "u", "filters": FILTERS, "geo": ["PL", "SE"],
          "values": {"2024": {"PL": [1.0, ""], "SE": [2.0, "p"]}}}


def answer(values: dict, status: dict | None = None, unit: str = "PC_GDP") -> dict:
    index = {"unit": {unit: 0}, "geo": {"PL": 0, "SE": 1}, "time": {"2024": 0, "2025": 1}}
    return {"id": ["unit", "geo", "time"], "size": [1, 2, 2], "value": values, "status": status or {},
            "dimension": {k: {"category": {"index": v}} for k, v in index.items()}}


class CompareTest(unittest.TestCase):
    def kinds(self, data: dict) -> list[tuple[str, str, str]]:
        return [(r[0], r[1], r[4]) for r in c.compare(SERIES, c.parse(data, FILTERS))]

    def test_no_change(self):
        self.assertEqual(self.kinds(answer({"0": 1.0, "2": 2.0}, {"2": "p"})), [])

    def test_revision_status_and_new_year_are_distinguished(self):
        self.assertEqual(self.kinds(answer({"0": 1.1, "2": 2.0, "3": 2.5}, {"3": "e"})),
                         [("2024", "PL", "rewizja wartości"), ("2024", "SE", "zmiana statusu"), ("2025", "SE", "nowy rok danych")])

    def test_omitted_value_is_silent_until_it_changes(self):
        series = {**SERIES, "omitted": {"2025": {"SE": [2.5, "e"]}}, "omitted_reason": "szacunek"}
        kinds = lambda value, flag: [r[4] for r in c.compare(series, c.parse(answer({"0": 1.0, "2": 2.0, "3": value}, {"2": "p", "3": flag}), FILTERS))]
        self.assertEqual(kinds(2.5, "e"), [])
        self.assertEqual(kinds(2.6, "e"), ["zmiana pominiętej wartości"])
        self.assertEqual(kinds(2.5, ""), ["zmiana pominiętej wartości"])

    def test_missing_value_keeps_the_old_one(self):
        self.assertIn("zachowaj dotychczasową", self.kinds(answer({"2": 2.0}, {"2": "p"}))[0][2])

    def test_changed_layout_and_unavailable_source_go_to_manual_check(self):
        def down(_):
            raise urllib.error.URLError("timeout")
        for get in (lambda _: answer({}, unit="MIO_EUR"), down):
            self.assertIn("Do ręcznego sprawdzenia", c.report({"series": [SERIES]}, get))


if __name__ == "__main__":
    unittest.main()
