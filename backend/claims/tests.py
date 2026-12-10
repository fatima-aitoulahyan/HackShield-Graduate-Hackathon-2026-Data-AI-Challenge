import io
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APITestCase


def make_image():
    buf = io.BytesIO()
    Image.new("RGB", (50, 50), "red").save(buf, "JPEG")
    return SimpleUploadedFile("car.jpg", buf.getvalue(), content_type="image/jpeg")


class ClaimAPITests(APITestCase):
    def create_claim(self):
        return self.client.post("/api/claims/", {
            "accident_date": "2026-12-05", "location": "Casablanca",
            "description": "Collision sur la porte gauche"}, format="json")

    def test_create_and_get(self):
        r = self.create_claim()
        self.assertEqual(r.status_code, 201)
        self.assertEqual(r.data["claim_id"], "CLM-001")
        self.assertEqual(self.client.get(f"/api/claims/{r.data['id']}/").status_code, 200)

    def test_future_date_rejected(self):
        r = self.client.post("/api/claims/", {"accident_date": "2999-01-01", "location": "x",
                                              "description": "x"}, format="json")
        self.assertEqual(r.status_code, 400)

    def test_upload_and_submit(self):
        cid = self.create_claim().data["id"]
        self.assertEqual(self.client.post(f"/api/claims/{cid}/submit/").status_code, 400)
        bad = SimpleUploadedFile("x.exe", b"abc")
        self.assertEqual(self.client.post(f"/api/claims/{cid}/documents/",
                         {"doc_type": "CLAIM_FORM", "file": bad}, format="multipart").status_code, 400)
        pdf = SimpleUploadedFile("form.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        self.assertEqual(self.client.post(f"/api/claims/{cid}/documents/",
                         {"doc_type": "CLAIM_FORM", "file": pdf}, format="multipart").status_code, 201)
        self.assertEqual(self.client.post(f"/api/claims/{cid}/images/",
                         {"image": make_image()}, format="multipart").status_code, 201)
        r = self.client.post(f"/api/claims/{cid}/submit/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["status"], "PROCESSING")


class DocumentAnalysisTests(APITestCase):
    def test_analyze_pdf_document(self):
        import pymupdf
        from datetime import date, timedelta
        d = date.today() - timedelta(days=3)
        months = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                  "septembre", "octobre", "novembre", "décembre"]
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_textbox(pymupdf.Rect(50, 50, 550, 300),
            f"Le client déclare une collision sur la porte gauche le {d.day} {months[d.month-1]} {d.year} à Casablanca.",
            fontsize=11, fontname="helv")
        pdf_bytes = doc.tobytes()
        doc.close()

        cid = self.client.post("/api/claims/", {
            "accident_date": d.isoformat(), "location": "Casablanca",
            "description": "x"}, format="json").data["id"]
        up = self.client.post(f"/api/claims/{cid}/documents/", {
            "doc_type": "CLAIM_FORM",
            "file": SimpleUploadedFile("form.pdf", pdf_bytes, content_type="application/pdf")},
            format="multipart")
        self.assertEqual(up.status_code, 201)

        r = self.client.post(f"/api/claims/{cid}/documents/{up.data['id']}/analyze/")
        self.assertEqual(r.status_code, 200)
        data = r.data["extracted_data"]["data"]
        self.assertEqual(data["accident_date"], d.isoformat())
        self.assertEqual(data["location"], "Casablanca")
        self.assertEqual(data["accident_type"], "collision")
        self.assertEqual(data["declared_damage"], "left_door")

        # le dossier expose maintenant les données extraites
        claim = self.client.get(f"/api/claims/{cid}/").data
        self.assertTrue(claim["documents"][0]["extracted_data"]["meta"]["is_valid"])


class FullAnalysisAPITests(APITestCase):
    """Teste /analyze, /status, /results, /report avec un pipeline simulé (ni YOLO ni LLM)."""

    def setUp(self):
        import tempfile
        from django.test import override_settings
        self._tmp = tempfile.TemporaryDirectory()
        self._ov = override_settings(MEDIA_ROOT=self._tmp.name)
        self._ov.enable()
        self.addCleanup(self._ov.disable)
        self.addCleanup(self._tmp.cleanup)

    def _claim_with_files(self):
        cid = self.client.post("/api/claims/", {"accident_date": "2026-12-05", "location": "Casablanca",
                               "description": "Collision"}, format="json").data["id"]
        self.client.post(f"/api/claims/{cid}/documents/", {"doc_type": "CLAIM_FORM",
                         "file": SimpleUploadedFile("form.pdf", b"%PDF-1.4 t", content_type="application/pdf")}, format="multipart")
        self.client.post(f"/api/claims/{cid}/images/", {"image": make_image()}, format="multipart")
        return cid

    def _fake_pipeline(self, decision, **kw):
        def pipeline(claim, documents, images, **_):
            return {
                "claim_id": claim["claim_id"],
                "document_analysis": {"available": True, "data": {"accident_type": "collision"}, "per_document": [
                    {"id": documents[0]["id"], "doc_type": "CLAIM_FORM", "data": {"accident_type": "collision"}, "meta": {}}]},
                "damage_analysis": {"available": True, "damage_detected": True, "classes": ["dent"], "detection_count": 1,
                                    "per_image": [{"detections": [{"class_name": "dent", "confidence": 0.9, "bbox": [0, 0, 1, 1]}]}]},
                "policy_analysis": {"available": True, "coverage": "covered", "applicable_clauses": []},
                "fraud_analysis": {"fraud_score": 0, "risk_level": "LOW", "indicators": []},
                "decision": decision, "decision_details": {"decision": decision, "reasons": []},
                "explanation": ["ok"], "audit": [{"step": "document:1", "status": "ok", "duration_ms": 3, "detail": {}}],
                **kw,
            }
        return pipeline

    def test_analyze_stores_results_and_updates_status(self):
        from unittest import mock
        cid = self._claim_with_files()
        with mock.patch("claims.analysis_service.run_pipeline", self._fake_pipeline("COVERED")):
            r = self.client.post(f"/api/claims/{cid}/analyze/")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data["decision"], "COVERED")
        self.assertEqual(r.data["claim_status"], "APPROVED")

        res = self.client.get(f"/api/claims/{cid}/results/")
        self.assertEqual(res.data["status"], "COMPLETED")
        self.assertEqual(self.client.get(f"/api/claims/{cid}/status/").data["steps"][0]["step"], "document:1")
        rep = self.client.get(f"/api/claims/{cid}/report/")
        self.assertEqual(rep.status_code, 200)
        self.assertEqual(rep["Content-Type"], "application/pdf")
        self.assertTrue(b"".join(rep.streaming_content).startswith(b"%PDF"))

    def test_pipeline_crash_goes_to_manual_review(self):
        from unittest import mock
        cid = self._claim_with_files()
        with mock.patch("claims.analysis_service.run_pipeline", side_effect=RuntimeError("boom")):
            r = self.client.post(f"/api/claims/{cid}/analyze/")
        self.assertEqual(r.data["status"], "FAILED")
        self.assertEqual(r.data["claim_status"], "MANUAL_REVIEW")

    def test_results_before_analysis_is_404(self):
        cid = self._claim_with_files()
        self.assertEqual(self.client.get(f"/api/claims/{cid}/results/").status_code, 404)
