import 'dart:convert';

/// Decision affichee a l'utilisateur.
/// [pending] = le backend n'a pas (encore) rendu de decision de couverture.
enum DecisionType { covered, notCovered, humanReview, pending }

/// Traduit le champ `status` ou `decision` du modele Django `Claim`.
DecisionType decisionFromStatus(dynamic raw) {
  switch ((raw ?? '').toString().toUpperCase()) {
    case 'APPROVED':
    case 'COVERED':
      return DecisionType.covered;
    case 'REJECTED':
    case 'NOT_COVERED':
      return DecisionType.notCovered;
    case 'MANUAL_REVIEW':
    case 'HUMAN_REVIEW':
      return DecisionType.humanReview;
    default: // DRAFT, SUBMITTED, PROCESSING
      return DecisionType.pending;
  }
}

String _s(dynamic v, [String d = '']) => v == null ? d : v.toString();
double? _d(dynamic v) => v == null ? null : double.tryParse(v.toString());
List<dynamic> _l(dynamic v) => v is List ? v : const [];

/// Zones du vehicule selectionnables sur la vue de dessus.
const Map<String, String> kCarZones = {
  'avant': 'Pare-chocs avant',
  'avant_gauche': 'Aile avant gauche',
  'avant_droit': 'Aile avant droite',
  'porte_av_gauche': 'Porte avant gauche',
  'porte_av_droite': 'Porte avant droite',
  'toit': 'Toit',
  'porte_ar_gauche': 'Porte arriere gauche',
  'porte_ar_droite': 'Porte arriere droite',
  'arriere_gauche': 'Aile arriere gauche',
  'arriere_droit': 'Aile arriere droite',
  'arriere': 'Pare-chocs arriere',
};

/// Zones renvoyees par le module Document Intelligence (anglais) -> francais.
String zoneLabelFr(String z) {
  const base = {
    'front_bumper': 'Pare-chocs avant',
    'rear_bumper': 'Pare-chocs arriere',
    'bumper': 'Pare-chocs',
    'hood': 'Capot',
    'trunk': 'Coffre',
    'windshield': 'Pare-brise',
    'rear_window': 'Lunette arriere',
    'window': 'Vitre',
    'headlight': 'Phare',
    'taillight': 'Feu arriere',
    'mirror': 'Retroviseur',
    'roof': 'Toit',
    'wheel': 'Roue',
  };
  if (base.containsKey(z)) return base[z]!;
  final m = RegExp(r'^(left|right)_(?:(front|rear)_)?(door|fender)$').firstMatch(z);
  if (m == null) return z;
  final kind = m[3] == 'door' ? 'Porte' : 'Aile';
  final pos = m[2] == null ? '' : (m[2] == 'front' ? ' avant' : ' arriere');
  final side = m[1] == 'left' ? 'gauche' : 'droite';
  return '$kind$pos $side';
}

const Map<String, String> _accidentTypesFr = {
  'collision': 'Collision',
  'theft': 'Vol',
  'fire': 'Incendie',
  'glass_breakage': 'Bris de glace',
  'natural_event': 'Evenement naturel',
  'vandalism': 'Vandalisme',
};

const kClaimTypes = ['Collision', 'Vol', 'Incendie', 'Bris de glace', 'Vandalisme', 'Autre'];
const kFaultOptions = [
  'Oui, j\'ai cause l\'accident',
  'Non, un tiers est responsable',
  'Responsabilite partagee',
  'Je ne sais pas',
];

class ClaimDraft {
  String claimType;
  DateTime? date;
  String location;
  String description;
  String policyNumber;
  bool? vehicleDamage;
  bool? thirdParties;
  String fault;
  Set<String> zones;

  ClaimDraft({
    this.claimType = 'Collision',
    this.date,
    this.location = '',
    this.description = '',
    this.policyNumber = '',
    this.vehicleDamage,
    this.thirdParties,
    String? fault,
    Set<String>? zones,
  })  : fault = fault ?? kFaultOptions.first,
        zones = zones ?? <String>{};

  static String _yn(bool? v) => v == true ? 'oui' : 'non';

