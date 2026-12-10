import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/theme.dart';
import '../models/claim.dart';
import '../state/claim_controller.dart';
import '../widgets/common.dart';
import 'decision_screen.dart';

class AnalysisScreen extends StatefulWidget {
  const AnalysisScreen({super.key});
  @override
  State<AnalysisScreen> createState() => _AnalysisScreenState();
}

class _AnalysisScreenState extends State<AnalysisScreen> {
  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) {
      final c = context.read<ClaimController>();
      if (c.result == null && !c.analyzing) c.runAnalysis();
    });
  }

  @override
  Widget build(BuildContext context) {
    final c = context.watch<ClaimController>();
    final r = c.result;
    return PopScope(
      canPop: !c.analyzing && !c.busy,
      child: StepScaffold(
        percent: r == null ? 75 : 90,
        title: r == null ? 'Analyse en cours' : 'Resultats des analyses',
        subtitle: r == null
            ? 'Cela prend generalement quelques secondes.'
            : 'Voici ce que nos modeles ont retenu de votre dossier.',
        onBack: (c.analyzing || c.busy) ? null : () => Navigator.pop(context),
        bottom: r != null
            ? PrimaryButton(
          'Voir la decision',
          icon: Icons.gavel_outlined,
          onPressed: c.busy
              ? null
              : () async {
            final ok = await c.openDecision();
            if (!context.mounted) return;
            if (ok) {
              Navigator.push(
                context,
                MaterialPageRoute(builder: (_) => const DecisionScreen()),
              );
            } else if (c.error != null) {
              ScaffoldMessenger.of(context).showSnackBar(
                SnackBar(content: Text(c.error!)),
              );
            }
          },
        )
            : (c.error != null
            ? PrimaryButton('Reessayer', icon: Icons.refresh, onPressed: c.runAnalysis)
            : const SizedBox(
          height: 58,
          child: Center(child: Text('Veuillez patienter...', style: TextStyle(color: AppColors.grey))),
        )),
        children: [
          const SizedBox(height: 20),
          if (c.error != null) _ErrorBox(c.error!),
          if (r == null && c.error == null) _Pipeline(c.status),
          if (r != null) ..._results(r),
        ],
      ),
    );
  }

  List<Widget> _results(ClaimResult r) => [
    SectionCard(
      title: 'Degats detectes (YOLOv8)',
      icon: Icons.car_crash_outlined,
      child: !r.damagesAvailable
          ? const _NotAvailable('Detection non executee par le serveur pour le moment.')
          : r.damages.isEmpty
          ? const Text('Aucun degat detecte sur les photos.', style: TextStyle(color: AppColors.grey))
          : Column(children: [for (final d in r.damages) _DamageRow(d)]),
    ),
    SectionCard(
      title: 'Informations extraites (OCR)',
      icon: Icons.document_scanner_outlined,
      child: r.extracted.isEmpty
          ? const Text('Aucune information extraite.', style: TextStyle(color: AppColors.grey))
          : Column(children: [
        for (final e in r.extracted.entries)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 6),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              SizedBox(
                width: 120,
                child: Text(e.key, style: const TextStyle(color: AppColors.grey, fontSize: 13)),
              ),
              Expanded(child: Text(e.value, style: const TextStyle(fontWeight: FontWeight.w600))),
            ]),
          ),
      ]),
    ),
    SectionCard(
      title: 'Clauses du contrat (RAG)',
      icon: Icons.menu_book_outlined,
      child: !r.clausesAvailable
          ? const _NotAvailable('Analyse du contrat non executee par le serveur pour le moment.')
          : r.clauses.isEmpty
          ? const Text('Aucune clause retrouvee.', style: TextStyle(color: AppColors.grey))
          : Column(children: [for (final cl in r.clauses) _ClauseRow(cl)]),
    ),
    SectionCard(
      title: r.fraudAvailable ? 'Coherence du dossier' : 'Points d\'attention',
      icon: Icons.shield_outlined,
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        if (r.fraudScore != null) ...[
          Text('Score de risque : ${(r.fraudScore! * 100).round()} %'),
          const SizedBox(height: 8),
          ClipRRect(
            borderRadius: BorderRadius.circular(6),
            child: LinearProgressIndicator(
              value: r.fraudScore!.clamp(0, 1),
              minHeight: 8,
              backgroundColor: AppColors.bg,
              color: r.fraudScore! < 0.3
                  ? AppColors.covered
                  : (r.fraudScore! < 0.6 ? AppColors.review : AppColors.notCovered),
            ),
          ),
          const SizedBox(height: 10),
        ],
        if (!r.fraudAvailable)
          const Padding(
            padding: EdgeInsets.only(bottom: 8),
            child: _NotAvailable('Score de risque non calcule par le serveur.'),
          ),
        if (r.fraudFlags.isEmpty)
          const Row(children: [
            Icon(Icons.check_circle, color: AppColors.covered, size: 18),
            SizedBox(width: 6),
            Expanded(child: Text('Aucun point d\'attention releve dans les documents.')),
          ])
        else
          for (final f in r.fraudFlags)
            Padding(
              padding: const EdgeInsets.only(bottom: 6),
              child: Row(children: [
                Icon(
                  Icons.warning_amber_rounded,
                  size: 18,
                  color: f.severity == 'high' ? AppColors.notCovered : AppColors.review,
                ),
                const SizedBox(width: 6),
                Expanded(child: Text(f.label)),
              ]),
            ),
      ]),
    ),
  ];
}

