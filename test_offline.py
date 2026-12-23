"""Tests hors ligne : aucune connexion a Zenodo. Lancer : python3 -m unittest test_offline -v"""
import json
import tempfile
import unittest
from pathlib import Path

import inventory
from ifs_scopes import SCOPES, scopes_for_domain, scopes_for_foodex

FAKE = {
    2024: [
        {"id": 1, "doi": "10.5281/zenodo.1",
         "metadata": {"title": "Greek results from the monitoring of pesticide residues in food",
                      "publication_date": "2024-05-01", "license": {"id": "cc-by-4.0"},
                      "resource_type": {"type": "dataset"},
                      "description": "<p>Monitoring data on <b>lead</b> contaminant and pesticide residues.</p>",
                      "keywords": ["pesticides", "lead", "food safety"],
                      "subjects": [{"term": "food safety"}],
                      "notes": "DE; CSV; contact@example.eu"},
         "files": [{"key": "a.csv", "size": 2_000_000_000, "checksum": "md5:x",
                    "links": {"self": "https://zenodo.org/api/records/1/files/a.csv/content"}}],
         "links": {"self_html": "https://zenodo.org/records/1"}},
        {"id": 2, "doi": "10.5281/zenodo.2",
         "metadata": {"title": "Prevalence data complementing the European Union One Health 2024 Zoonoses Report",
                      "publication_date": "2025-11-13"},
         "files": {"entries": {"b": {"key": "b.xlsx", "size": 5000, "checksum": "md5:y", "links": {}}}}},
        {"id": 3, "doi": "10.5281/zenodo.3",
         "metadata": {"title": "Occurrence data on lead provided to EFSA", "license": {"id": "cc-by-4.0"}},
         "files": []},
        {"id": 1, "doi": "10.5281/zenodo.1", "metadata": {"title": "doublon"}, "files": []},
    ]
}


def fake_fetch(url, headers):
    year = int(url.split("publication_date%3A%5B")[1][:4])
    hits = FAKE.get(year, [])
    return {"hits": {"hits": hits, "total": len(hits)}, "links": {}}


class Tests(unittest.TestCase):
    def test_domains(self):
        c = inventory.classify_domain
        self.assertEqual(c("OpenFoodTox 3.0"), "openfoodtox")
        self.assertEqual(c("Greek results from the monitoring of pesticide residues in food"), "pesticides")
        self.assertEqual(c("Veterinary medicinal product residues, Denmark"), "vmpr")
        self.assertEqual(c("The EFSA catalogues applied for the 2024 zoonoses data reporting"), "zoonoses_amr_tiac")
        self.assertEqual(c("Occurrence data on lead provided to EFSA"), "contaminants")
        self.assertEqual(c("Something unrelated"), "other")

    def test_country(self):
        g = inventory.guess_country
        self.assertEqual(g("Greek results from the monitoring of pesticide residues in food"), "Greece")
        self.assertEqual(g("Cyprus results from the monitoring of pesticide residues in food"), "Cyprus")
        self.assertEqual(g("OpenFoodTox 3.0"), "")
        # un titre entier ne doit pas etre pris pour un pays
        self.assertEqual(g("Metal kitchen utensils: Do substances transfer into food? results from a survey"), "")

    def test_foodex_to_scopes(self):
        self.assertIn(1, scopes_for_foodex("Meat and meat products"))
        self.assertIn(2, scopes_for_foodex("Fish, seafood, amphibians, reptiles and invertebrates"))
        self.assertIn(4, scopes_for_foodex("Milk and dairy products"))
        self.assertIn(5, scopes_for_foodex("Vegetables and vegetable products"))
        self.assertNotIn(5, scopes_for_foodex("Fruit and vegetable juices"))
        self.assertIn(8, scopes_for_foodex("Fruit and vegetable juices"))
        self.assertIn(9, scopes_for_foodex("Animal and vegetable fats and oils"))
        self.assertNotIn(9, scopes_for_foodex("Legumes, nuts, oilseeds and spices"))
        self.assertIn(10, scopes_for_foodex("Legumes, nuts, oilseeds and spices"))

    def test_all_scopes_covered(self):
        self.assertEqual([s.id for s in SCOPES], list(range(1, 12)))
        for s in SCOPES:
            self.assertTrue(any(s.id in scopes_for_domain(d) for d in
                                ("pesticides", "vmpr", "contaminants", "additives_flavourings", "zoonoses_amr_tiac")))

    def test_from_raw_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            raw_dir = Path(tmp) / "raw"
            raw_dir.mkdir()
            payload = {"hits": {"hits": FAKE[2024][:3], "total": 3}}
            (raw_dir / "2024_001.json").write_text(json.dumps(payload), encoding="utf-8")
            out = Path(tmp) / "out"
            rc = inventory.main(["--out", str(out), "--from-raw", str(raw_dir)])
            self.assertEqual(rc, 0)
            rows = list(__import__("csv").DictReader((out / "records.csv").open(encoding="utf-8")))
            self.assertEqual(len(rows), 3)
            self.assertEqual(rows[0]["source_country"], "Germany")
            self.assertIn("contaminants", rows[0]["domains"].split(";"))

    def test_food_groups_and_country(self):
        self.assertEqual(inventory.source_country_of("PL; PDF; foo@bar.pl"), "Poland")
        self.assertEqual(inventory.source_country_of(""), "")
        groups = inventory.classify_food_groups(
            "Pesticide residues in poultry meat", "chicken; food safety")
        self.assertIn("meat", groups)

    def test_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc = inventory.main(["--out", tmp, "--from-year", "2024", "--to-year", "2024"], fetch=fake_fetch)
            self.assertEqual(rc, 0)
            rows = list(__import__("csv").DictReader((Path(tmp) / "records.csv").open(encoding="utf-8")))
            self.assertEqual(len(rows), 3)  # le doublon est ecarte
            by_id = {r["record_id"]: r for r in rows}
            self.assertEqual(by_id["1"]["reporting_country"], "Greece")
            self.assertEqual(by_id["1"]["licence"], "cc-by-4.0")
            self.assertEqual(by_id["2"]["licence"], "")
            self.assertEqual(by_id["2"]["n_files"], "1")
            self.assertEqual(by_id["1"]["source_country"], "Germany")
            self.assertEqual(by_id["2"]["source_country"], "")
            self.assertIn("lead", by_id["1"]["description"])
            self.assertEqual(by_id["1"]["keywords"], "pesticides; lead; food safety")
            self.assertEqual(by_id["1"]["subjects"], "food safety")
            self.assertIn("pesticides", by_id["1"]["domains"].split(";"))
            self.assertIn("contaminants", by_id["1"]["domains"].split(";"))
            summary = (Path(tmp) / "summary.md").read_text(encoding="utf-8")
            self.assertIn("Sans licence renseignee : 1", summary)
            cov = (Path(tmp) / "ifs_coverage.csv").read_text(encoding="utf-8")
            self.assertIn("pesticides", cov)


if __name__ == "__main__":
    unittest.main()
