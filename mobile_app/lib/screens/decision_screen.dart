import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:open_filex/open_filex.dart';
import 'package:provider/provider.dart';

import '../core/config.dart';
import '../core/theme.dart';
import '../models/claim.dart';
import '../services/api_service.dart';
import '../state/claim_controller.dart';
import '../widgets/common.dart';
import 'declaration_screen.dart';

class DecisionScreen extends StatefulWidget {
  const DecisionScreen({super.key});
  @override
  State<DecisionScreen> createState() => _DecisionScreenState();
}

class _DecisionScreenState extends State<DecisionScreen> {
  bool _downloading = false;

  Future<void> _report() async {
    final c = context.read<ClaimController>();
    setState(() => _downloading = true);
    try {
      final path = await c.api.downloadReport(c.claimId!);
      final res = await OpenFilex.open(path);
      if (res.type != ResultType.done && mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Rapport enregistre : $path')));
      }
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _downloading = false);
    }
  }

  void _restart() {
    context.read<ClaimController>().reset();
    Navigator.of(context).pushAndRemoveUntil(
      MaterialPageRoute(builder: (_) => const DeclarationScreen()),
      (_) => false,
    );
  }

  @override
  Widget build(BuildContext context) {
    final c = context.watch<ClaimController>();
    final r = c.result!;
    final (Color fg, Color bg, IconData icon, String title, String sub) = switch (r.decision) {
      DecisionType.covered => (AppColors.covered, AppColors.coveredSoft, Icons.verified_outlined, 'Sinistre couvert', 'Votre garantie s\'applique a ce sinistre.'),
      DecisionType.notCovered => (AppColors.notCovered, AppColors.notCoveredSoft, Icons.block_outlined, 'Sinistre non couvert', 'La garantie ne s\'applique pas a ce sinistre.'),
      DecisionType.humanReview => (AppColors.review, AppColors.reviewSoft, Icons.support_agent_outlined, 'Examen par un gestionnaire', 'Un conseiller va verifier votre dossier.'),
      DecisionType.pending => (AppColors.review, AppColors.reviewSoft, Icons.hourglass_top_outlined, 'Dossier en cours de traitement', 'La decision de couverture n\'est pas encore disponible.'),
    };
    final money = NumberFormat.decimalPattern('fr_FR');
    return StepScaffold(
      percent: 100,
      title: 'Decision finale',
      onBack: () => Navigator.pop(context),
      bottom: Column(mainAxisSize: MainAxisSize.min, children: [
        if (c.api.supportsReport) ...[
          PrimaryButton('Telecharger le rapport (PDF)', icon: Icons.download_outlined, loading: _downloading, onPressed: _report),
          const SizedBox(height: 10),
        ],
        SecondaryButton('Declarer un autre sinistre', onPressed: _restart),
      ]),
      children: [
        const SizedBox(height: 20),
        Container(
          padding: const EdgeInsets.all(22),
          decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(20), border: Border.all(color: fg.withOpacity(0.4))),
          child: Column(children: [
            Icon(icon, size: 52, color: fg),
            const SizedBox(height: 10),
            Text(title, textAlign: TextAlign.center, style: TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: fg)),
            const SizedBox(height: 4),
            Text(sub, textAlign: TextAlign.center),
            if (r.confidence != null) ...[
              const SizedBox(height: 12),
              Pill('Confiance ${(r.confidence! * 100).round()} %', color: fg, bg: Colors.white),
            ],
            Text('Dossier ${c.claimCode}', style: const TextStyle(color: AppColors.grey, fontSize: 12)),
          ]),
        ),
        const SizedBox(height: 20),
        if (r.decision == DecisionType.covered && r.deductible != null)
          SectionCard(
            title: 'Franchise',
            icon: Icons.payments_outlined,
            child: Text('${money.format(r.deductible)} ${AppConfig.currency} a votre charge.', style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
          ),
        SectionCard(
          title: r.decision == DecisionType.humanReview
              ? 'Pourquoi un examen humain ?'
              : (r.decision == DecisionType.pending ? 'Etat du dossier' : 'Explications'),
          icon: Icons.lightbulb_outline,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (r.explanations.isEmpty) const Text('Aucune explication fournie par le serveur.'),
            for (final e in r.explanations)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Icon(Icons.chevron_right, color: fg, size: 20),
                  const SizedBox(width: 4),
                  Expanded(child: Text(e, style: const TextStyle(height: 1.35))),
                ]),
              ),
          ]),
        ),
        if (r.clauses.isNotEmpty)
          SectionCard(
            title: 'Clauses citees',
            icon: Icons.menu_book_outlined,
            child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              for (final cl in r.clauses)
                Padding(
                  padding: const EdgeInsets.only(bottom: 6),
                  child: Text('${cl.title}${cl.page != null ? ' (page ${cl.page})' : ''}'),
                ),
            ]),
          ),
        if (r.processingSeconds != null)
          Center(child: Text('Traite en ${r.processingSeconds!.toStringAsFixed(1)} s', style: const TextStyle(color: AppColors.grey, fontSize: 12))),
      ],
    );
  }
}
