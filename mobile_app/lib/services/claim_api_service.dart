import 'dart:convert';
import 'package:http/http.dart' as http;

typedef JsonMap = Map<String, dynamic>;

class ClaimApiService {
  ClaimApiService({
    required this.baseUrl,
    this.timeout = const Duration(seconds: 60),
  });

  final String baseUrl;
  final Duration timeout;

  Uri _uri(String path) {
    final cleanBase = baseUrl.endsWith('/')
        ? baseUrl.substring(0, baseUrl.length - 1)
        : baseUrl;
    final cleanPath = path.startsWith('/') ? path : '/$path';
    return Uri.parse('$cleanBase$cleanPath');
  }

  JsonMap _decodeMap(String body, int statusCode) {
    if (statusCode < 200 || statusCode >= 300) {
      throw Exception('Erreur serveur ($statusCode) : $body');
    }
    if (body.trim().isEmpty) return {};
    final decoded = jsonDecode(body);
    if (decoded is JsonMap) return decoded;
    throw Exception('Réponse JSON inattendue : $body');
  }

  Future<JsonMap> createClaim(JsonMap payload) async {
    final res = await http
        .post(
      _uri('/api/claims/'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode(payload),
    )
        .timeout(timeout);
    return _decodeMap(res.body, res.statusCode);
  }

  Future<List<dynamic>> listClaims() async {
    final res = await http.get(_uri('/api/claims/')).timeout(timeout);
    if (res.statusCode < 200 || res.statusCode >= 300) {
      throw Exception('Erreur serveur (${res.statusCode}) : ${res.body}');
    }
    return jsonDecode(res.body) as List<dynamic>;
  }

  Future<JsonMap> getClaim(String claimId) async {
    final res = await http.get(_uri('/api/claims/$claimId/')).timeout(timeout);
    return _decodeMap(res.body, res.statusCode);
  }

  Future<JsonMap> uploadDocument({
    required String claimId,
    required String docType,
    required String filePath,
  }) async {
    final request = http.MultipartRequest(
      'POST',
      _uri('/api/claims/$claimId/documents/'),
    )
      ..fields['doc_type'] = docType
      ..files.add(await http.MultipartFile.fromPath('file', filePath));

    final streamed = await request.send().timeout(timeout);
    final body = await streamed.stream.bytesToString();
    return _decodeMap(body, streamed.statusCode);
  }

  Future<JsonMap> uploadImage({
    required String claimId,
    required String imagePath,
  }) async {
    final request = http.MultipartRequest(
      'POST',
      _uri('/api/claims/$claimId/images/'),
    )..files.add(await http.MultipartFile.fromPath('image', imagePath));

    final streamed = await request.send().timeout(timeout);
    final body = await streamed.stream.bytesToString();
    return _decodeMap(body, streamed.statusCode);
  }

  F submitClaim(String claimId) async {
    final res = await http
        .post(_uri('/api/claims/$claimId/submit/'))
        .timeout(timeout);
    return _decodeMap(res.body, res.statusCode);
  }
}