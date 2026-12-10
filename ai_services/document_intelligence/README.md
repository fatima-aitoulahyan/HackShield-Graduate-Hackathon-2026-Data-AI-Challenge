# Document Intelligence

Fichier (PDF / image) -> JSON structuré.

| Fichier | Rôle |
|---|---|
| `pdf_reader.py` | Lit le texte des PDF (PyMuPDF), repère les pages scannées, rend une page en image |
| `ocr.py` | OCR Tesseract pour les scans et images |
| `extractor.py` | Règles (regex + dictionnaires) : date, lieu, type d'accident, zones endommagées, n° de police, plaque |
| `llm.py` | Secours LLM (optionnel) pour les champs que les règles n'ont pas trouvés |
| `validator.py` | Valide/normalise, retire les valeurs douteuses, calcule la complétude |
| `constants.py` | Valeurs autorisées (types d'accident, zones de dégâts) |

## Installation
    pip install -r backend/requirements.txt
    # Tesseract (OCR) : sudo apt install tesseract-ocr tesseract-ocr-fra   (Windows : installateur UB Mannheim)

## Tester
    python -m ai_services.document_intelligence mon_formulaire.pdf
    python -m unittest ai_services.document_intelligence.tests -v

## Activer le LLM de secours (optionnel)
    pip install anthropic
    export ANTHROPIC_API_KEY=...

## Sortie
    {"data": {"accident_date": "2026-12-05", "location": "Casablanca", "accident_type": "collision",
              "declared_damage": "left_door", "declared_damages": ["left_door"],
              "policy_number": null, "vehicle_plate": null},
     "meta": {"source": "pdf_text", "pages": 1, "used_llm": false, "is_valid": true,
              "completeness": 1.0, "missing_fields": [], "warnings": []},
     "raw_text": "..."}