  /// Le backend n'a pas (encore) de colonnes pour le type, les zones, les tiers
  /// et la responsabilite. Pour ne rien perdre (et pour que l'analyse du contrat
  /// les voie), on les ajoute en clair a la fin de la description.
  String get descriptionForApi {
    final zonesTxt = zones.map((z) => kCarZones[z] ?? z).join(', ');
    final extra = StringBuffer('\n\n--- Informations complementaires ---')
      ..write('\nType de sinistre : $claimType')
      ..write('\nDegats sur le vehicule : ${_yn(vehicleDamage)}')
      ..write(vehicleDamage == true && zones.isNotEmpty ? ' ($zonesTxt)' : '')
      ..write('\nAutres personnes impliquees : ${_yn(thirdParties)}')
      ..write('\nResponsabilite : $fault');
    return '${description.trim()}$extra';
  }

  /// Corps JSON de POST/PATCH /api/claims/.
  Map<String, dynamic> toApi() => {
    'accident_date': date == null ? null : date!.toIso8601String().substring(0, 10),
    'location': location.trim(),
    'description': descriptionForApi,
    'policy_number': policyNumber.trim(),
    'claim_type': claimType,
    'vehicle_damage': vehicleDamage ?? false,
    'third_parties': thirdParties ?? false,
    'fault': fault,
    'damage_zones': zones.toList(),
  };

  /// Sauvegarde locale du brouillon (cles propres a l'appli).
  String toJson() => jsonEncode({
    'claim_type': claimType,
    'date': date?.toIso8601String(),
    'location': location,
    'description': description,
    'policy_number': policyNumber,
    'vehicle_damage': vehicleDamage,
    'third_parties': thirdParties,
    'fault': fault,
    'damage_zones': zones.toList(),
  });

  static ClaimDraft fromJson(String src) {
    try {
      final m = jsonDecode(src) as Map<String, dynamic>;
      return ClaimDraft(
        claimType: _s(m['claim_type'], 'Collision'),
        date: m['date'] == null ? null : DateTime.tryParse(_s(m['date'])),
        location: _s(m['location']),
        description: _s(m['description']),
        policyNumber: _s(m['policy_number']),
        vehicleDamage: m['vehicle_damage'] as bool?,
        thirdParties: m['third_parties'] as bool?,
        fault: _s(m['fault'], kFaultOptions.first),
        zones: _l(m['damage_zones']).map((e) => e.toString()).toSet(),
      );
    } catch (_) {
      return ClaimDraft();
    }
  }
}

/// Identifiants renvoyes par POST /api/claims/.
/// [id] (numerique) sert dans les URLs ; [code] (CLM-001) sert a l'affichage.
class ClaimRef {
  final String id;
  final String code;
  const ClaimRef(this.id, this.code);

  factory ClaimRef.fromJson(Map<String, dynamic> j) {
    final id = j['id'];
    if (id == null) throw const FormatException('identifiant manquant');
    return ClaimRef(id.toString(), _s(j['claim_id'], 'CLM-$id'));
  }
}

enum UploadKind { document, image }

/// Type de document, valeurs de `Document.DocType` cote Django.
enum DocKind {
  form('CLAIM_FORM', 'Formulaire de declaration'),
  policy('INSURANCE_POLICY', 'Contrat d\'assurance');

  const DocKind(this.api, this.label);
  final String api;
  final String label;
}

enum UploadState { pending, uploading, done, error }

class UploadFile {
  final String name;
  final String path;
  UploadFile(this.name, this.path);
}

class UploadItem {
  final UploadFile file;
  final UploadKind kind;
  final DocKind? docKind;
  UploadState state = UploadState.pending;
  String? error;
  UploadItem(this.file, this.kind, [this.docKind]);
}

/// Etapes du pipeline backend (ordre d'affichage).
const List<MapEntry<String, String>> kPipeline = [
  MapEntry('ocr', 'Lecture des documents (OCR)'),
  MapEntry('yolo', 'Detection des degats (YOLOv8)'),
  MapEntry('rag', 'Analyse du contrat (RAG)'),
  MapEntry('fraud', 'Controle de coherence (fraude)'),
  MapEntry('decision', 'Decision'),
  MapEntry('report', 'Rapport justificatif'),
];

/// Etat d'avancement affiche pendant l'analyse.
class ClaimStatus {
  final String state; // pending | analyzing | done | failed
  final double progress; // 0..1 (0 = indetermine)
  final String stage;
  final String? message;
  const ClaimStatus(this.state, this.progress, this.stage, [this.message]);

  static const initial = ClaimStatus('pending', 0, 'ocr');
  bool get isDone => state == 'done';
  bool get isFailed => state == 'failed';

  int get stageIndex {
    final i = kPipeline.indexWhere((e) => e.key == stage);
    if (i >= 0) return i;
    return (progress * kPipeline.length).floor().clamp(0, kPipeline.length - 1);
  }
}

