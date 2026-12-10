# HackShield Claims - application mobile Flutter

4 ecrans (declaration -> documents et photos -> analyse -> decision) qui parlent au backend Django `projet/backend`.
Flutter n'execute ni OCR, ni YOLOv8, ni RAG : tout est cote serveur.

## Contrat reellement utilise (verifie contre le backend)

| Ecran | Appel | Details |
|---|---|---|
| 1. Declaration | `POST /api/claims/` | JSON `accident_date, location, description, policy_number` -> `{id, claim_id}` |
| 1. (retour arriere) | `PATCH /api/claims/{id}/` | meme corps, le dossier existant est mis a jour |
| 2. Documents | `POST /api/claims/{id}/documents/` | multipart : `file` + `doc_type` (`CLAIM_FORM` ou `INSURANCE_POLICY`) |
| 2. Photos | `POST /api/claims/{id}/images/` | multipart : champ **`image`** |
| 3. Analyse | `POST /api/claims/{id}/submit/` | exige 1 `CLAIM_FORM` + 1 photo ; lance l'OCR (synchrone, timeout 5 min) |
| 3. (relecture) | `GET /api/claims/{id}/` | si un document n'a pas encore `extracted_data` |

`id` (numerique) sert dans les URLs ; `claim_id` (`CLM-001`) sert a l'affichage.
Les champs sans colonne cote Django (type de sinistre, zones, tiers, responsabilite) sont ajoutes en clair a la fin de la description.

## Ce que le backend fournit aujourd'hui (et ce qui manque)

| Section de l'app | Source reelle | Etat |
|---|---|---|
| Informations extraites (OCR) | `documents[].extracted_data` | OK |
| Points d'attention | `extracted_data.meta.warnings` | OK (pas un score de fraude) |
| Degats detectes (YOLOv8) | `images[].detections` | affiche "non execute" tant que c'est `null` |
| Clauses du contrat (RAG) | - | pas de champ dans l'API |
| Decision finale | `status` (`APPROVED`/`REJECTED`/`MANUAL_REVIEW`) | `PROCESSING` -> "Dossier en cours de traitement" |
| Rapport PDF | - | pas d'endpoint : bouton masque |

Aucune valeur n'est inventee : une analyse non executee est signalee comme telle.
Dans `views.py`, `submit` laisse le dossier en `PROCESSING` (voir le `TODO` : YOLO, RAG et decision ne sont pas branches).

## Lancer

Backend (une fois) :
```bash
cd backend
python manage.py makemigrations claims && python manage.py migrate   # le zip ne contient pas migrations/
python manage.py runserver 0.0.0.0:8000                              # 0.0.0.0 : indispensable pour le telephone
```
App :
```bash
flutter create . --org ma.enset --project-name hackshield_claims    # genere android/ et ios/ (ne touche pas lib/)
flutter pub get
flutter run                                                         # parle au vrai backend (http://10.0.2.2:8000)
flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8000     # telephone physique : IP du PC
flutter run --dart-define=DEMO=true                                 # mode demo, sans serveur
```
L'URL et le mode demo se changent aussi dans l'appli (engrenage, ecran 1).

### Permissions apres `flutter create`
**Android** `android/app/src/main/AndroidManifest.xml` (avant `<application>`) :
```xml
<uses-permission android:name="android.permission.INTERNET"/>
<uses-permission android:name="android.permission.CAMERA"/>
```
et dans la balise `<application ...>` : `android:usesCleartextTraffic="true"` (backend en http).

**iOS** `ios/Runner/Info.plist` : `NSCameraUsageDescription`, `NSPhotoLibraryUsageDescription`.

## Controles cote app (alignes sur `claims/validators.py`)
PDF uniquement, 10 Mo max, en-tete `%PDF` verifie ; images JPG/PNG/WEBP (pas HEIC), 8 Mo max, 10 Ko min.
Formulaire PDF et au moins une photo obligatoires avant l'analyse (sinon `submit` renvoie 400).

## Limites connues
- Retirer un fichier dans l'app ne le supprime pas du serveur (aucun endpoint DELETE) : il reste analyse.
- Pas d'authentification.
- Code verifie sans SDK Flutter : le modele (`lib/models/claim.dart`) a ete compile et execute contre une vraie reponse du backend, mais lancez `flutter analyze` et `flutter test`.
