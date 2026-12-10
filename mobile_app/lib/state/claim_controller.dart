import 'dart:io';

import 'package:flutter/foundation.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../core/config.dart';
import '../models/claim.dart';
import '../services/api_service.dart';

class ClaimController extends ChangeNotifier {
  ClaimDraft draft = ClaimDraft();
  bool demo = AppConfig.demoDefault;
  String baseUrl = AppConfig.baseUrl;
  late ClaimsApi api;

  String? claimId;
  String? claimCode;
  final List<UploadItem> documents = [];
  final List<UploadItem> images = [];
  ClaimStatus status = ClaimStatus.initial;
  ClaimResult? result;
  String? error;
  bool busy = false;
  bool analyzing = false;
  SharedPreferences? _prefs;
  String? _createdWith;

  Future<void> init() async {
    _prefs = await SharedPreferences.getInstance();
    demo = _prefs!.getBool('demo') ?? demo;
    baseUrl = _prefs!.getString('baseUrl') ?? baseUrl;
    final saved = _prefs!.getString('draft');
    if (saved != null) draft = ClaimDraft.fromJson(saved);
    _buildApi();
  }

  void _buildApi() => api = demo ? MockClaimsApi() : HttpClaimsApi(baseUrl);

  Future<void> saveSettings(bool demoMode, String url) async {
    demo = demoMode;
    baseUrl = url.trim();
    await _prefs?.setBool('demo', demo);
    await _prefs?.setString('baseUrl', baseUrl);
    _buildApi();
    claimId = null;
    claimCode = null;
    _createdWith = null;
    documents.clear();
    images.clear();
    result = null;
    notifyListeners();
  }

  Future<void> saveDraft() async {
    await _prefs?.setString('draft', draft.toJson());
  }

  void touch() => notifyListeners();

  // --- Etape 1 : declaration -------------------------------------------
  Future<bool> submitDeclaration() async {
    busy = true;
    error = null;
    notifyListeners();
    try {
      if (claimId == null) {
        final ref = await api.createClaim(draft);
        claimId = ref.id;
        claimCode = ref.code;
      } else if (_createdWith != draft.toJson()) {
        await api.updateClaim(claimId!, draft);
      }
      _createdWith = draft.toJson();
      await saveDraft();
      return true;
    } on ApiException catch (e) {
      error = e.message;
      return false;
    } finally {
      busy = false;
      notifyListeners();
    }
  }

  // --- Etape 2 : fichiers ----------------------------------------------
  Future<void> addFile(UploadFile f, UploadKind kind, {DocKind docKind = DocKind.form}) async {
    final list = kind == UploadKind.document ? documents : images;
    final item = UploadItem(f, kind, kind == UploadKind.document ? docKind : null);
    list.add(item);
    final problem = await FileValidator.validate(f, kind);
    if (problem != null) {
      item.state = UploadState.error;
      item.error = problem;
      notifyListeners();
      return;
    }
    item.state = UploadState.uploading;
    notifyListeners();
    try {
      if (kind == UploadKind.document) {
        await api.uploadDocument(claimId!, f, item.docKind!);
      } else {
        await api.uploadImage(claimId!, f);
      }
      item.state = UploadState.done;
    } on ApiException catch (e) {
      item.state = UploadState.error;
      item.error = e.message;
    }
    notifyListeners();
  }

  void removeFile(UploadItem item) {
    documents.remove(item);
    images.remove(item);
    notifyListeners();
  }

  int _done(List<UploadItem> l, [DocKind? k]) =>
      l.where((e) => e.state == UploadState.done && (k == null || e.docKind == k)).length;

  bool get hasForm => _done(documents, DocKind.form) > 0;
  bool get hasPolicy => _done(documents, DocKind.policy) > 0;
  bool get hasPhoto => _done(images) > 0;

  bool get uploading => [...documents, ...images].any((e) => e.state == UploadState.uploading);
  bool get hasUploadError => [...documents, ...images].any((e) => e.state == UploadState.error);

  // --- Etape 3 : analyse -----------------------------------------------
  Future<void> runAnalysis() async {
    analyzing = true;
    result = null;
    error = null;
    status = const ClaimStatus('analyzing', 0.15, 'ocr');
    notifyListeners();
    try {
      // 1. Verifie les pieces obligatoires et lance l'OCR des documents
      await api.submit(claimId!, onProgress: (st) {
        status = st;
        notifyListeners();
      });

      // 2. Appelle POST /api/claims/{id}/analyze/ pour lancer YOLOv8, RAG, Fraude, Decision et Rapport
      status = const ClaimStatus('analyzing', 0.45, 'yolo');
      notifyListeners();

      final res = await api.analyze(claimId!);

      status = const ClaimStatus('done', 1, 'report');
      result = res;
    } on ApiException catch (e) {
      status = ClaimStatus('failed', 0, status.stage, e.message);
      error = e.message;
    } finally {
      analyzing = false;
      notifyListeners();
    }
  }

  Future<bool> openDecision() async {
    if (result != null && result!.decision != DecisionType.pending) return true;
    busy = true;
    error = null;
    notifyListeners();
    try {
      result = await api.fetchResults(claimId!);
      return true;
    } on ApiException catch (e) {
      error = e.message;
      return false;
    } finally {
      busy = false;
      notifyListeners();
    }
  }

  void reset() {
    draft = ClaimDraft();
    claimId = null;
    claimCode = null;
    _createdWith = null;
    documents.clear();
    images.clear();
    result = null;
    error = null;
    status = ClaimStatus.initial;
    _prefs?.remove('draft');
    notifyListeners();
  }
}

class FileValidator {
  static Future<String?> validate(UploadFile f, UploadKind kind) async {
    final file = File(f.path);
    if (!await file.exists()) return 'Fichier introuvable.';
    final size = await file.length();
    final lower = f.name.toLowerCase();
    if (kind == UploadKind.document) {
      if (!lower.endsWith('.pdf')) return 'Seuls les fichiers PDF sont acceptes.';
      if (size > AppConfig.maxPdfMb * 1024 * 1024) return 'PDF trop volumineux (max ${AppConfig.maxPdfMb} Mo).';
      final head = await file.openRead(0, 5).fold<List<int>>([], (a, b) => a..addAll(b));
      if (String.fromCharCodes(head).startsWith('%PDF') == false) {
        return 'PDF invalide ou corrompu - remplacez ce fichier.';
      }
    } else {
      final ok = ['.jpg', '.jpeg', '.png', '.webp'].any(lower.endsWith);
      if (!ok) return 'Format d\'image non supporte (JPG, PNG ou WEBP).';
      if (size < 10 * 1024) return 'Image illisible (fichier trop petit).';
      if (size > AppConfig.maxImageMb * 1024 * 1024) return 'Image trop volumineuse (max ${AppConfig.maxImageMb} Mo).';
    }
    return null;
  }
}