class Damage {
  final String part, type, severity;
  final double? confidence;
  const Damage(this.part, this.type, this.severity, this.confidence);

  factory Damage.fromJson(Map<String, dynamic> j, {String defaultPart = 'Zone inconnue'}) => Damage(
    _s(j['part'] ?? j['zone'] ?? j['location'], defaultPart),
    _s(j['type'] ?? j['damage_type'] ?? j['class_name'] ?? j['class'] ?? j['label'] ?? j['name'], 'Degat'),
    _s(j['severity'] ?? j['gravity'], 'moderee').toLowerCase(),
    _d(j['confidence'] ?? j['conf'] ?? j['score']),
  );
}

class ClauseRef {
  final String title, passage, verdict;
  final int? page;
  const ClauseRef(this.title, this.page, this.passage, this.verdict);
}

class FraudFlag {
  final String label, severity;
  const FraudFlag(this.label, this.severity);
}

class ClaimResult {
  final DecisionType decision;
  final double? confidence;
  final List<String> explanations;
  final List<Damage> damages;
  final Map<String, String> extracted;
  final List<ClauseRef> clauses;
  final double? fraudScore;
  final List<FraudFlag> fraudFlags;
  final double? deductible;
  final double? processingSeconds;

  /// Indique si le serveur a reellement produit chaque analyse.
  /// (Un resultat vide n'est pas la meme chose qu'une analyse non executee.)
  final bool damagesAvailable;
  final bool clausesAvailable;
  final bool fraudAvailable;

  /// Au moins un document n'a pas encore de `extracted_data`.
  final bool documentsPending;

  const ClaimResult({
    required this.decision,
    this.confidence,
    this.explanations = const [],
    this.damages = const [],
    this.extracted = const {},
    this.clauses = const [],
    this.fraudScore,
    this.fraudFlags = const [],
    this.deductible,
    this.processingSeconds,
    this.damagesAvailable = true,
    this.clausesAvailable = true,
    this.fraudAvailable = true,
    this.documentsPending = false,
  });

