"""Tests du pipeline avec des services simulés (aucune clé API, aucun modèle requis).
Lancer :  python -m unittest ai_services.tests.test_pipeline -v   (depuis projet/)
"""
import tempfile
import unittest
from pathlib import Path

from ai_services.decision_engine import make_decision
from ai_services.fraud_detection import detect_fraud
from ai_services.pipeline import Services, run_pipeline
from ai_services.reporting import generate_pdf

CLAIM = {"claim_id": "CLM-001", "policy_number": "POL-123", "accident_date": "2026-12-05",
         "location": "Casablanca", "description": "Collision au carrefour", "created_at": "2026-12-08"}
DOCS = [{"id": 1, "path": "form.pdf", "doc_type": "CLAIM_FORM"},
        {"id": 2, "path": "contract.pdf", "doc_type": "INSURANCE_POLICY"}]
IMGS = [{"id": 1, "path": "a.jpg"}]

FORM = {"data": {"accident_date": "2026-12-05", "location": "Casablanca", "accident_type": "collision",
                 "declared_damage": "left_door", "declared_damages": ["left_door"], "policy_number": "POL-123"},
        "meta": {"warnings": []}}
DAMAGE = {"images_analyzed": 1, "images_failed": 0, "damage_detected": True, "detection_count": 1,
          "classes": ["dent"], "max_confidence": 0.87, "vehicle_parts": [], "per_image": [], "errors": []}
COVERED = {"coverage": "covered", "applicable_clauses": [
    {"clause": "2", "type": "coverage", "reason": "Collision covered", "page": 1, "quote": "q"}]}


def services(doc=FORM, damage=DAMAGE, policy=COVERED, calls=None):
    calls = calls if calls is not None else []

    def d(path):
        calls.append("doc")
        if isinstance(doc, Exception):
            raise doc
        return doc

    def v(paths, out):
        calls.append("damage")
        if isinstance(damage, Exception):
            raise damage
        return damage

    def p(pdf, declaration):
        calls.append(("policy", declaration))
        if isinstance(policy, Exception):
            raise policy
        return policy

    return Services(d, v, p)


class PipelineTests(unittest.TestCase):
    def test_happy_path_is_covered_and_services_communicate(self):
        calls = []
        out = run_pipeline(CLAIM, DOCS, IMGS, services=services(calls=calls), lang="fr")
        self.assertEqual(out["decision"], "COVERED")
        self.assertEqual(out["fraud_analysis"]["risk_level"], "LOW")
        policy_call = next(c for c in calls if isinstance(c, tuple))
        self.assertEqual(policy_call[1]["accident_type"], "collision")      # documents -> policy
        self.assertEqual(policy_call[1]["detected_damage_types"], "dent")   # photos -> policy
        self.assertTrue(any("clause 2" in line for line in out["explanation"]))

    def test_contract_is_not_sent_to_document_extractor(self):
        calls = []
        run_pipeline(CLAIM, DOCS, IMGS, services=services(calls=calls))
        self.assertEqual(calls.count("doc"), 1)

    def test_policy_failure_leads_to_human_review(self):
        out = run_pipeline(CLAIM, DOCS, IMGS, services=services(policy=RuntimeError("quota")))
        self.assertEqual(out["decision"], "HUMAN_REVIEW")
        self.assertFalse(out["policy_analysis"]["available"])
        self.assertTrue(any(a["status"] == "error" for a in out["audit"]))

    def test_no_images_leads_to_human_review(self):
        out = run_pipeline(CLAIM, DOCS, [], services=services())
        self.assertEqual(out["decision"], "HUMAN_REVIEW")

    def test_no_contract_leads_to_human_review(self):
        out = run_pipeline(CLAIM, DOCS[:1], IMGS, services=services())
        self.assertEqual(out["decision"], "HUMAN_REVIEW")

    def test_date_and_policy_mismatch_gives_high_risk_and_review(self):
        claim = {**CLAIM, "accident_date": "2026-11-01", "policy_number": "POL-999"}
        out = run_pipeline(claim, DOCS, IMGS, services=services())
        self.assertEqual(out["fraud_analysis"]["risk_level"], "HIGH")
        self.assertEqual(out["decision"], "HUMAN_REVIEW")

    def test_no_damage_detected_is_flagged(self):
        empty = {**DAMAGE, "damage_detected": False, "detection_count": 0, "classes": [], "max_confidence": None}
        out = run_pipeline(CLAIM, DOCS, IMGS, services=services(damage=empty))
        self.assertEqual(out["decision"], "HUMAN_REVIEW")
        self.assertIn("NO_DAMAGE_DETECTED", [i["type"] for i in out["fraud_analysis"]["indicators"]])

    def test_zone_check_is_skipped_without_vehicle_part(self):
        out = run_pipeline(CLAIM, DOCS, IMGS, services=services())
        self.assertIn("damage_zone", out["fraud_analysis"]["checks_skipped"])

    def test_zone_mismatch_when_part_available(self):
        dmg = {**DAMAGE, "vehicle_parts": ["hood"], "available": True}
        doc = {"available": True, "data": FORM["data"], "per_document": []}
        fraud = detect_fraud(CLAIM, doc, dmg)
        self.assertIn("DAMAGE_ZONE_MISMATCH", [i["type"] for i in fraud["indicators"]])

    def test_not_covered_requires_everything_else_ok(self):
        out = run_pipeline(CLAIM, DOCS, IMGS, services=services(policy={"coverage": "not_covered", "applicable_clauses": []}))
        self.assertEqual(out["decision"], "NOT_COVERED")

    def test_decision_engine_never_decides_on_missing_results(self):
        r = make_decision({}, {}, {}, {})
        self.assertEqual(r["decision"], "HUMAN_REVIEW")

    def test_pdf_report(self):
        out = run_pipeline(CLAIM, DOCS, IMGS, services=services())
        with tempfile.TemporaryDirectory() as tmp:
            path = generate_pdf(out, Path(tmp) / "r.pdf")
            self.assertTrue(Path(path).read_bytes().startswith(b"%PDF"))


if __name__ == "__main__":
    unittest.main()


class VehicleDamageTests(unittest.TestCase):
    """Détecteur testé avec un faux modèle YOLO (pas besoin de best.pt)."""

    def _fake_model(self, with_box=True):
        import numpy as np

        class T(list):
            def tolist(self):
                return list(self)

        class Box:
            cls, conf, xyxy = [1], [0.82], [T([10, 20, 110, 70])]

        class Res:
            orig_shape = (100, 200)
            names = {0: "scratch", 1: "dent"}
            boxes = [Box()] if with_box else []

            def plot(self):
                return np.zeros((100, 200, 3), dtype="uint8")

        class Model:
            def predict(self, **kw):
                return [Res()]

        return Model()

    def test_detection_and_aggregation(self):
        from ai_services.vehicle_damage import analyze_images
        with tempfile.TemporaryDirectory() as tmp:
            out = analyze_images(["x.jpg"], annotated_dir=tmp, model=self._fake_model())
            self.assertEqual(out["classes"], ["dent"])
            self.assertEqual(out["max_confidence"], 0.82)
            self.assertFalse(out["vehicle_part_available"])
            self.assertTrue(Path(out["per_image"][0]["annotated_image"]).exists())

    def test_no_detection(self):
        from ai_services.vehicle_damage import analyze_images
        out = analyze_images(["x.jpg"], model=self._fake_model(with_box=False))
        self.assertFalse(out["damage_detected"])
