import 'dart:convert';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:hackshield_claims/models/claim.dart';

/// Reponse reelle de POST /api/claims/{id}/submit/ (voir backend/claims).
Map<String, dynamic> _claimJson({String status = 'PROCESSING', Object? detections}) => {
      'id': 2,
      'claim_id': 'CLM-002',
      'status': status,
      'documents': [
        {
          'id': 1,
          'doc_type': 'INSURANCE_POLICY',
          'original_name': 'contrat.pdf',
          'extracted_data': {
            'data': {'accident_date': null, 'location': null, 'policy_number': 'POL-12345'},
            'meta': {'completeness': 0.0, 'warnings': ['missing_field:accident_date']},
          },
        },
        {
          'id': 2,
          'doc_type': 'CLAIM_FORM',
          'original_name': 'form.pdf',
          'extracted_data': {
            'data': {
              'accident_date': '2026-12-05',
              'location': 'Casablanca',
              'accident_type': 'collision',
              'declared_damage': 'left_door',
              'declared_damages': ['left_door'],
              'policy_number': null,
            },
            'meta': {'completeness': 1.0, 'warnings': []},
          },
        },
      ],
      'images': [
        {'id': 1, 'image': 'http://x/a.jpg', 'detections': detections},
      ],
      'missing_documents': [],
    };

void main() {
  test('decisionFromStatus traduit les statuts Django', () {
    expect(decisionFromStatus('APPROVED'), DecisionType.covered);
    expect(decisionFromStatus('REJECTED'), DecisionType.notCovered);
    expect(decisionFromStatus('MANUAL_REVIEW'), DecisionType.humanReview);
    expect(decisionFromStatus('PROCESSING'), DecisionType.pending);
    expect(decisionFromStatus(null), DecisionType.pending);
  });

  test('ClaimDraft.toApi utilise les noms de champs du backend', () {
    final d = ClaimDraft(
      date: DateTime(2026, 12, 5),
      location: ' Casablanca ',
      description: 'Collision au feu rouge',
      vehicleDamage: true,
      thirdParties: false,
      zones: {'porte_av_gauche'},
    );
    final j = d.toApi();
    expect(j['accident_date'], '2026-12-05');
    expect(j.containsKey('incident_date'), isFalse);
    expect(j['location'], 'Casablanca');
    expect(j['description'], contains('Collision au feu rouge'));
    expect(j['description'], contains('Porte avant gauche'));
  });

  test('ClaimDraft survit a la sauvegarde locale', () {
    final d = ClaimDraft(date: DateTime(2026, 12, 5), location: 'Rabat', policyNumber: 'P-1', zones: {'toit'});
    final back = ClaimDraft.fromJson(d.toJson());
    expect(back.date, DateTime(2026, 12, 5));
    expect(back.location, 'Rabat');
    expect(back.policyNumber, 'P-1');
    expect(back.zones, {'toit'});
  });

  test('ClaimRef garde id numerique et code d\'affichage', () {
    final r = ClaimRef.fromJson({'id': 7, 'claim_id': 'CLM-007'});
    expect(r.id, '7');
    expect(r.code, 'CLM-007');
  });

  test('DocKind correspond aux DocType Django', () {
    expect(DocKind.form.api, 'CLAIM_FORM');
    expect(DocKind.policy.api, 'INSURANCE_POLICY');
  });

  test('ClaimResult.fromClaimJson lit l\'OCR, le formulaire prime sur le contrat', () {
    final r = ClaimResult.fromClaimJson(_claimJson());
    expect(r.decision, DecisionType.pending);
    expect(r.extracted['Date du sinistre'], '05/12/2026');
    expect(r.extracted['Lieu'], 'Casablanca');
    expect(r.extracted['Type'], 'Collision');
    expect(r.extracted['Degats declares'], 'Porte gauche');
    expect(r.extracted['N° de police'], 'POL-12345');
    expect(r.documentsPending, isFalse);
    expect(r.damagesAvailable, isFalse); // detections == null
    expect(r.clausesAvailable, isFalse);
    // Les champs manquants d'un contrat ne sont pas des anomalies du dossier.
    expect(r.fraudFlags, isEmpty);
  });

  test('champ manquant dans le formulaire = point d\'attention', () {
    final j = _claimJson();
    ((j['documents'] as List)[1]['extracted_data'] as Map)['meta'] = {
      'completeness': 0.75,
      'warnings': ['missing_field:declared_damage', 'accident_date_in_future:2999-01-01'],
    };
    final r = ClaimResult.fromClaimJson(j);
    expect(r.fraudFlags.length, 2);
    expect(r.fraudFlags.any((f) => f.severity == 'high'), isTrue);
    expect(r.extracted['Completude'], '75 %');
  });

  test('ClaimResult.fromClaimJson signale un document pas encore analyse', () {
    final j = _claimJson();
    (j['documents'] as List).add({'id': 3, 'doc_type': 'OTHER', 'extracted_data': null});
    expect(ClaimResult.fromClaimJson(j).documentsPending, isTrue);
  });

  test('ClaimResult.fromClaimJson lit les detections YOLO quand elles existent', () {
    final r = ClaimResult.fromClaimJson(_claimJson(
      status: 'MANUAL_REVIEW',
      detections: [
        {'class_name': 'dent', 'confidence': 0.87}
      ],
    ));
    expect(r.decision, DecisionType.humanReview);
    expect(r.damagesAvailable, isTrue);
    expect(r.damages.single.type, 'dent');
    expect(r.damages.single.part, 'Photo 1');
    expect(r.damages.single.confidence, closeTo(0.87, 1e-9));
  });

  test('erreur d\'analyse d\'un document remontee comme point d\'attention', () {
    final j = _claimJson();
    (j['documents'] as List)[1]['extracted_data'] = {'error': 'OCR absent'};
    final r = ClaimResult.fromClaimJson(j);
    expect(r.fraudFlags.any((f) => f.label.contains('OCR absent')), isTrue);
  });

  test('zoneLabelFr traduit les zones du module OCR', () {
    expect(zoneLabelFr('left_front_door'), 'Porte avant gauche');
    expect(zoneLabelFr('right_rear_fender'), 'Aile arriere droite');
    expect(zoneLabelFr('hood'), 'Capot');
    expect(zoneLabelFr('inconnue'), 'inconnue');
  });

  test('reponse REELLE du backend (test/fixtures/submit_response.json)', () {
    final j = jsonDecode(File('test/fixtures/submit_response.json').readAsStringSync()) as Map<String, dynamic>;
    final r = ClaimResult.fromClaimJson(j);
    expect(r.decision, DecisionType.pending); // le backend laisse le dossier en PROCESSING
    expect(r.extracted['Date du sinistre'], '05/12/2026');
    expect(r.extracted['Lieu'], 'Casablanca');
    expect(r.extracted['Degats declares'], 'Porte avant gauche');
    expect(r.documentsPending, isFalse);
  });
}
