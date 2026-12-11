# Résultats - équipe CodeCoven (HackShield 2026)

Réponse à `RESULTS_EXPECTATIONS.md`. Rapport complet : `docs/Rapport_CodeCoven_HackShield.pdf`.
Vidéo de démonstration : https://youtu.be/Wj5wCVctVC0

## Fichier de sortie minimum

`results/example-decision.json` : sortie réelle de l'API pour le dossier de test CLM-003.

| Champ indispensable | Champ dans notre sortie |
|---|---|
| identifiant du dossier | `claim_id` |
| décision | `decision` (`covered` / `not_covered` / `undetermined`) |
| routage | `route` (`automatic` / `human_review`) et `needs_human_review` |
| risque de fraude | `fraud_risk` (low / medium / high) et `fraud_score` (0-1) |
| preuves citées | `citations` (clause, page, extrait vérifié) et `damages_detected` |
| confiance | `confidence` : **non calculée par l'API** (`null`) - limite documentée |

Les 4 cas synthétiques produisent le même format dans `results/decisions/CLM-SYN-00X.json`
(généré par `python synthetic_test_kit/run_synthetic_cases.py`).

## Tests minimaux

| Cas | Résultat attendu | Résultat obtenu |
|---|---|---|
| CLM-SYN-001 | covered, route automatique, risque faible, franchise appliquée | HUMAN_REVIEW, risque MEDIUM - **incorrect** (non approuvé) |
| CLM-SYN-002 | revue humaine, pièce importante manquante | HUMAN_REVIEW, risque LOW - **correct** |
| CLM-SYN-003 | revue fraude, contradictions signalées, pas d'accusation | HUMAN_REVIEW, risque MEDIUM, sans accusation - **correct** |
| CLM-SYN-004 | not_covered, citation de la clause d'exclusion | HUMAN_REVIEW, risque LOW - **incorrect** (exclusion non appliquée) |

Source : `results/synthetic_api_results.json` ; rapports PDF : `results/synthetic_reports/`.
Bilan : 2/4 décisions correctes, 100 % de revue humaine. Comportement prudent : aucune approbation
ni aucun refus à tort, mais aucune décision automatique sur ces cas.

Les cas synthétiques (JSON + SVG + devis texte) sont convertis au format de l'API (PDF + photos)
par `synthetic_test_kit/`. Dossiers de test supplémentaires passés dans l'API :

| Dossier | Situation | Résultat |
|---|---|---|
| CLM-002 | dossier sans aucun document | pièces obligatoires manquantes détectées (`CLAIM_FORM`) |
| CLM-003 | collision, formulaire + contrat + photo | COVERED, clauses 2/7/8 citées, risque LOW (0/100) |
| CLM-007 | description inintelligible, dommages contradictoires, date incohérente | HUMAN_REVIEW, DATE_MISMATCH, risque MEDIUM (30/100) |

## Métriques

### Décision et routage

