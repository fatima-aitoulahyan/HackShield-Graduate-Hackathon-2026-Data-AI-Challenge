HackShield — Déclaration et analyse automatisée de sinistres autoGraduate Hackathon 2026 — Data & AI ChallengeUne application mobile + une API + des modules d'IA qui lisent les documents d'un sinistre, analysent les photos du véhicule, vérifient le contrat d'assurance et préparent une décision explicable.Démo vidéo : Voir la démo sur YouTubeLe problèmeTraiter un sinistre auto est lent : il faut lire un formulaire, regarder des photos, retrouver la bonne clause dans un contrat PDF, puis justifier la décision. HackShield automatise ces étapes, cite toujours ses sources (page et passage du contrat) et renvoie le dossier à un humain dès que les preuves sont insuffisantes.Architecture┌──────────────────┐   HTTP / JSON    ┌────────────────────────┐   import Python   ┌───────────────────────────┐
│  App mobile      │ ───────────────► │  Backend Django (DRF)  │ ────────────────► │  ai_services/             │
│  Flutter         │ ◄─────────────── │  backend/claims        │ ◄──────────────── │  • document_intelligence  │
│  (4 écrans)      │                  │  SQLite / PostgreSQL   │                   │  • insurance_policy_      │
└──────────────────┘                  └────────────────────────┘                   │    analysis (RAG)         │
                                                                                   │  • YOLOv8 (best.pt)       │
                                                                                   └───────────────────────────┘
