import unittest

from check_gaps import report


class GapReportTests(unittest.TestCase):
    def setUp(self):
        self.series = {
            "dataset": "spr_exp_func",
            "name": "Świadczenia ogółem",
            "unit": "% PKB",
            "filters": {"unit": "PC_GDP"},
            "values": {"2024": {"PL": [23, ""]}},
            "omitted": {"2024": {"CH": [21, ""]}},
        }
        self.registry = {"esspros_geo": {"DE": "Niemcy", "CH": "Szwajcaria"}, "manual": []}

    def run_report(self, values, statuses=None, unit="PC_GDP"):
        def get(request):
            self.assertEqual(request["geo"], ["DE"])
            return {
                "id": ["unit", "geo", "time"],
                "size": [1, 1, 1],
                "dimension": {
                    dim: {"category": {"index": {key: 0}}}
                    for dim, key in (("unit", unit), ("geo", "DE"), ("time", "2024"))
                },
                "value": values,
                "status": statuses or {},
            }

        return report({"series": [self.series]}, self.registry, get)

    def test_zero_and_direct_official_reference(self):
        text = self.run_report({"0": 0})
        self.assertIn("| Niemcy | 2024 | 0 | % PKB |", text)
        self.assertIn("geo=DE&time=2024", text)
        self.assertNotIn("Szwajcaria", text)

    def test_flags_are_not_printed_as_candidates(self):
        for flag in ("p", "e", "d", "b", "u", "ep"):
            with self.subTest(flag=flag):
                text = self.run_report({"0": 19.753}, {"0": flag})
                self.assertNotIn("19.753", text)
                self.assertIn("oznaczona flagą", text)

    def test_wrong_unit_is_rejected(self):
        self.assertIn("nie powiódł", self.run_report({"0": 16}, unit="PC_BEN"))

    def test_missing_and_invalid_are_not_published(self):
        self.assertIn("brak obserwacji", self.run_report({}))
        for invalid in ("9.5", True, float("inf")):
            with self.subTest(invalid=invalid):
                text = self.run_report({"0": invalid})
                self.assertIn("nieprawidłowa", text)

    def test_fetch_error_does_not_produce_candidates(self):
        def offline(_):
            raise TimeoutError

        text = report({"series": [self.series]}, self.registry, offline)
        self.assertIn("TimeoutError", text)
        self.assertIn("Nie znaleziono potwierdzonych", text)
