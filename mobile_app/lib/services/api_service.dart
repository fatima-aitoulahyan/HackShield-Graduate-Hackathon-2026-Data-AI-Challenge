import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';

import '../models/claim.dart';

class ApiException implements Exception {
  final String message;
  final int? statusCode;
  ApiException(this.message, [this.statusCode]);
  @override
  String toString() => message;
}

abstract class ClaimsApi {
  bool get supportsReport;

  Future<ClaimRef> createClaim(ClaimDraft draft);
  Future<void> updateClaim(String id, ClaimDraft draft);
  Future<void> uploadDocument(String id, UploadFile f, DocKind kind);
  Future<void> uploadImage(String id, UploadFile f);

  /// Verifie les pieces obligatoires.
  Future<ClaimResult> submit(String id, {void Function(ClaimStatus)? onProgress});

  /// Lance l'analyse complete (OCR, YOLOv8, RAG, Fraude, Decision, Rapport) via POST /analyze/.
  Future<ClaimResult> analyze(String id);

  Future<ClaimResult> fetchResult(String id);
  Future<ClaimResult> fetchResults(String id);
  Future<String> downloadReport(String id);
}

class HttpClaimsApi implements ClaimsApi {
  HttpClaimsApi(String baseUrl) : _base = baseUrl.trim().replaceAll(RegExp(r'/+$'), '');
  final String _base;
  final http.Client _c = http.Client();
  static const _t = Duration(seconds: 30);
  static const _json = {'Content-Type': 'application/json', 'Accept': 'application/json'};

  @override
  bool get supportsReport => true;

  Uri _u(String p) => Uri.parse('$_base$p');

  dynamic _body(http.Response r) {
    if (r.bodyBytes.isEmpty) return null;
    try {
      return jsonDecode(utf8.decode(r.bodyBytes, allowMalformed: true));
    } catch (_) {
      return null;
    }
  }

  Map<String, dynamic> _decode(http.Response r) {
    final d = _body(r);
    if (r.statusCode >= 200 && r.statusCode < 300) {
      if (d is Map<String, dynamic>) return d;
      if (d == null) return {};
      return {'data': d};
    }
    throw ApiException(_errorMessage(r, d), r.statusCode);
  }

  static const _fieldLabels = {
    'accident_date': 'Date',
    'location': 'Lieu',
    'description': 'Description',
    'policy_number': 'N° de police',
    'file': 'Fichier',
    'image': 'Image',
    'doc_type': 'Type de document',
  };

  static const _docLabels = {
    'CLAIM_FORM': 'formulaire de declaration',
    'INSURANCE_POLICY': 'contrat d\'assurance',
  };

  String _errorMessage(http.Response r, dynamic d) {
    if (d is Map) {
      if (d['detail'] != null) {
        var m = d['detail'].toString();
        final miss = d['missing_documents'];
        if (miss is List && miss.isNotEmpty) {
          m = '${m.replaceAll(RegExp(r'\.$'), '')} : ${miss.map((e) => _docLabels[e] ?? e).join(', ')}.';
        }
        return m;
      }
      final parts = <String>[];
      d.forEach((k, v) {
        final msg = v is List ? v.join(' ') : v.toString();
        parts.add(k == 'non_field_errors' ? msg : '${_fieldLabels[k] ?? k} : $msg');
      });
      if (parts.isNotEmpty) return parts.join('\n');
    }
    final raw = utf8.decode(r.bodyBytes, allowMalformed: true);
    if (r.statusCode == 400 && raw.contains('HTTP_HOST')) {
      return 'Le serveur refuse cette adresse. Ajoutez-la a ALLOWED_HOSTS (backend/config/settings.py).';
    }
    if (r.statusCode == 404) return 'Ressource introuvable sur le serveur (404).';
    return 'Erreur serveur (${r.statusCode}).';
  }

  Future<T> _guard<T>(Future<T> Function() fn) async {
    try {
      return await fn();
    } on SocketException {
      throw ApiException('Serveur injoignable. Verifiez l\'adresse, le Wi-Fi et que le backend ecoute sur 0.0.0.0.');
    } on TimeoutException {
      throw ApiException('Delai depasse. Reessayez.');
    } on http.ClientException catch (e) {
      throw ApiException('Erreur reseau : ${e.message}');
    } on FormatException {
      throw ApiException('Reponse inattendue du serveur.');
    }
  }

  @override
  Future<ClaimRef> createClaim(ClaimDraft d) => _guard(() async {
    final r = await _c.post(_u('/api/claims/'), headers: _json, body: jsonEncode(d.toApi())).timeout(_t);
    return ClaimRef.fromJson(_decode(r));
  });

  @override
  Future<void> updateClaim(String id, ClaimDraft d) => _guard(() async {
    final r = await _c.patch(_u('/api/claims/$id/'), headers: _json, body: jsonEncode(d.toApi())).timeout(_t);
    _decode(r);
  });