| Métrique (4 cas synthétiques) | Valeur |
|---|---|
| Exactitude des décisions | 50 % (2/4) |
| Précision de la revue humaine (dossiers envoyés en revue qui devaient l'être) | 50 % (2/4) |
| Précision du routage automatique | non définie (aucune décision automatique) |
| Taux de revue humaine / abstention | 100 % |
| Décisions à tort (approbation ou refus erroné) | 0 |
Taux de décisions sans citation : toutes les décisions de l'API citent la clause de garantie
appliquée (numéro + page) ; une citation n'est retenue que si son texte existe mot pour mot dans le
passage récupéré du contrat.

### Fraude

- Labels : 4 cas synthétiques (attendus LOW, UNKNOWN, HIGH, LOW ; obtenus MEDIUM, LOW, MEDIUM, LOW).
- Positif = risque MEDIUM ou HIGH (cas UNKNOWN exclu) : précision 50 %, rappel 100 %, F1 0,67 ;
  exactitude du niveau 25 % (1/4).
- Faux positif : CLM-SYN-001 (MEDIUM au lieu de faible). Gravité sous-estimée : CLM-SYN-003 (MEDIUM
  au lieu de HIGH), mais bien envoyé en revue. Aucun faux négatif.
- Trop peu de cas pour une conclusion statistique ; matrice de confusion dans le rapport (section 9).
- Score sur 100 avec niveaux LOW / MEDIUM / HIGH ; exemples observés : CLM-003 = 0/100 (LOW),
  CLM-007 = 30/100 (MEDIUM, DATE_MISMATCH).
- Les contrôles impossibles faute de données sont listés (`checks_skipped`) au lieu d'être supposés
  réussis.

### Extraction et preuves

- Formulaire de déclaration de test : 4/4 champs obligatoires extraits par règles (date, lieu,
  type, dommage déclaré), complétude 1,0, sans LLM ; n° de police et plaque absents renvoyés à `null`.
- Détecteur de dommages YOLOv8-seg (validation VehiDE, 25 époques) :

| Métrique | Boîtes | Masques |
|---|---|---|
| Precision | 0,547 | 0,543 |
| Recall | 0,462 | 0,425 |
| mAP50 | 0,464 | 0,429 |
| mAP50-95 | 0,287 | 0,230 |

- Citations du contrat : numéro de clause, page et extrait vérifié mot pour mot (module RAG).
- EvidenceStore à identifiants `ev-*` : **non implémenté** ; les preuves sont structurées par module
  (document, dommages, contrat, fraude) dans la réponse JSON de l'API.

### Exploitation

| Mesure (dossier CLM-003, CPU) | Valeur |
|---|---|
| Analyse complète | 41,48 s |
| Document Intelligence | 46 ms |
| Détection de dommages (pipeline) | 4,96 s |
| Inférence YOLOv8-seg seule (480 x 640) | 2,52 s |
| Analyse du contrat (embeddings + FAISS + LLM) | 36,22 s |
| Fraude + décision | < 1 ms |

- p95 : non mesuré (un seul dossier chronométré en détail).
- Taux d'échec par agent : toutes les étapes `ok` sur les dossiers testés (`GET /status/`).
- Coût : 1 appel LLM (Gemini) par dossier pour le contrat, +1 si des champs manquent à l'extraction ;
  YOLOv8, OCR et embeddings en local.
- Indisponibilités : document obligatoire absent -> signalé (`missing_documents`) ; donnée manquante
  -> contrôle listé dans `checks_skipped` ; analyse du contrat non concluante -> HUMAN_REVIEW (CLM-007).

## Seuils indicatifs

| Seuil | Situation |
|---|---|
| 100 % des citations vers une preuve existante | citations de clauses vérifiées mot pour mot dans le contrat |
| 100 % des cas ambigus en revue humaine | CLM-SYN-002, CLM-SYN-003 et CLM-007 -> HUMAN_REVIEW ; **limite** : CLM-003 approuvé malgré 3 contrôles non réalisables |
| Aucune fraude présentée comme certaine | avertissement « score indicatif, ne constitue pas une preuve de fraude » dans chaque résultat |
| Cas non utilisés pour régler les prompts | cas synthétiques exécutés après développement |
| Lent mais traçable | historique des étapes (`/status/`), justification et rapport PDF par dossier |

## Code à examiner

| Élément demandé | Emplacement |
|---|---|
| Schéma des sorties | `backend/claims/models.py`, `serializers.py` ; schéma Pydantic du RAG : `ai_services/insurance_policy_analysis/schemas.py` |
| Rejet d'une citation inexistante | `ai_services/insurance_policy_analysis/analyzer.py` (citation vérifiée mot pour mot dans le passage récupéré) |
| Orchestrateur, erreurs et revue humaine | `ai_services/pipeline.py`, `backend/claims/analysis_service.py`, `ai_services/decision_engine/engine.py` |
| Score de fraude et signaux | `ai_services/fraud_detection/checks.py` |
| Tests des cas | `synthetic_test_kit/run_synthetic_cases.py`, `ai_services/tests/test_pipeline.py` |
