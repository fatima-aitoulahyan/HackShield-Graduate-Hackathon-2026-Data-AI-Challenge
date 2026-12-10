"""Lancer :  python -m unittest ai_services.document_intelligence.tests -v  (depuis la racine du projet)"""
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

from . import analyze_document, ocr
from .extractor import extract_fields
from .validator import validate_extraction

TODAY = date(2026, 12, 9)
FR_MONTHS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
             "septembre", "octobre", "novembre", "décembre"]


def make_pdf(path, text):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 780), text, fontsize=11, fontname="helv")
    doc.save(path)
    doc.close()


class ExtractorTests(unittest.TestCase):
    def test_example_from_challenge(self):
        f = extract_fields("Le client déclare une collision sur la porte gauche le 5 décembre 2026 à Casablanca.")
        self.assertEqual(f["accident_date"], "2026-12-05")
        self.assertEqual(f["location"], "Casablanca")
        self.assertEqual(f["accident_type"], "collision")
        self.assertEqual(f["declared_damage"], "left_door")

    def test_labeled_form(self):
        text = (
            "DÉCLARATION DE SINISTRE AUTOMOBILE\n"
            "N° de police : AX-2026-00123\n"
            "Date de naissance : 12/03/1995\n"
            "Date de l'accident : 05/12/2026\n"
            "Lieu de l'accident : Boulevard Zerktouni, Casablanca\n"
            "Type de sinistre : Accrochage\n"
            "Immatriculation : 12345 - A - 6\n"
            "Description : choc sur le pare-chocs avant et le phare droit.\n"
            "Fait le 06/12/2026"
        )
        f = extract_fields(text)
        self.assertEqual(f["accident_date"], "2026-12-05")  # pas la date de naissance
        self.assertEqual(f["location"], "Casablanca")
        self.assertEqual(f["accident_type"], "collision")
        self.assertEqual(f["policy_number"], "AX-2026-00123")
        self.assertEqual(f["vehicle_plate"], "12345-A-6")
        self.assertEqual(f["declared_damages"], ["front_bumper", "headlight"])

    def test_sided_parts(self):
        f = extract_fields("Dégâts : porte avant droite, aile arrière gauche, rétroviseur et capot.")
        self.assertEqual(f["declared_damages"], ["right_front_door", "left_rear_fender", "mirror", "hood"])

    def test_theft_and_date_formats(self):
        f = extract_fields("Vol du véhicule survenu le 1er novembre 2026 à Rabat.")
        self.assertEqual((f["accident_type"], f["accident_date"], f["location"]),
                         ("theft", "2026-11-01", "Rabat"))

    def test_no_false_positive(self):
        f = extract_fields("Bonjour, merci de votre message.")
        self.assertIsNone(f["accident_date"])
        self.assertIsNone(f["accident_type"])
        self.assertEqual(f["declared_damages"], [])


class ValidatorTests(unittest.TestCase):
    def test_future_date_rejected(self):
        r = validate_extraction({"accident_date": "2027-05-01", "location": "Rabat",
                                 "accident_type": "collision", "declared_damage": "hood"}, today=TODAY)
        self.assertIsNone(r["data"]["accident_date"])
        self.assertIn("accident_date", r["missing_fields"])
        self.assertFalse(r["is_valid"])

    def test_unknown_values_dropped(self):
        r = validate_extraction({"accident_date": "2026-12-05", "location": "Rabat",
                                 "accident_type": "alien", "declared_damage": "wing"}, today=TODAY)
        self.assertIsNone(r["data"]["accident_type"])
        self.assertTrue(any(w.startswith("damage_zone_unknown") for w in r["warnings"]))

    def test_complete(self):
        r = validate_extraction({"accident_date": "2026-12-05", "location": "Casablanca",
                                 "accident_type": "collision", "declared_damage": "left_door"}, today=TODAY)
        self.assertTrue(r["is_valid"])
        self.assertEqual(r["completeness"], 1.0)


class PipelineTests(unittest.TestCase):
    def test_digital_pdf(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "form.pdf"
            make_pdf(str(path), "Le client déclare une collision sur la porte gauche le 5 décembre 2026 à Casablanca.")
            result = analyze_document(path, use_llm=False, today=TODAY)
        self.assertEqual(result["meta"]["source"], "pdf_text")
        self.assertTrue(result["meta"]["is_valid"])
        self.assertEqual(result["data"]["declared_damage"], "left_door")

    @unittest.skipUnless(ocr.is_available(), "Tesseract non installé")
    def test_scanned_image(self):
        img = Image.new("RGB", (1400, 300), "white")
        draw = ImageDraw.Draw(img)
        try:
            font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 42)
        except OSError:
            font = ImageFont.load_default()
        draw.text((30, 40), "Accident date: 05/12/2026", fill="black", font=font)
        draw.text((30, 120), "Location: Casablanca - collision on the left door", fill="black", font=font)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scan.png"
            img.save(path)
            result = analyze_document(path, use_llm=False, today=TODAY)
        self.assertEqual(result["meta"]["source"], "image_ocr")
        self.assertEqual(result["data"]["accident_date"], "2026-12-05")
        self.assertEqual(result["data"]["location"], "Casablanca")


if __name__ == "__main__":
    unittest.main()
