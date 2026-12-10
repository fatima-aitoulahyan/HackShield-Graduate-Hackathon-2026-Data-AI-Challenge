import re
import pytest
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from ..embeddings import HashingEmbedder


def _write(c, y, lines):
    for ln in lines:
        c.drawString(50, y, ln)
        y -= 18


@pytest.fixture
def policy_pdf(tmp_path):
    path = tmp_path / "contrat.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    _write(c, 800, [
        "CONTRAT D'ASSURANCE AUTOMOBILE - CONDITIONS GENERALES",
        "Police n. 2026-0042 - Assurance tous risques",
        "Clause 1 : Definitions. Le sinistre designe tout evenement susceptible",
        "de mettre en jeu la garantie du present contrat.",
        "Clause 2 : Garanties. Les collisions avec un autre vehicule ou un obstacle",
        "sont couvertes, y compris les dommages materiels au vehicule assure.",
    ])
    c.showPage()
    _write(c, 800, [
        "Clause 3 : Exclusions. Les dommages volontaires causes par l'assure",
        "sont exclus de toute garantie.",
        "Clause 4 : Franchise. Une franchise de 2 000 MAD reste a la charge",
        "de l'assure pour chaque sinistre.",
        "Clause 5 : Declaration. Le sinistre doit etre declare sous 5 jours ouvres.",
    ])
    c.save()
    return str(path)


@pytest.fixture
def embedder():
    return HashingEmbedder()


class ScriptedLLM:
    """Faux LLM : renvoie une réponse prédéfinie en résolvant les passage_id
    à partir du prompt (comme le ferait un vrai LLM)."""

    def __init__(self, builder):
        self.builder = builder
        self.last_prompt = None

    def analyze(self, user_message):
        self.last_prompt = user_message
        passages = {
            m.group(1): m.group(2)
            for m in re.finditer(r'<passage id="(P\d+)" clause="([^"]*)"', user_message)
        }  # passage_id -> clause
        by_clause = {v: k for k, v in passages.items() if v}
        return self.builder(by_clause)