  Future<void> _upload(String id, String path, String field, UploadFile f, Map<String, String> fields) =>
      _guard(() async {
        final req = http.MultipartRequest('POST', _u('/api/claims/$id/$path/'))
          ..headers['Accept'] = 'application/json'
          ..fields.addAll(fields);
        req.files.add(await http.MultipartFile.fromPath(field, f.path, filename: f.name));
        final r = await http.Response.fromStream(await _c.send(req).timeout(const Duration(seconds: 120)));
        try {
          _decode(r);
        } on ApiException catch (e) {
          if (e.statusCode == 400 || e.statusCode == 415 || e.statusCode == 422) {
            throw ApiException('${e.message} - remplacez ce fichier.', e.statusCode);
          }
          rethrow;
        }
      });

  @override
  Future<void> uploadDocument(String id, UploadFile f, DocKind kind) =>
      _upload(id, 'documents', 'file', f, {'doc_type': kind.api});

  @override
  Future<void> uploadImage(String id, UploadFile f) => _upload(id, 'images', 'image', f, const {});

  @override
  Future<ClaimResult> submit(String id, {void Function(ClaimStatus)? onProgress}) => _guard(() async {
    onProgress?.call(const ClaimStatus('analyzing', 0.15, 'ocr'));
    final r = await _c.post(_u('/api/claims/$id/submit/'), headers: _json).timeout(const Duration(minutes: 5));
    return ClaimResult.fromClaimJson(_decode(r));
  });

  @override
  Future<ClaimResult> analyze(String id) => _guard(() async {
    final r = await _c.post(_u('/api/claims/$id/analyze/'), headers: _json).timeout(const Duration(minutes: 5));
    return ClaimResult.fromAnalysisJson(_decode(r));
  });

  @override
  Future<ClaimResult> fetchResult(String id) => _guard(() async {
    final r = await _c.get(_u('/api/claims/$id/'), headers: _json).timeout(_t);
    return ClaimResult.fromClaimJson(_decode(r));
  });

  @override
  Future<ClaimResult> fetchResults(String id) => _guard(() async {
    final r = await _c.get(_u('/api/claims/$id/results/'), headers: _json).timeout(_t);
    return ClaimResult.fromAnalysisJson(_decode(r));
  });

  @override
  Future<String> downloadReport(String id) => _guard(() async {
    final r = await _c.get(_u('/api/claims/$id/report/')).timeout(_t);
    if (r.statusCode < 200 || r.statusCode >= 300) {
      throw ApiException(_errorMessage(r, _body(r)), r.statusCode);
    }
    final dir = await getTemporaryDirectory();
    final f = File('${dir.path}/rapport_$id.pdf');
    await f.writeAsBytes(r.bodyBytes);
    return f.path;
  });
}

class MockClaimsApi implements ClaimsApi {
  final Map<String, _MockClaim> _claims = {};
  int _n = 0;

  @override
  bool get supportsReport => true;

  @override
  Future<ClaimRef> createClaim(ClaimDraft d) async {
    await Future.delayed(const Duration(milliseconds: 600));
    final id = (++_n).toString();
    _claims[id] = _MockClaim(d);
    return ClaimRef(id, 'CLM-${id.padLeft(3, '0')}');
  }

  @override
  Future<void> updateClaim(String id, ClaimDraft d) async {
    await Future.delayed(const Duration(milliseconds: 300));
    _claims[id] = _MockClaim(d)
      ..docs.addAll(_claims[id]!.docs)
      ..images.addAll(_claims[id]!.images);
  }

  @override
  Future<void> uploadDocument(String id, UploadFile f, DocKind kind) async {
    await Future.delayed(const Duration(milliseconds: 700));
    if (kind == DocKind.policy) _claims[id]!.docs.add(f.name);
  }

  @override
  Future<void> uploadImage(String id, UploadFile f) async {
    await Future.delayed(const Duration(milliseconds: 500));
    _claims[id]!.images.add(f.name);
  }

  static const _total = 7;

  @override
  Future<ClaimResult> submit(String id, {void Function(ClaimStatus)? onProgress}) async {
    for (var s = 0; s < _total; s++) {
      final p = s / _total;
      onProgress?.call(ClaimStatus('analyzing', p, kPipeline[(p * kPipeline.length).floor()].key));
      await Future.delayed(const Duration(seconds: 1));
    }
    return _claims[id]!.build();
  }

  @override
  Future<ClaimResult> analyze(String id) async => _claims[id]!.build();

  @override
  Future<ClaimResult> fetchResult(String id) async => _claims[id]!.build();

  @override
  Future<ClaimResult> fetchResults(String id) async {
    await Future.delayed(const Duration(milliseconds: 300));
    return _claims[id]!.build();
  }

  @override
  Future<String> downloadReport(String id) async {
    final dir = await getTemporaryDirectory();
    final f = File('${dir.path}/rapport_$id.pdf');
    await f.writeAsString(_minimalPdf(id));
    return f.path;
  }

