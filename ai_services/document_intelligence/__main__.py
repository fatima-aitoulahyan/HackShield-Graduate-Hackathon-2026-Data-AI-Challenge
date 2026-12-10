"""Test en ligne de commande :  python -m ai_services.document_intelligence fichier.pdf"""
import json
import sys

from . import analyze_document

if len(sys.argv) < 2:
    sys.exit("Usage: python -m ai_services.document_intelligence <fichier.pdf|image>")
print(json.dumps(analyze_document(sys.argv[1]), ensure_ascii=False, indent=2))
