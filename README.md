# 🛡️ HackShield — Déclaration et analyse automatisée de sinistres auto

> **Graduate Hackathon 2026 — Data & AI Challenge**
> Une application mobile + une API + des modules d'IA qui lisent les documents d'un sinistre, analysent les photos du véhicule, vérifient le contrat d'assurance et préparent une décision **explicable**.

**📄 Livrables :** [Rapport PDF](Rapport_CodeCoven_HackShield_final.pdf) · [Résultats et métriques (RESULTS.md)](RESULTS.md) · [Vidéo de démonstration](https://youtu.be/Wj5wCVctVC0)

---

## 📌 Le problème

Traiter un sinistre auto est lent : il faut lire un formulaire, regarder des photos, retrouver la bonne clause dans un contrat PDF, puis justifier la décision. HackShield automatise ces étapes, **cite toujours ses sources** (page et passage du contrat) et renvoie le dossier à un humain dès que les preuves sont insuffisantes.

## 🧩 Architecture

```
┌──────────────────┐   HTTP / JSON    ┌────────────────────────┐   import Python   ┌───────────────────────────┐
│  App mobile      │ ───────────────► │  Backend Django (DRF)  │ ────────────────► │  ai_services/             │
│  Flutter         │ ◄─────────────── │  backend/claims        │ ◄──────────────── │  • document_intelligence  │
│  (4 écrans)      │                  │  SQLite / PostgreSQL   │                   │  • insurance_policy_      │
└──────────────────┘                  └────────────────────────┘                   │    analysis (RAG)         │
                                                                                   │  • YOLOv8 (best.pt)       │
                                                                                   └───────────────────────────┘
```

| Module | Rôle | Technologies |
|---|---|---|
| **Application mobile** | Déclaration, envoi des pièces, résultats, décision | Flutter, Provider |
| **Backend** | API REST, stockage des dossiers, documents et images, orchestration des services IA | Django, Django REST Framework |
| **Document Intelligence** | PDF / image → JSON structuré (date, lieu, type de sinistre, zones touchées, n° de police, plaque) | PyMuPDF, Tesseract (OCR), règles + secours LLM |
| **Vehicle Damage** | Détection des dégâts sur les photos | YOLOv8 (`ultralytics`), modèle entraîné `best.pt` |
| **Insurance Policy Analysis** | Quelles clauses du contrat s'appliquent, avec page et citation | RAG : FAISS + sentence-transformers + Gemini |

## 📁 Structure du dépôt

```
.
├── backend/                     # API Django
│   ├── config/                  # settings, urls
│   ├── claims/                  # modèles, serializers, vues, validateurs, tests
│   └── requirements.txt
├── ai_services/
│   ├── document_intelligence/   # Module 2 : OCR + extraction de champs
│   ├── insurance_policy_analysis/  # Module 4 : RAG sur le contrat
│   ├── predicat.py              # démo YOLOv8 sur une image
│   ├── best.pt                  # poids YOLOv8 entraînés
│   └── requirements.txt
└── hackshield_app/              # application Flutter
    ├── lib/                     # models, services (API), state, screens, widgets
    └── test/
```

> Adaptez cet arbre si vos dossiers sont organisés différemment dans le dépôt.

---

## 🚀 Installation

### Prérequis
- Python 3.11+
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) avec le pack français
  - Linux : `sudo apt install tesseract-ocr tesseract-ocr-fra`
  - Windows : installateur UB Mannheim
