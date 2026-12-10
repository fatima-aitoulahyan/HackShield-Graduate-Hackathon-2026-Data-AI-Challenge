from ..analyzer import PolicyAnalyzer, to_public_json
from ..chunker import chunk_pages
from ..pdf_loader import extract_pages
from ..schemas import Coverage
from .conftest import ScriptedLLM


def collision_answer(by_clause):
    return {
        "coverage": "covered",
        "applicable_clauses": [
            {"passage_id": by_clause["2"], "clause": "2", "type": "coverage",
             "reason": "Collision covered",
             "quote": "Les collisions avec un autre vehicule ou un obstacle"},
            {"passage_id": by_clause["4"], "clause": "4", "type": "deductible",
             "reason": "Deductible applies", "amount": 2000, "currency": "MAD",
             "quote": "Une franchise de 2 000 MAD reste a la charge"},
        ],
    }


def test_chunking_keeps_clause_and_page(policy_pdf):
    passages = chunk_pages(extract_pages(policy_pdf))
    by_clause = {p.clause: p for p in passages if p.clause}
    assert set(by_clause) == {"1", "2", "3", "4", "5"}
    assert by_clause["2"].page_start == 1
    assert by_clause["3"].page_start == 2 and by_clause["4"].page_start == 2
    assert "2 000 MAD" in by_clause["4"].text


def test_covered_collision_with_deductible(policy_pdf, embedder):
    llm = ScriptedLLM(collision_answer)
    res = PolicyAnalyzer(llm, embedder).analyze(
        policy_pdf, "Collision avec un autre vehicule a un carrefour, dommages au vehicule.")
    out = to_public_json(res)
    assert out["coverage"] == "covered"
    c2, c4 = out["applicable_clauses"]
    assert (c2["clause"], c2["page"]) == ("2", 1)
    assert (c4["clause"], c4["page"], c4["amount"]) == ("4", 2, 2000)
    assert "collisions" in c2["passage"] and "franchise" in c4["passage"]
    # la franchise (clause 4) a bien été retrouvée grâce aux requêtes complémentaires
    assert "Clause 4" in llm.last_prompt


def test_intentional_damage_is_not_covered(policy_pdf, embedder):
    def answer(bc):
        return {"coverage": "not_covered", "applicable_clauses": [
            {"passage_id": bc["3"], "clause": "3", "type": "exclusion",
             "reason": "Voluntary damage excluded",
             "quote": "Les dommages volontaires causes par l'assure"}]}
    res = PolicyAnalyzer(ScriptedLLM(answer), embedder).analyze(
        policy_pdf, "L'assure a volontairement endommage son vehicule.")
    assert res.coverage == Coverage.NOT_COVERED
    assert res.applicable_clauses[0].page == 2


def test_hallucinated_quote_is_rejected_and_downgraded(policy_pdf, embedder):
    def answer(bc):
        return {"coverage": "covered", "applicable_clauses": [
            {"passage_id": bc["2"], "clause": "2", "type": "coverage",
             "reason": "Theft covered",
             "quote": "Le vol du vehicule est couvert en toutes circonstances"}]}
    res = PolicyAnalyzer(ScriptedLLM(answer), embedder).analyze(
        policy_pdf, "Mon vehicule a ete vole.")
    assert res.coverage == Coverage.NEEDS_REVIEW
    assert res.applicable_clauses == []
    assert any("citation absente" in w for w in res.warnings)


def test_unknown_passage_and_fake_amount(policy_pdf, embedder):
    def answer(bc):
        return {"coverage": "covered", "applicable_clauses": [
            {"passage_id": "P99", "clause": "9", "type": "coverage",
             "reason": "x", "quote": "n'importe quoi"},
            {"passage_id": bc["2"], "clause": "2", "type": "coverage", "reason": "ok",
             "quote": "sont couvertes", "amount": 500}]}
    res = PolicyAnalyzer(ScriptedLLM(answer), embedder).analyze(policy_pdf, "collision")
    assert res.coverage == Coverage.COVERED
    assert len(res.applicable_clauses) == 1
    assert res.applicable_clauses[0].amount is None  # montant inventé écarté
    assert len(res.warnings) == 2


def test_not_covered_without_explicit_exclusion_needs_review(policy_pdf, embedder):
    res = PolicyAnalyzer(ScriptedLLM(lambda bc: {
        "coverage": "not_covered", "applicable_clauses": []}), embedder).analyze(
        policy_pdf, "Incendie du vehicule dans un garage.")
    assert res.coverage == Coverage.NEEDS_REVIEW
    assert "absence" in res.review_reason.lower()


def test_llm_needs_review_is_propagated(policy_pdf, embedder):
    res = PolicyAnalyzer(ScriptedLLM(lambda bc: {
        "coverage": "needs_review", "applicable_clauses": [],
        "review_reason": "Caractere volontaire du dommage inconnu"}), embedder).analyze(
        policy_pdf, "Le vehicule a ete endommage, circonstances inconnues.")
    assert res.coverage == Coverage.NEEDS_REVIEW
    assert "volontaire" in res.review_reason


def test_empty_declaration_and_irrelevance_skip_llm(policy_pdf, embedder):
    class Boom:
        def analyze(self, m): raise AssertionError("LLM ne doit pas être appelé")
    a = PolicyAnalyzer(Boom(), embedder, min_relevance=0.99)
    assert a.analyze(policy_pdf, "  ").coverage == Coverage.NEEDS_REVIEW
    assert a.analyze(policy_pdf, "recette de couscous").coverage == Coverage.NEEDS_REVIEW


def test_index_cache_roundtrip(policy_pdf, embedder, tmp_path):
    a = PolicyAnalyzer(ScriptedLLM(collision_answer), embedder, cache_dir=tmp_path / "idx")
    a.analyze(policy_pdf, "collision")
    assert any((tmp_path / "idx").iterdir())
    res = a.analyze(policy_pdf, "collision")  # 2e appel : chargé depuis le cache
    assert res.coverage == Coverage.COVERED
