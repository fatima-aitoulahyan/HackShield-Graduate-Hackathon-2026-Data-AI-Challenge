import 'dart:io';

import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import 'package:provider/provider.dart';

import '../core/theme.dart';
import '../models/claim.dart';
import '../state/claim_controller.dart';
import '../widgets/common.dart';
import 'analysis_screen.dart';

class DocumentsScreen extends StatelessWidget {
  const DocumentsScreen({super.key});

  Future<void> _pickPdf(BuildContext context, DocKind kind) async {
    final c = context.read<ClaimController>();
    final r = await FilePicker.platform.pickFiles(type: FileType.custom, allowedExtensions: ['pdf'], allowMultiple: true);
    if (r == null) return;
    for (final f in r.files) {
      if (f.path != null) c.addFile(UploadFile(f.name, f.path!), UploadKind.document, docKind: kind);
    }
  }

  Future<void> _pickImage(BuildContext context, ImageSource src) async {
    final c = context.read<ClaimController>();
    final picker = ImagePicker();
    if (src == ImageSource.camera) {
      final x = await picker.pickImage(source: src, imageQuality: 88, maxWidth: 2400);
      if (x != null) c.addFile(UploadFile(x.name, x.path), UploadKind.image);
    } else {
      final xs = await picker.pickMultiImage(imageQuality: 88, maxWidth: 2400);
      for (final x in xs) {
        c.addFile(UploadFile(x.name, x.path), UploadKind.image);
      }
    }
  }

  Future<void> _next(BuildContext context) async {
    final c = context.read<ClaimController>();
    // Pieces exigees par le backend (POST /submit/ renvoie 400 sinon).
    final blocking = <String>[
      if (!c.hasForm) 'Ajoutez le formulaire de declaration (PDF).',
      if (!c.hasPhoto) 'Ajoutez au moins une photo du vehicule.',
    ];
    if (blocking.isNotEmpty) {
      ScaffoldMessenger.of(context)
        ..hideCurrentSnackBar()
        ..showSnackBar(SnackBar(content: Text(blocking.join('\n'))));
      return;
    }
    final warnings = <String>[
      if (!c.hasPolicy) 'Aucun contrat d\'assurance : la garantie ne pourra pas etre verifiee.',
    ];
    if (warnings.isNotEmpty) {
      final go = await showDialog<bool>(
        context: context,
        builder: (_) => AlertDialog(
          title: const Text('Dossier incomplet'),
          content: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
            for (final w in warnings) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text('- $w')),
            const Text('Lancer l\'analyse quand meme ?'),
          ]),
          actions: [
            TextButton(onPressed: () => Navigator.pop(context, false), child: const Text('Completer')),
            TextButton(onPressed: () => Navigator.pop(context, true), child: const Text('Analyser')),
          ],
        ),
      );
      if (go != true) return;
    }
    if (context.mounted) {
      Navigator.push(context, MaterialPageRoute(builder: (_) => const AnalysisScreen()));
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.watch<ClaimController>();
    return StepScaffold(
      percent: 50,
      title: 'Documents et photos',
      subtitle: 'Dossier ${c.claimCode ?? ''}',
      onBack: () => Navigator.pop(context),
      bottom: PrimaryButton(
        'Lancer l\'analyse',
        icon: Icons.auto_awesome,
        loading: c.uploading,
        onPressed: c.hasUploadError ? null : () => _next(context),
      ),
      children: [
        const FieldLabel('Formulaire de declaration (PDF)', required: true),
        _AddTile(icon: Icons.picture_as_pdf_outlined, label: 'Importer le formulaire', onTap: () => _pickPdf(context, DocKind.form)),
        const SizedBox(height: 10),
        for (final it in c.documents.where((e) => e.docKind == DocKind.form)) _FileTile(it),
        const FieldLabel('Contrat d\'assurance (PDF)'),
        _AddTile(icon: Icons.description_outlined, label: 'Importer le contrat', onTap: () => _pickPdf(context, DocKind.policy)),
        const SizedBox(height: 10),
        for (final it in c.documents.where((e) => e.docKind == DocKind.policy)) _FileTile(it),
        const FieldLabel('Photos du vehicule', required: true),
        Row(children: [
          Expanded(child: _AddTile(icon: Icons.photo_camera_outlined, label: 'Photographier', onTap: () => _pickImage(context, ImageSource.camera))),
          const SizedBox(width: 12),
          Expanded(child: _AddTile(icon: Icons.photo_library_outlined, label: 'Galerie', onTap: () => _pickImage(context, ImageSource.gallery))),
        ]),
        const SizedBox(height: 12),
        if (c.images.isNotEmpty)
          GridView.count(
            crossAxisCount: 3,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            mainAxisSpacing: 10,
            crossAxisSpacing: 10,
            children: [for (final it in c.images) _Thumb(it)],
          ),
        if (c.hasUploadError)
          const Padding(
            padding: EdgeInsets.only(top: 14),
            child: Text('Supprimez ou remplacez les fichiers en erreur pour continuer.',
                style: TextStyle(color: AppColors.notCovered, fontSize: 13)),
          ),
      ],
    );
  }
}