ModuleRôleTechnologiesApplication mobileDéclaration, envoi des pièces, résultats, décisionFlutter, ProviderBackendAPI REST, stockage des dossiers, documents et images, orchestration des services IADjango, Django REST FrameworkDocument IntelligencePDF / image → JSON structuré (date, lieu, type de sinistre, zones touchées, n° de police, plaque)PyMuPDF, Tesseract (OCR), règles + secours LLMVehicle DamageDétection des dégâts sur les photosYOLOv8 (ultralytics), modèle entraîné best.ptInsurance Policy AnalysisQuelles clauses du contrat s'appliquent, avec page et citationRAG : FAISS + sentence-transformers + GeminiStructure du dépôt.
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
Adaptez cet arbre si vos dossiers sont organisés différemment dans le dépôt.InstallationPrérequisPython 3.11+Tesseract OCR avec le pack françaisLinux : sudo apt install tesseract-ocr tesseract-ocr-fraWindows : installateur UB MannheimFlutter SDK 3.3+ (pour l'application mobile)Une clé API Gemini (optionnelle, voir plus bas)1. BackendBashcd backend
python -m venv venv
source venv/bin/activate            # Windows : venv\Scripts\activate
pip install -r requirements.txt

python manage.py makemigrations claims
python manage.py migrate
python manage.py createsuperuser    # optionnel : accès à /admin
python manage.py runserver 0.0.0.0:8000
0.0.0.0 est indispensable pour qu'un téléphone ou un émulateur puisse joindre le serveur.En développement, ALLOWED_HOSTS = ["*"] — à restreindre en production.2. Variables d'environnement (modules IA)Créez un fichier .env (non versionné) :Extrait de codeGEMINI_API_KEY=votre_cle
# Optionnel
HACKSHIELD_LLM_MODEL=gemini-2.5-flash       # analyse du contrat
DOC_INTEL_LLM_MODEL=gemini-2.5-flash        # secours LLM de l'extraction
Sans clé, l'extraction de documents fonctionne quand même (règles + OCR). Seul le secours LLM et l'analyse RAG du contrat sont désactivés.3. Application mobileBashcd hackshield_app
flutter create . --org ma.enset --project-name hackshield_claims   # génère android/ et ios/
flutter pub get
flutter run                                                        # backend : http://10.0.2.2:8000
CasCommandeÉmulateur Androidflutter runTéléphone physique (même Wi-Fi)flutter run --dart-define=API_BASE_URL=http://<IP-du-PC>:8000Mode démo, sans serveurflutter run --dart-define=DEMO=trueL'URL et le mode démo se changent aussi dans l'app (icône ⚙️ de l'écran 1).Permissions Android (android/app/src/main/AndroidManifest.xml) :XML<uses-permission android:name="android.permission.INTERNET"/>
<uses-permission android:name="android.permission.CAMERA"/>
<!-- dans <application ...> si le backend est en http : -->
android:usesCleartextTraffic="true"
Permissions iOS (Info.plist) : NSCameraUsageDescription, NSPhotoLibraryUsageDescription.APIBase : http://<hôte>:8000/api/MéthodeRouteDescriptionGET/claims/Liste des dossiersPOST/claims/Crée un dossier : accident_date, location, description, policy_numberGET / PATCH/claims/{id}/Lit / modifie un dossier (documents, images, pièces manquantes)POST/claims/{id}/documents/Multipart : file + doc_type (CLAIM_FORM, INSURANCE_POLICY, POLICE_REPORT, DRIVER_LICENSE, ID_CARD, REPAIR_ESTIMATE, OTHER)POST/claims/{id}/images/Multipart : imagePOST/claims/{id}/submit/Vérifie les pièces obligatoires, passe en PROCESSING, lance l'analyse des documentsPOST/claims/{id}/analyze-documents/Relance l'analyse (?force=true pour tout refaire)POST/claims/{id}/documents/{doc_id}/analyze/Analyse un seul documentRègles de validation : PDF/PNG/JPG ≤ 10 Mo pour les documents, JPG/PNG/WEBP ≤ 8 Mo pour les photos, date d'accident non future, un CLAIM_FORM et au moins une photo requis pour soumettre.Exemple :Bashcurl -X POST http://localhost:8000/api/claims/ \
  -H "Content-Type: application/json" \
  -d '{"accident_date":"2026-12-05","location":"Casablanca","description":"Collision au feu rouge"}'
Modules d'IADocument IntelligenceLit un PDF (texte natif, ou OCR pour les pages scannées) ou une image, extrait les champs par règles, puis valide et normalise (validator.py). Une valeur douteuse est mise à null avec un avertissement : le module n'invente jamais une valeur.Bashpython -m ai_services.document_intelligence mon_formulaire.pdf
python -m unittest ai_services.document_intelligence.tests -v
Insurance Policy Analysis (RAG)Découpe le contrat par clause, indexe avec FAISS, retrouve les passages pertinents (garantie, exclusions, franchise, plafond), puis demande au LLM de proposer les clauses applicables.Le LLM propose, le code vérifie : chaque clause doit citer un passage réellement récupéré, la citation doit exister mot pour mot dans le contrat, et un montant doit figurer dans la citation. Sans exclusion explicite vérifiée, le résultat est needs_review (jamais not_covered).Bashpython -m ai_services.insurance_policy_analysis.cli contrat.pdf "Collision avec un autre véhicule au carrefour."
Sortie : coverage ∈ covered | not_covered | needs_review, avec pour chaque clause la page, la citation et le passage original.Détection des dégâts (YOLOv8)Le modèle entraîné est dans ai_services/best.pt. Démonstration : python ai_services/predicat.py (image test1.jpg).Application mobile#ÉcranFonction1DéclarationType, date, lieu, description, dégâts (vue de dessus du véhicule), tiers, responsabilité2Documents et photosFormulaire PDF (obligatoire), contrat PDF, photos (appareil ou galerie), contrôles avant envoi3AnalyseProgression, informations extraites, points d'attention4DécisionCouvert / non couvert / examen humain, explications, clauses citéesLes contrôles côté app (type, taille, en-tête %PDF) reprennent ceux du backend pour éviter les allers-retours inutiles.TestsBash# Backend
cd backend && python manage.py test

# Modules IA
python -m unittest ai_services.document_intelligence.tests -v
pytest ai_services            # le LLM est simulé, aucune clé requise

# Application mobile
cd hackshield_app && flutter analyze && flutter test
État d'avancementFonctionnalitéÉtatApplication mobile (4 écrans) connectée à l'API✅API dossiers / documents / images / soumission✅Extraction de documents (OCR + règles + secours LLM)✅Analyse du contrat par RAG (module autonome)✅ module · 🔧 branchement à l'APIDétection de dégâts YOLOv8 (modèle entraîné)✅ modèle · 🔧 branchement à l'APIDécision finale automatique (APPROVED / REJECTED / MANUAL_REVIEW)🔧 à faireDétection de fraude (cohérence déclaration / documents / photos)🔧 à faireRapport justificatif PDF🔧 à faireAuthentification🔧 à faireTant que la décision n'est pas branchée, un dossier soumis reste en PROCESSING et l'application l'indique clairement plutôt que d'afficher un résultat inventé.Principes de conceptionExplicabilité : toute décision doit s'appuyer sur une page et un passage du contrat.Pas d'invention : une information absente ou douteuse reste vide et génère un avertissement.Humain dans la boucle : preuves insuffisantes ⇒ examen par un gestionnaire.Secrets hors du dépôt : clés API dans .env, jamais commitées.Avant la productionRemplacer SECRET_KEY et mettre DEBUG = False.Restreindre ALLOWED_HOSTS et CORS_ALLOW_ALL_ORIGINS.Passer de SQLite à PostgreSQL (bloc commenté dans settings.py).Ajouter une authentification sur l'API.Servir les fichiers médias hors de Django.