  /// Construit le resultat a partir du JSON renvoye par
  /// `POST /api/claims/{id}/analyze/` ou `GET /api/claims/{id}/results/`.
  factory ClaimResult.fromAnalysisJson(Map<String, dynamic> j) {
    // --- 1. Document Intelligence (OCR) ----------------------------------
    final docAnalysis = j['document_analysis'] is Map ? j['document_analysis'] as Map : const {};
    final data = docAnalysis['data'] is Map ? docAnalysis['data'] as Map : const {};
    final extracted = <String, String>{};

    if (data['accident_date'] != null) {
      final dt = DateTime.tryParse(data['accident_date'].toString());
      extracted['Date du sinistre'] = dt == null
          ? data['accident_date'].toString()
          : '${dt.day.toString().padLeft(2, '0')}/${dt.month.toString().padLeft(2, '0')}/${dt.year}';
    }
    if (data['location'] != null) extracted['Lieu'] = data['location'].toString();
    if (data['accident_type'] != null) {
      extracted['Type'] = _accidentTypesFr[data['accident_type']] ?? data['accident_type'].toString();
    }
    final zones = _l(data['declared_damages']);
    if (zones.isNotEmpty) {
      extracted['Degats declares'] = zones.map((z) => zoneLabelFr(z.toString())).join(', ');
    } else if (data['declared_damage'] != null) {
      extracted['Degats declares'] = zoneLabelFr(data['declared_damage'].toString());
    }
    if (data['policy_number'] != null) extracted['NÂ° de police'] = data['policy_number'].toString();
    if (data['vehicle_plate'] != null) extracted['Plaque'] = data['vehicle_plate'].toString();

    // --- 2. Detection des degats (YOLOv8) --------------------------------
    final dmgAnalysis = j['damage_analysis'] is Map ? j['damage_analysis'] as Map : const {};
    final damagesAvailable = dmgAnalysis['available'] == true;
    final damages = <Damage>[];
    final perImage = _l(dmgAnalysis['per_image']);
    for (var n = 0; n < perImage.length; n++) {
      final img = perImage[n];
      if (img is Map) {
        for (final det in _l(img['detections'])) {
          if (det is Map<String, dynamic>) {
            final rawPart = det['vehicle_part'] ?? det['part'];
            final partLabel = rawPart != null ? zoneLabelFr(rawPart.toString()) : 'Photo ${n + 1}';
            damages.add(Damage(
              partLabel,
              _s(det['class_name'] ?? det['type'], 'Degat'),
              _s(det['severity'], 'moderee').toLowerCase(),
              _d(det['confidence']),
            ));
          }
        }
      }
    }

    // --- 3. Clauses du contrat (RAG) -------------------------------------
    final policyAnalysis = j['policy_analysis'] is Map ? j['policy_analysis'] as Map : const {};
    final clausesAvailable = policyAnalysis['available'] == true;
    final coverage = _s(policyAnalysis['coverage']);
    final clauses = <ClauseRef>[];
    double? deductible;

    for (final c in _l(policyAnalysis['applicable_clauses'])) {
      if (c is Map) {
        final numClause = _s(c['clause']);
        final cType = _s(c['type']);
        final reason = _s(c['reason']);
        final title = reason.isNotEmpty
            ? 'Clause $numClause â€” $reason'
            : 'Clause $numClause ($cType)';
        final page = int.tryParse(_s(c['page']));
        final passage = _s(c['quote']).isNotEmpty ? _s(c['quote']) : _s(c['passage']);
        final verdict = (cType == 'exclusion' || coverage == 'not_covered') ? 'excluded' : 'covered';
        clauses.add(ClauseRef(title, page, passage, verdict));

        if (cType == 'deductible' && c['amount'] != null) {
          deductible = _d(c['amount']);
        }
      }
    }

    // --- 4. Fraude & coherence -------------------------------------------
    final fraudAnalysis = j['fraud_analysis'] is Map ? j['fraud_analysis'] as Map : const {};
    final fraudAvailable = fraudAnalysis.isNotEmpty && fraudAnalysis['fraud_score'] != null;
    double? fraudScore = _d(fraudAnalysis['fraud_score']);
    if (fraudScore != null && fraudScore > 1.0) {
      fraudScore = (fraudScore / 100.0).clamp(0.0, 1.0);
    }

    final flags = <FraudFlag>[];
    for (final ind in _l(fraudAnalysis['indicators'])) {
      if (ind is Map) {
        final w = _d(ind['weight']) ?? 0;
        final sev = w >= 25 ? 'high' : 'medium';
        flags.add(FraudFlag(_s(ind['description'], _s(ind['type'])), sev));
      }
    }

    // --- 5. Decision & explications --------------------------------------
    final decision = decisionFromStatus(j['decision'] ?? j['claim_status']);
    final explanations = _l(j['explanation']).map((e) => e.toString()).toList();
    if (explanations.isEmpty && policyAnalysis['review_reason'] != null) {
      explanations.add(policyAnalysis['review_reason'].toString());
    }

    return ClaimResult(
      decision: decision,
      explanations: explanations,
      damages: damages,
      extracted: extracted,
      clauses: clauses,
      fraudScore: fraudScore,
      fraudFlags: flags,
      deductible: deductible,
      damagesAvailable: damagesAvailable,
      clausesAvailable: clausesAvailable,
      fraudAvailable: fraudAvailable,
      documentsPending: false,
    );
  }