  String _minimalPdf(String id) {
    final text = 'Rapport justificatif $id (mode demo)';
    final stream = 'BT /F1 18 Tf 60 760 Td ($text) Tj ET';
    final objs = <String>[
      '<< /Type /Catalog /Pages 2 0 R >>',
      '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
      '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>',
      '<< /Length ${stream.length} >>\nstream\n$stream\nendstream',
      '<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
    ];
    final b = StringBuffer('%PDF-1.4\n');
    final offs = <int>[];
    for (var i = 0; i < objs.length; i++) {
      offs.add(b.length);
      b.write('${i + 1} 0 obj\n${objs[i]}\nendobj\n');
    }
    final xref = b.length;
    b.write('xref\n0 ${objs.length + 1}\n0000000000 65535 f \n');
    for (final o in offs) {
      b.write('${o.toString().padLeft(10, '0')} 00000 n \n');
    }
    b.write('trailer\n<< /Size ${objs.length + 1} /Root 1 0 R >>\nstartxref\n$xref\n%%EOF');
    return b.toString();
  }
}

class _MockClaim {
  _MockClaim(this.d);
  final ClaimDraft d;
  final List<String> docs = [];
  final List<String> images = [];

  ClaimResult build() {
    final desc = d.description.toLowerCase();
    final zones = d.zones.isEmpty ? ['porte_av_gauche'] : d.zones.toList();
    final dateStr = d.date == null ? '-' : '${d.date!.day.toString().padLeft(2, '0')}/${d.date!.month.toString().padLeft(2, '0')}/${d.date!.year}';
    final extracted = {
      'Date du sinistre': dateStr,
      'Lieu': d.location.isEmpty ? '-' : d.location,
      'Circonstances': d.description.isEmpty ? '-' : d.description,
      'Type': d.claimType,
    };
    final damages = d.vehicleDamage == true && images.isNotEmpty
        ? zones.map((z) => Damage(kCarZones[z] ?? z, 'Bosse', 'moderee', 0.87)).toList()
        : <Damage>[];
    const clause2 = ClauseRef('Clause 2 - Collisions', 2, 'Les dommages resultant d\'une collision avec un vehicule ou un obstacle sont couverts.', 'covered');
    const clause3 = ClauseRef('Clause 3 - Dommages volontaires', 3, 'Les dommages causes volontairement par l\'assure sont exclus de la garantie.', 'excluded');
    const clause4 = ClauseRef('Clause 4 - Franchise', 4, 'Une franchise de 2 000 MAD reste a la charge de l\'assure.', 'info');

    DecisionType dec;
    List<String> why;
    List<FraudFlag> flags = [];
    List<ClauseRef> clauses;
    double fraud = 0.08;

    if (docs.isEmpty) {
      dec = DecisionType.humanReview;
      why = ['Aucun contrat d\'assurance n\'a ete fourni : la garantie ne peut pas etre verifiee.'];
      clauses = [];
      flags = [const FraudFlag('Contrat manquant', 'medium')];
      fraud = 0.3;
    } else if (d.date != null && d.date!.isAfter(DateTime.now())) {
      dec = DecisionType.humanReview;
      why = ['La date declaree est dans le futur : incoherence a verifier par un gestionnaire.'];
      clauses = [clause2];
      flags = [const FraudFlag('Date contradictoire', 'high')];
      fraud = 0.72;
    } else if (desc.contains('volontaire') || desc.contains('intentionnel')) {
      dec = DecisionType.notCovered;
      why = [
        'La declaration evoque un acte volontaire.',
        'La clause 3 (page 3) exclut les dommages volontaires.',
      ];
      clauses = [clause3];
    } else if (d.vehicleDamage == true && images.isEmpty) {
      dec = DecisionType.humanReview;
      why = ['Des degats sont declares mais aucune photo exploitable n\'a ete fournie.'];
      clauses = [clause2];
      flags = [const FraudFlag('Photos absentes ou illisibles', 'medium')];
      fraud = 0.35;
    } else {
      dec = DecisionType.covered;
      why = [
        'Les photos montrent ${damages.isEmpty ? 'des degats' : 'une bosse'} coherents avec la collision declaree.',
        'La clause 2 (page 2) couvre les collisions.',
        'Aucune incoherence majeure entre la declaration, les documents et les photos.',
        'Une franchise de 2 000 MAD reste a votre charge (clause 4).',
      ];
      clauses = [clause2, clause4];
    }
    return ClaimResult(
      decision: dec,
      confidence: dec == DecisionType.covered ? 0.91 : (dec == DecisionType.notCovered ? 0.88 : 0.55),
      explanations: why,
      damages: damages,
      extracted: extracted,
      clauses: clauses,
      fraudScore: fraud,
      fraudFlags: flags,
      deductible: dec == DecisionType.covered ? 2000 : null,
      processingSeconds: 6.8,
    );
  }
}