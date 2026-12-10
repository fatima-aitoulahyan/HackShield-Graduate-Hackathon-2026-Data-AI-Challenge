# Module 4 – Insurance Policy Analysis (RAG)

Détermine quelles clauses d'un contrat PDF s'appliquent à une déclaration de sinistre,
**avec page et passage original pour chaque clause**.

## Pipeline

| # | Étape | Fichier |
|---|-------|---------|
| 1-2 | Lire le PDF, extraire le texte page par page | `pdf_loader.py` |
| 3 | Découpage par clause (page(s) + texte original conservés) | `chunker.py` |
| 4 | Embeddings (multilingue ; repli local pour tests) | `embeddings.py` |
| 5 | Index FAISS (cosinus), persisté par hash du PDF | `vector_store.py` |
| 6 | Recherche : déclaration + 3 requêtes complémentaires (exclusions, franchise, plafond) | `analyzer.py` |
| 7 | LLM → sortie structurée forcée (tool use), puis **validation par le code** | `llm.py`, `analyzer.py` |

## Utilisation

```python
from ai_services.insurance_policy_analysis import PolicyAnalyzer, AnthropicLLM, to_public_json

analyzer = PolicyAnalyzer(AnthropicLLM(), cache_dir=".policy_index")
result = analyzer.analyze("contrat.pdf", "Collision avec un autre véhicule au carrefour.")
payload = to_public_json(result)          # dict JSON-serialisable
```

`declaration` peut aussi être un dict (sortie des modules précédents) : il est aplati en texte.

## Sortie

```json
{
  "coverage": "covered",
  "applicable_clauses": [
    {"clause": "2", "type": "coverage", "reason": "Collision covered",
     "page": 1, "quote": "Les collisions avec un autre vehicule ou un obstacle",
     "passage": "Clause 2 : Garanties. Les collisions ... sont couvertes.", "passage_id": "P1"},
    {"clause": "4", "type": "deductible", "reason": "Deductible applies",
     "amount": 2000, "currency": "MAD", "page": 2,
     "quote": "Une franchise de 2 000 MAD reste a la charge",
     "passage": "Clause 4 : Franchise. ...", "passage_id": "P2"}
  ]
}
```

`coverage` ∈ `covered` | `not_covered` | `needs_review` (+ `review_reason`, `warnings`).

## Garde-fous anti-invention

Le LLM propose, le code vérifie :
- chaque clause doit référencer un passage réellement récupéré ;
- la `quote` doit exister **mot pour mot** dans ce passage (insensible casse/espaces) ;
- `amount` doit apparaître dans la citation (« 2 000 » → 2000) ;
- page, numéro de clause et passage viennent des métadonnées du PDF, pas du LLM ;
- `covered` exige ≥ 1 clause de garantie vérifiée et aucune exclusion ;
- `not_covered` exige une exclusion explicite vérifiée : **l'absence de garantie n'est pas une preuve de non-garantie** → `needs_review` ;
- aucun passage pertinent (`min_relevance`) → `needs_review` sans appel LLM.

## Configuration

- `ANTHROPIC_API_KEY` ; modèle via `HACKSHIELD_LLM_MODEL` (défaut `claude-sonnet-5-5`).
- Embeddings : `paraphrase-multilingual-MiniLM-L12-v2` (FR/AR/EN). Si `sentence-transformers`
  est absent, repli sur `HashingEmbedder` (lexical, à éviter en production).
- `min_relevance` : à **calibrer** sur de vrais contrats avec le modèle choisi.
- PDF scanné : erreur explicite `PolicyPDFError` (passer par l'OCR du Module 2).

## Tests

`pip install -r requirements-module4.txt && pytest ai_services` (LLM simulé, aucune clé requise).
