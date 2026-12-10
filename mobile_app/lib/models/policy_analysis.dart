class ApplicableClauseModel {
  final String clause;
  final String type; // coverage, exclusion, deductible, limit, condition
  final String reason;
  final num? amount;
  final String? currency;
  final int? page;
  final String? quote;
  final String? passage;
  final String? passageId;

  const ApplicableClauseModel({
    required this.clause,
    required this.type,
    required this.reason,
    this.amount,
    this.currency,
    this.page,
    this.quote,
    this.passage,
    this.passageId,
  });

  factory ApplicableClauseModel.fromJson(Map<String, dynamic> json) {
    return ApplicableClauseModel(
      clause: json['clause']?.toString() ?? '',
      type: json['type']?.toString() ?? '',
      reason: json['reason']?.toString() ?? '',
      amount: json['amount'] as num?,
      currency: json['currency']?.toString(),
      page: json['page'] is int
          ? json['page'] as int
          : int.tryParse(json['page']?.toString() ?? ''),
      quote: json['quote']?.toString(),
      passage: json['passage']?.toString(),
      passageId: json['passage_id']?.toString(),
    );
  }
}

class PolicyAnalysisResult {
  final String coverage; // covered | not_covered | needs_review
  final List<ApplicableClauseModel> applicableClauses;
  final String? reviewReason;
  final List<String> warnings;

  const PolicyAnalysisResult({
    required this.coverage,
    required this.applicableClauses,
    this.reviewReason,
    required this.warnings,
  });

  factory PolicyAnalysisResult.fromJson(Map<String, dynamic> json) {
    final rawClauses = (json['applicable_clauses'] as List<dynamic>? ?? []);
    final rawWarnings = (json['warnings'] as List<dynamic>? ?? []);
    return PolicyAnalysisResult(
      coverage: json['coverage']?.toString() ?? 'needs_review',
      applicableClauses: rawClauses
          .map((e) => ApplicableClauseModel.fromJson(e as Map<String, dynamic>))
          .toList(),
      reviewReason: json['review_reason']?.toString(),
      warnings: rawWarnings.map((e) => e.toString()).toList(),
    );
  }
}