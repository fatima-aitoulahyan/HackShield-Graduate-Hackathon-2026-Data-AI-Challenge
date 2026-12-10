import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import '../models/policy_analysis.dart';
import '../services/claim_api_service.dart';
import 'analysis_result_screen.dart';

class ClaimFormScreen extends StatefulWidget {
  const ClaimFormScreen({super.key});

  @override
  State<ClaimFormScreen> createState() => _ClaimFormScreenState();
}

class _ClaimFormScreenState extends State<ClaimFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _baseUrlController = TextEditingController(
    text: 'http://10.0.2.2:8000',
  );
  final _declarationController = TextEditingController(
    text:
    "Collision avec un autre véhicule à un carrefour, dommages à l'avant.",
  );

  String? _selectedPdfPath;
  String? _selectedPdfName;
  String? _selectedImagePath;
  String? _selectedImageName;
  bool _isLoading = false;
  String? _errorMessage;

  @override
  void dispose() {
    _baseUrlController.dispose();
    _declarationController.dispose();
    super.dispose();
  }

  Future<void> _pickPdf() async {
    setState(() => _errorMessage = null);
    final result = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: ['pdf'],
    );
    if (result != null && result.files.single.path != null) {
      setState(() {
        _selectedPdfPath = result.files.single.path!;
        _selectedPdfName = result.files.single.name;
      });
    }
  }

  Future<void> _pickImage() async {
    setState(() => _errorMessage = null);
    final result = await FilePicker.platform.pickFiles(
      type: FileType.image,
    );
    if (result != null && result.files.single.path != null) {
      setState(() {
        _selectedImagePath = result.files.single.path!;
        _selectedImageName = result.files.single.name;
      });
    }
  }

  String? _extractClaimId(Map<String, dynamic> created) {
    final rawId = created['id'] ?? created['claim_id'];
    return rawId?.toString();
  }

  Map<String, dynamic> _extractAnalysisMap(Map<String, dynamic> data) {
    if (data['analysis'] is Map<String, dynamic>) {
      return data['analysis'] as Map<String, dynamic>;
    }
    if (data['policy_analysis'] is Map<String, dynamic>) {
      return data['policy_analysis'] as Map<String, dynamic>;
    }
    return data;
  }

  Future<void> _submitWorkflow() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _isLoading = true;
      _errorMessage = null;
    });

    try {
      final service = ClaimApiService(baseUrl: _baseUrlController.text);
      final declarationText = _declarationController.text.trim();

      // 1. Créer le dossier
      final created = await service.createClaim({
        'declaration': declarationText,
      });
      final claimId = _extractClaimId(created);
      if (claimId == null || claimId.isEmpty) {
        throw Exception('Identifiant de dossier absent dans la réponse : $created');
      }

      // 2. Importer le document PDF si sélectionné
      if (_selectedPdfPath != null) {
        await service.uploadDocument(
          claimId: claimId,
          docType: 'contract',
          filePath: _selectedPdfPath!,
        );
      }

      // 3. Importer la photo si sélectionnée
      if (_selectedImagePath != null) {
        await service.uploadImage(
          claimId: claimId,
          imagePath: _selectedImagePath!,
        );
      }

      // 4. Soumettre le dossier -> PROCESSING
      await service.submitClaim(claimId);

      // 5. Consulter le dossier mis à jour
      final updatedClaim = await service.getClaim(claimId);
      final analysisResult = PolicyAnalysisResult.fromJson(
        _extractAnalysisMap(updatedClaim),
      );

      if (!mounted) return;
      await Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => AnalysisResultScreen(
            declaration: declarationText,
            result: analysisResult,
          ),
        ),
      );
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _errorMessage = e.toString().replaceFirst('Exception: ', '');
      });
    } finally {
      if (mounted) {
        setState(() => _isLoading = false);
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('HackShield — Déclaration Sinistre'),
      ),
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(16),
        child: Form(
          key: _formKey,
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              TextFormField(
                controller: _baseUrlController,
                decoration: const InputDecoration(
                  labelText: 'URL du backend',
                  hintText: 'http://10.0.2.2:8000',
                  border: OutlineInputBorder(),
                ),
                validator: (val) => (val == null || val.trim().isEmpty)
                    ? 'Veuillez renseigner l’URL du backend.'
                    : null,
              ),
              const SizedBox(height: 16),
              TextFormField(
                controller: _declarationController,
                maxLines: 4,
                decoration: const InputDecoration(
                  labelText: 'Déclaration du sinistre',
                  border: OutlineInputBorder(),
                ),
                validator: (val) => (val == null || val.trim().isEmpty)
                    ? 'Veuillez saisir une déclaration.'
                    : null,
              ),
              const SizedBox(height: 16),
              OutlinedButton.icon(
                onPressed: _isLoading ? null : _pickPdf,
                icon: const Icon(Icons.picture_as_pdf),
                label: Text(
                  _selectedPdfName ?? 'Importer un document (PDF)',
                ),
              ),
              const SizedBox(height: 10),
              OutlinedButton.icon(
                onPressed: _isLoading ? null : _pickImage,
                icon: const Icon(Icons.photo),
                label: Text(
                  _selectedImageName ?? 'Importer une photo du sinistre',
                ),
              ),
              const SizedBox(height: 16),
              if (_errorMessage != null) ...[
                Container(
                  padding: const EdgeInsets.all(12),
                  decoration: BoxDecoration(
                    color: Colors.red.withValues(alpha: 0.1),
                    borderRadius: BorderRadius.circular(8),
                    border: Border.all(color: Colors.red),
                  ),
                  child: Text(
                    _errorMessage!,
                    style: const TextStyle(color: Colors.red),
                  ),
                ),
                const SizedBox(height: 16),
              ],
              FilledButton.icon(
                onPressed: _isLoading ? null : _submitWorkflow,
                icon: _isLoading
                    ? const SizedBox(
                  width: 18,
                  height: 18,
                  child: CircularProgressIndicator(
                    strokeWidth: 2,
                    color: Colors.white,
                  ),
                )
                    : const Icon(Icons.send),
                label: Text(
                  _isLoading
                      ? 'Création et soumission en cours...'
                      : 'Créer et soumettre le dossier',
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}