- Flutter SDK 3.3+ (pour l'application mobile)
- Une clé API Gemini (optionnelle, voir plus bas)

### 1. Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate            # Windows : venv\Scripts\activate
pip install -r requirements.txt

python manage.py makemigrations claims
python manage.py migrate
python manage.py createsuperuser    # optionnel : accès à /admin
python manage.py runserver 0.0.0.0:8000
```

> `0.0.0.0` est indispensable pour qu'un téléphone ou un émulateur puisse joindre le serveur.
> En développement, `ALLOWED_HOSTS = ["*"]` — **à restreindre en production**.

### 2. Variables d'environnement (modules IA)

Créez un fichier `.env` (non versionné) :

```env
GEMINI_API_KEY=votre_cle
# Optionnel
HACKSHIELD_LLM_MODEL=gemini-2.5-flash       # analyse du contrat
DOC_INTEL_LLM_MODEL=gemini-2.5-flash        # secours LLM de l'extraction
```

Sans clé, l'extraction de documents fonctionne quand même (règles + OCR). Seul le secours LLM et l'analyse RAG du contrat sont désactivés.

### 3. Application mobile

```bash
cd hackshield_app
flutter create . --org ma.enset --project-name hackshield_claims   # génère android/ et ios/
flutter pub get
flutter run                                                        # backend : http://10.0.2.2:8000
```

| Cas | Commande |
|---|---|
| Émulateur Android | `flutter run` |
| Téléphone physique (même Wi-Fi) | `flutter run --dart-define=API_BASE_URL=http://<IP-du-PC>:8000` |
| Mode démo, sans serveur | `flutter run --dart-define=DEMO=true` |

L'URL et le mode démo se changent aussi dans l'app (icône ⚙️ de l'écran 1).

**Permissions Android** (`android/app/src/main/AndroidManifest.xml`) :

```xml
<uses-permission android:name="android.permission.INTERNET"/>
<uses-permission android:name="android.permission.CAMERA"/>
<!-- dans <application ...> si le backend est en http : -->
android:usesCleartextTraffic="true"
```

**Permissions iOS** (`Info.plist`) : `NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription`.

---

## 🔌 API

Base : `http://<hôte>:8000/api/`

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/claims/` | Liste des dossiers |
| `POST` | `/claims/` | Crée un dossier : `accident_date`, `location`, `description`, `policy_number` |
| `GET` / `PATCH` | `/claims/{id}/` | Lit / modifie un dossier (documents, images, pièces manquantes) |
| `POST` | `/claims/{id}/documents/` | Multipart : `file` + `doc_type` (`CLAIM_FORM`, `INSURANCE_POLICY`, `POLICE_REPORT`, `DRIVER_LICENSE`, `ID_CARD`, `REPAIR_ESTIMATE`, `OTHER`) |
| `POST` | `/claims/{id}/images/` | Multipart : `image` |
| `POST` | `/claims/{id}/submit/` | Vérifie les pièces obligatoires, passe en `PROCESSING`, lance l'analyse des documents |
| `POST` | `/claims/{id}/analyze-documents/` | Relance l'analyse (`?force=true` pour tout refaire) |
| `POST` | `/claims/{id}/documents/{doc_id}/analyze/` | Analyse un seul document |

**Règles de validation** : PDF/PNG/JPG ≤ 10 Mo pour les documents, JPG/PNG/WEBP ≤ 8 Mo pour les photos, date d'accident non future, un `CLAIM_FORM` et au moins une photo requis pour soumettre.

Exemple :

```bash
curl -X POST http://localhost:8000/api/claims/ \
  -H "Content-Type: application/json" \
  -d '{"accident_date":"2026-12-05","location":"Casablanca","description":"Collision au feu rouge"}'
```

---

## 🤖 Modules d'IA

### Document Intelligence
Lit un PDF (texte natif, ou OCR pour les pages scannées) ou une image, extrait les champs par règles, puis valide et normalise (`validator.py`). Une valeur douteuse est mise à `null` avec un avertissement : **le module n'invente jamais une valeur**.

```bash
python -m ai_services.document_intelligence mon_formulaire.pdf
python -m unittest ai_services.document_intelligence.tests -v
```

### Insurance Policy Analysis (RAG)
Découpe le contrat par clause, indexe avec FAISS, retrouve les passages pertinents (garantie, exclusions, franchise, plafond), puis demande au LLM de proposer les clauses applicables.
**Le LLM propose, le code vérifie** : chaque clause doit citer un passage réellement récupéré, la citation doit exister mot pour mot dans le contrat, et un montant doit figurer dans la citation. Sans exclusion explicite vérifiée, le résultat est `needs_review` (jamais `not_covered`).

```bash
python -m ai_services.insurance_policy_analysis.cli contrat.pdf "Collision avec un autre véhicule au carrefour."
```

Sortie : `coverage` ∈ `covered` | `not_covered` | `needs_review`, avec pour chaque clause la page, la citation et le passage original.

### Détection des dégâts (YOLOv8)
Le modèle entraîné est dans `ai_services/best.pt`. Démonstration : `python ai_services/predicat.py` (image `test1.jpg`).

---

## 📱 Application mobile

| # | Écran | Fonction |
|---|---|---|
| 1 | Déclaration | Type, date, lieu, description, dégâts (vue de dessus du véhicule), tiers, responsabilité |
| 2 | Documents et photos | Formulaire PDF (obligatoire), contrat PDF, photos (appareil ou galerie), contrôles avant envoi |
| 3 | Analyse | Progression, informations extraites, points d'attention |
| 4 | Décision | Couvert / non couvert / examen humain, explications, clauses citées |

Les contrôles côté app (type, taille, en-tête `%PDF`) reprennent ceux du backend pour éviter les allers-retours inutiles.

---

## 🧪 Tests

```bash
# Backend
cd backend && python manage.py test

# Modules IA
python -m unittest ai_services.document_intelligence.tests -v
pytest ai_services            # le LLM est simulé, aucune clé requise

# Application mobile
cd hackshield_app && flutter analyze && flutter test
```

---

## 🧭 État d'avancement

| Fonctionnalité | État |
|---|---|
| Application mobile (4 écrans) connectée à l'API | ✅ |
| API dossiers / documents / images / soumission | ✅ |
| Extraction de documents (OCR + règles + secours LLM) | ✅ |
| Analyse du contrat par RAG (module autonome) | ✅ module · 🔧 branchement à l'API |
| Détection de dégâts YOLOv8 (modèle entraîné) | ✅ modèle · 🔧 branchement à l'API |
| Décision finale automatique (`APPROVED` / `REJECTED` / `MANUAL_REVIEW`) | 🔧 ✅ |
| Détection de fraude (cohérence déclaration / documents / photos) | 🔧 ✅ |
| Rapport justificatif PDF | 🔧 ✅ |
| Authentification | 🔧 ✅ |

Tant que la décision n'est pas branchée, un dossier soumis reste en `PROCESSING` et l'application l'indique clairement plutôt que d'afficher un résultat inventé.

## 🔒 Principes de conception

- **Explicabilité** : toute décision doit s'appuyer sur une page et un passage du contrat.
- **Pas d'invention** : une information absente ou douteuse reste vide et génère un avertissement.
- **Humain dans la boucle** : preuves insuffisantes ⇒ examen par un gestionnaire.
- **Secrets hors du dépôt** : clés API dans `.env`, jamais commitées.

## ⚠️ Avant la production

- Remplacer `SECRET_KEY` et mettre `DEBUG = False`.
- Restreindre `ALLOWED_HOSTS` et `CORS_ALLOW_ALL_ORIGINS`.
- Passer de SQLite à PostgreSQL (bloc commenté dans `settings.py`).
- Ajouter une authentification sur l'API.
- Servir les fichiers médias hors de Django.


## 📊 Rapport et résultats

| Livrable | Emplacement |
|---|---|
| Rapport final (PDF) | [`Rapport_CodeCoven_HackShield_final.pdf`](Rapport_CodeCoven_HackShield_final.pdf) |
| Résultats et métriques (format `RESULTS_EXPECTATIONS.md`) | [`RESULTS.md`](RESULTS.md) |


## 🎥 Démonstration du projet

Découvrez HackShield en vidéo : présentation de l'application mobile, du backend et des fonctionnalités d'intelligence artificielle.

▶️ **[Voir la démonstration complète sur YouTube](https://youtu.be/Wj5wCVctVC0)**