  /// Construit le resultat a partir du JSON d'un dossier
  /// (reponse de `POST /submit/` ou `GET /api/claims/{id}/`) :
  /// `status`, `documents[].extracted_data`, `images[].detections`.
  factory ClaimResult.fromClaimJson(Map<String, dynamic> j) {
    final docs = _l(j['documents']).whereType<Map<String, dynamic>>().toList();
    final images = _l(j['images']).whereType<Map<String, dynamic>>().toList();

    // --- OCR / Document Intelligence -------------------------------------
    final fields = <String, dynamic>{};
    final flags = <FraudFlag>[];
    double? completeness;
    var pendingDocs = false;
    // Le formulaire de declaration passe en premier : ses valeurs priment.
    docs.sort((a, b) => (a['doc_type'] == 'CLAIM_FORM' ? 0 : 1).compareTo(b['doc_type'] == 'CLAIM_FORM' ? 0 : 1));
    for (final d in docs) {
      final ed = d['extracted_data'];
      if (ed is! Map) {
        pendingDocs = true;
        continue;
      }
      if (ed['error'] != null) {
        flags.add(FraudFlag('Lecture impossible de "${_s(d['original_name'], 'document')}" : ${ed['error']}', 'medium'));
        continue;
      }
      final isForm = d['doc_type'] == 'CLAIM_FORM';
      final data = ed['data'];
      if (data is Map) {
        data.forEach((k, v) {
          // Un contrat ne renseigne que la police et la plaque ; le reste vient du formulaire.
          if (!isForm && k != 'policy_number' && k != 'vehicle_plate') return;
          if (v != null && !(v is List && v.isEmpty) && fields[k.toString()] == null) fields[k.toString()] = v;
        });
      }
      final meta = ed['meta'];
      if (meta is Map) {
        final c = _d(meta['completeness']);
        if (c != null && isForm) completeness = c;
        for (final w in _l(meta['warnings'])) {
          // Champs manquants / dates : pertinents seulement pour le formulaire.
          if (!isForm && !w.toString().startsWith('ocr_unavailable')) continue;
          final f = _warningToFlag(w.toString());
          if (f != null && !flags.any((e) => e.label == f.label)) flags.add(f);
        }
      }
    }

    final extracted = <String, String>{};
    if (fields['accident_date'] != null) {
      final dt = DateTime.tryParse(fields['accident_date'].toString());
      extracted['Date du sinistre'] = dt == null
          ? fields['accident_date'].toString()
          : '${dt.day.toString().padLeft(2, '0')}/${dt.month.toString().padLeft(2, '0')}/${dt.year}';
    }
    if (fields['location'] != null) extracted['Lieu'] = fields['location'].toString();
    if (fields['accident_type'] != null) {
      extracted['Type'] = _accidentTypesFr[fields['accident_type']] ?? fields['accident_type'].toString();
    }
    final zones = _l(fields['declared_damages']);
    if (zones.isNotEmpty) extracted['Degats declares'] = zones.map((z) => zoneLabelFr(z.toString())).join(', ');
    if (fields['policy_number'] != null) extracted['NÂ° de police'] = fields['policy_number'].toString();
    if (fields['vehicle_plate'] != null) extracted['Plaque'] = fields['vehicle_plate'].toString();
    if (completeness != null) extracted['Completude'] = '${(completeness * 100).round()} %';

    // --- Detection des degats (YOLOv8) -----------------------------------
    var damagesAvailable = images.isNotEmpty && images.every((i) => i['detections'] != null);
    final damages = <Damage>[];
    for (var n = 0; n < images.length; n++) {
      var det = images[n]['detections'];
      if (det is Map) det = det['detections'] ?? det['boxes'] ?? det['damages'];
      for (final e in _l(det)) {
        if (e is Map<String, dynamic>) damages.add(Damage.fromJson(e, defaultPart: 'Photo ${n + 1}'));
      }
    }
    if (images.isEmpty) damagesAvailable = false;

    // --- Decision --------------------------------------------------------
    final decision = decisionFromStatus(j['status']);
    final why = <String>[];
    if (decision == DecisionType.pending) {
      if (extracted.isNotEmpty) why.add('Les documents ont ete lus par le serveur (OCR).');
      why.add('La decision de couverture n\'est pas encore produite par le serveur : '
          'le dossier reste "${_s(j['status']).toLowerCase()}" en attendant l\'analyse du contrat.');
    }

    return ClaimResult(
      decision: decision,
      explanations: why,
      damages: damages,
      extracted: extracted,
      fraudFlags: flags,
      damagesAvailable: damagesAvailable,
      clausesAvailable: false,
      fraudAvailable: false,
      documentsPending: pendingDocs,
    );
  }
}

const Map<String, String> _missingLabels = {
  'accident_date': 'date',
  'location': 'lieu',
  'accident_type': 'type de sinistre',
  'declared_damage': 'zone de degats',
};

/// Traduit les avertissements techniques du validateur OCR.
FraudFlag? _warningToFlag(String w) {
  final i = w.indexOf(':');
  final code = i < 0 ? w : w.substring(0, i);
  final arg = i < 0 ? '' : w.substring(i + 1);
  switch (code) {
    case 'accident_date_in_future':
      return FraudFlag('Date du sinistre dans le futur sur le document ($arg)', 'high');
    case 'accident_date_invalid':
    case 'accident_date_implausible':
      return FraudFlag('Date du sinistre illisible ou invraisemblable sur le document ($arg)', 'medium');
    case 'accident_type_unknown':
      return FraudFlag('Type de sinistre non reconnu dans le document ($arg)', 'low');
    case 'damage_zone_unknown':
      return FraudFlag('Zone de degats non reconnue dans le document ($arg)', 'low');
    case 'ocr_unavailable_for_scanned_pages':
      return const FraudFlag('Pages scannees non lues : l\'OCR (Tesseract) est absent du serveur', 'medium');
    case 'missing_field':
      return FraudFlag('Information absente du document : ${_missingLabels[arg] ?? arg}', 'low');
    default:
      return null;
  }
}