class _AddTile extends StatelessWidget {
  const _AddTile({required this.icon, required this.label, required this.onTap});
  final IconData icon;
  final String label;
  final VoidCallback onTap;
  @override
  Widget build(BuildContext context) => InkWell(
        onTap: onTap,
        borderRadius: BorderRadius.circular(12),
        child: Container(
          height: 64,
          decoration: BoxDecoration(
            color: AppColors.tealSoft,
            borderRadius: BorderRadius.circular(12),
            border: Border.all(color: AppColors.teal, width: 1.5),
          ),
          child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [
            Icon(icon, color: AppColors.ink),
            const SizedBox(width: 8),
            Flexible(child: Text(label, style: const TextStyle(fontWeight: FontWeight.w700))),
          ]),
        ),
      );
}

Widget _stateIcon(UploadItem it) {
  switch (it.state) {
    case UploadState.uploading:
    case UploadState.pending:
      return const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2));
    case UploadState.done:
      return const Icon(Icons.check_circle, color: AppColors.covered);
    case UploadState.error:
      return const Icon(Icons.error, color: AppColors.notCovered);
  }
}

class _FileTile extends StatelessWidget {
  const _FileTile(this.it);
  final UploadItem it;
  @override
  Widget build(BuildContext context) => Container(
        margin: const EdgeInsets.only(bottom: 8),
        padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 10),
        decoration: BoxDecoration(
          color: it.state == UploadState.error ? AppColors.notCoveredSoft : Colors.white,
          borderRadius: BorderRadius.circular(12),
          border: Border.all(color: it.state == UploadState.error ? AppColors.notCovered : AppColors.border),
        ),
        child: Row(children: [
          const Icon(Icons.description_outlined, color: AppColors.purple),
          const SizedBox(width: 10),
          Expanded(
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Text(it.file.name, maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontWeight: FontWeight.w600)),
              if (it.error != null)
                Text(it.error!, style: const TextStyle(color: AppColors.notCovered, fontSize: 12)),
            ]),
          ),
          const SizedBox(width: 8),
          _stateIcon(it),
          IconButton(
            visualDensity: VisualDensity.compact,
            icon: const Icon(Icons.close, size: 20),
            onPressed: () => context.read<ClaimController>().removeFile(it),
          ),
        ]),
      );
}

class _Thumb extends StatelessWidget {
  const _Thumb(this.it);
  final UploadItem it;
  @override
  Widget build(BuildContext context) => Stack(fit: StackFit.expand, children: [
        ClipRRect(
          borderRadius: BorderRadius.circular(12),
          child: Image.file(
            File(it.file.path),
            fit: BoxFit.cover,
            errorBuilder: (_, __, ___) => Container(color: AppColors.bg, child: const Icon(Icons.broken_image_outlined)),
          ),
        ),
        if (it.state != UploadState.done)
          Container(
            decoration: BoxDecoration(
              color: (it.state == UploadState.error ? AppColors.notCovered : Colors.black).withOpacity(0.45),
              borderRadius: BorderRadius.circular(12),
            ),
            child: Center(child: it.state == UploadState.error
                ? const Icon(Icons.error_outline, color: Colors.white)
                : const SizedBox(width: 22, height: 22, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))),
          ),
        Positioned(
          top: 4,
          right: 4,
          child: GestureDetector(
            onTap: () => context.read<ClaimController>().removeFile(it),
            child: const CircleAvatar(radius: 11, backgroundColor: Colors.white, child: Icon(Icons.close, size: 14)),
          ),
        ),
      ]);
}
