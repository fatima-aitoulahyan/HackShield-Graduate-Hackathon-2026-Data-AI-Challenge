import 'package:flutter/material.dart';
import '../models/policy_analysis.dart';

class AnalysisResultScreen extends StatelessWidget {
  const AnalysisResultScreen({
    super.key,
    required this.declaration,
    required this.result,
  });

  final String declaration;
  final PolicyAnalysisResult result;

  Color _coverageColor(String coverage) {
    switch (coverage) {
      case 'covered':
        return Colors.green;
      case 'not_covered':
        return Colors.red;
      default:
        return Colors.orange;
    }
  }

  String _coverageLabel(String coverage) {
    switch (coverage) {
      case 'covered':
        return 'COUVERT (covered)';
      case 'not_covered':
        return 'NON COUVERT (not_covered)';
      default:
        return 'REVUE REQUISE (needs_review)';
    }
  }

  @override
  Widget build(BuildContext context) {
    final statusColor = _coverageColor(result.coverage);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Résultat de l’analyse'),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Container(
            padding: const EdgeInsets.all(14),
            decoration: BoxDecoration(
              color: statusColor.withValues(alpha: 0.12),
              borderRadius: BorderRadius.circular(10),
              border: Border.all(color: statusColor, width: 1.5),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  _coverageLabel(result.coverage),
                  style: TextStyle(
                    fontWeight: FontWeight.bold,
                    fontSize: 16,
                    color: statusColor,
                  ),
                ),
                const SizedBox(height: 6),
                Text('Déclaration : $declaration'),
                if (result.reviewReason != null &&
                    result.reviewReason!.isNotEmpty) ...[
                  const SizedBox(height: 8),
                  Text('Motif : ${result.reviewReason}'),
                ],
              ],
            ),
          ),
          if (result.warnings.isNotEmpty) ...[
            const SizedBox(height: 16),
            const Text(
              'Avertissements de validation',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15),
            ),
            const SizedBox(height: 6),
            ...result.warnings.map(
                  (w) => Padding(
                padding: const EdgeInsets.only(bottom: 4),
                child: Text('• $w', style: const TextStyle(color: Colors.amber)),
              ),
            ),
          ],
          const SizedBox(height: 16),
          Text(
            'Clauses applicables (${result.applicableClauses.length})',
            style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
          ),
          const SizedBox(height: 8),
          if (result.applicableClauses.isEmpty)
            const Text('Aucune clause retenue.')
          else
            ...result.applicableClauses.map((clause) {
              final amountText = clause.amount != null
                  ? ' — ${clause.amount} ${clause.currency ?? ''}'.trim()
                  : '';
              return Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: Padding(
                  padding: const EdgeInsets.all(12),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        'Clause ${clause.clause} • ${clause.type}$amountText',
                        style: const TextStyle(
                          fontWeight: FontWeight.bold,
                          fontSize: 15,
                        ),
                      ),
                      if (clause.page != null)
                        Text(
                          'Page ${clause.page}${clause.passageId != null ? ' (${clause.passageId})' : ''}',
                          style: Theme.of(context).textTheme.bodySmall,
                        ),
                      const SizedBox(height: 8),
                      Text(clause.reason),
                      if (clause.quote != null && clause.quote!.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Container(
                          width: double.infinity,
                          padding: const EdgeInsets.all(10),
                          decoration: BoxDecoration(
                            color: Colors.grey.withValues(alpha: 0.1),
                            borderRadius: BorderRadius.circular(6),
                          ),
                          child: Text(
                            '« ${clause.quote!} »',
                            style: const TextStyle(fontStyle: FontStyle.italic),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              );
            }),
        ],
      ),
    );
  }
}