class _NotAvailable extends StatelessWidget {
  const _NotAvailable(this.text);
  final String text;
  @override
  Widget build(BuildContext context) => Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
    const Icon(Icons.info_outline, size: 18, color: AppColors.grey),
    const SizedBox(width: 6),
    Expanded(child: Text(text, style: const TextStyle(color: AppColors.grey))),
  ]);
}

class _Pipeline extends StatelessWidget {
  const _Pipeline(this.status);
  final ClaimStatus status;
  @override
  Widget build(BuildContext context) {
    final idx = status.stageIndex;
    return Column(children: [
      ClipRRect(
        borderRadius: BorderRadius.circular(6),
        child: LinearProgressIndicator(
          value: status.progress == 0 ? null : status.progress,
          minHeight: 8,
          color: AppColors.teal,
          backgroundColor: AppColors.tealSoft,
        ),
      ),
      const SizedBox(height: 24),
      for (var i = 0; i < kPipeline.length; i++)
        Padding(
          padding: const EdgeInsets.symmetric(vertical: 9),
          child: Row(children: [
            SizedBox(
              width: 28,
              child: i < idx
                  ? const Icon(Icons.check_circle, color: AppColors.covered)
                  : i == idx
                  ? const SizedBox(
                width: 20,
                height: 20,
                child: CircularProgressIndicator(strokeWidth: 2.5, color: AppColors.tealDark),
              )
                  : const Icon(Icons.radio_button_unchecked, color: AppColors.border),
            ),
            const SizedBox(width: 10),
            Text(
              kPipeline[i].value,
              style: TextStyle(
                fontSize: 16,
                fontWeight: i == idx ? FontWeight.w700 : FontWeight.w400,
                color: i > idx ? AppColors.grey : AppColors.ink,
              ),
            ),
          ]),
        ),
    ]);
  }
}

class _ErrorBox extends StatelessWidget {
  const _ErrorBox(this.msg);
  final String msg;
  @override
  Widget build(BuildContext context) => Container(
    padding: const EdgeInsets.all(16),
    decoration: BoxDecoration(color: AppColors.notCoveredSoft, borderRadius: BorderRadius.circular(12)),
    child: Row(children: [
      const Icon(Icons.error_outline, color: AppColors.notCovered),
      const SizedBox(width: 10),
      Expanded(child: Text(msg)),
    ]),
  );
}

class _DamageRow extends StatelessWidget {
  const _DamageRow(this.d);
  final Damage d;
  @override
  Widget build(BuildContext context) {
    final sev = d.severity;
    final (Color fg, Color bg, String label) = sev.startsWith('grave') || sev == 'high' || sev == 'severe'
        ? (AppColors.notCovered, AppColors.notCoveredSoft, 'Grave')
        : sev.startsWith('leg') || sev.startsWith('mineur') || sev == 'low' || sev == 'minor'
        ? (AppColors.covered, AppColors.coveredSoft, 'Legere')
        : (AppColors.review, AppColors.reviewSoft, 'Moderee');
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Row(children: [
        Expanded(
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(d.part, style: const TextStyle(fontWeight: FontWeight.w700)),
            Text(
              '${d.type}${d.confidence != null ? ' - confiance ${(d.confidence! * 100).round()} %' : ''}',
              style: const TextStyle(color: AppColors.grey, fontSize: 13),
            ),
          ]),
        ),
        Pill(label, color: fg, bg: bg),
      ]),
    );
  }
}

class _ClauseRow extends StatelessWidget {
  const _ClauseRow(this.c);
  final ClauseRef c;
  @override
  Widget build(BuildContext context) {
    final excluded = c.verdict.contains('exclu') || c.verdict.contains('not');
    return Container(
      margin: const EdgeInsets.only(bottom: 10),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: excluded ? AppColors.notCoveredSoft : AppColors.bg,
        borderRadius: BorderRadius.circular(10),
        border: Border(left: BorderSide(color: excluded ? AppColors.notCovered : AppColors.teal, width: 4)),
      ),
      child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Row(children: [
          Expanded(child: Text(c.title, style: const TextStyle(fontWeight: FontWeight.w700))),
          if (c.page != null) Text('p. ${c.page}', style: const TextStyle(color: AppColors.grey, fontSize: 12)),
        ]),
        if (c.passage.isNotEmpty) ...[
          const SizedBox(height: 4),
          Text('« ${c.passage} »', style: const TextStyle(fontStyle: FontStyle.italic, fontSize: 13)),
        ],
      ]),
    );
  }
}