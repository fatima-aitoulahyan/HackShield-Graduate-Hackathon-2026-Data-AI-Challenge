import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import 'package:provider/provider.dart';

import '../core/theme.dart';
import '../models/claim.dart';
import '../state/claim_controller.dart';
import '../widgets/car_damage_map.dart';
import '../widgets/common.dart';
import 'documents_screen.dart';
import 'settings_sheet.dart';

class DeclarationScreen extends StatefulWidget {
  const DeclarationScreen({super.key});
  @override
  State<DeclarationScreen> createState() => _DeclarationScreenState();
}

class _DeclarationScreenState extends State<DeclarationScreen> {
  final _form = GlobalKey<FormState>();
  late final TextEditingController _loc;
  late final TextEditingController _desc;
  late final TextEditingController _policy;
  bool _triedSubmit = false;

  @override
  void initState() {
    super.initState();
    final d = context.read<ClaimController>().draft;
    _loc = TextEditingController(text: d.location);
    _desc = TextEditingController(text: d.description);
    _policy = TextEditingController(text: d.policyNumber);
  }

  @override
  void dispose() {
    _loc.dispose();
    _desc.dispose();
    _policy.dispose();
    super.dispose();
  }

  Future<void> _pickDate(ClaimDraft d) async {
    final now = DateTime.now();
    final p = await showDatePicker(
      context: context,
      initialDate: d.date ?? now,
      firstDate: DateTime(now.year - 3),
      lastDate: now,
      helpText: 'Date du sinistre',
    );
    if (p != null) setState(() => d.date = p);
  }

  Future<void> _next() async {
    final c = context.read<ClaimController>();
    setState(() => _triedSubmit = true);
    c.draft
      ..location = _loc.text.trim()
      ..description = _desc.text.trim()
      ..policyNumber = _policy.text.trim();
    final ok = _form.currentState!.validate() && c.draft.date != null && c.draft.vehicleDamage != null && c.draft.thirdParties != null;
    if (!ok) return;
    if (await c.submitDeclaration() && mounted) {
      Navigator.push(context, MaterialPageRoute(builder: (_) => const DocumentsScreen()));
    } else if (mounted && c.error != null) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(c.error!)));
    }
  }

  Future<void> _saveLater() async {
    final c = context.read<ClaimController>();
    c.draft
      ..location = _loc.text.trim()
      ..description = _desc.text.trim()
      ..policyNumber = _policy.text.trim();
    await c.saveDraft();
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('Brouillon enregistre sur cet appareil.')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final c = context.watch<ClaimController>();
    final d = c.draft;
    final df = DateFormat('dd/MM/yyyy');
    return StepScaffold(
      percent: 25,
      title: 'Declarez votre sinistre',
      subtitle: 'Quelques informations suffisent pour ouvrir votre dossier.',
      trailing: IconButton(
        icon: const Icon(Icons.settings_outlined, color: AppColors.grey),
        onPressed: () => showSettingsSheet(context),
      ),
      bottom: Column(mainAxisSize: MainAxisSize.min, children: [
        PrimaryButton('Continuer', loading: c.busy, onPressed: _next),
        const SizedBox(height: 10),
        SecondaryButton('Enregistrer et continuer plus tard', onPressed: _saveLater),
      ]),
      children: [
        Form(
          key: _form,
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const FieldLabel('Quel type de sinistre ?'),
            DropdownButtonFormField<String>(
              value: d.claimType,
              icon: const Icon(Icons.keyboard_arrow_down),
              items: kClaimTypes.map((e) => DropdownMenuItem(value: e, child: Text(e))).toList(),
              onChanged: (v) => setState(() => d.claimType = v ?? d.claimType),
            ),
            const FieldLabel('Date de l\'accident', required: true),
            InkWell(
              borderRadius: BorderRadius.circular(10),
              onTap: () => _pickDate(d),
              child: InputDecorator(
                decoration: InputDecoration(
                  suffixIcon: const Icon(Icons.calendar_today_outlined, size: 20),
                  errorText: _triedSubmit && d.date == null ? 'Choisissez une date' : null,
                ),
                child: Text(d.date == null ? 'jj/mm/aaaa' : df.format(d.date!),
                    style: TextStyle(fontSize: 16, color: d.date == null ? AppColors.grey : AppColors.ink)),
              ),
            ),
            const FieldLabel('Lieu', required: true),
            TextFormField(
              controller: _loc,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(hintText: 'Ex. Boulevard Zerktouni, Casablanca', prefixIcon: Icon(Icons.place_outlined)),
              validator: (v) => (v == null || v.trim().length < 3) ? 'Indiquez le lieu' : null,
            ),
            const FieldLabel('Numero de police (optionnel)'),
            TextFormField(
              controller: _policy,
              textCapitalization: TextCapitalization.characters,
              maxLength: 50,
              decoration: const InputDecoration(hintText: 'Ex. POL-123456', prefixIcon: Icon(Icons.badge_outlined), counterText: ''),
            ),
            const FieldLabel('Description de l\'accident', required: true),
            TextFormField(
              controller: _desc,
              minLines: 4,
              maxLines: 7,
              textCapitalization: TextCapitalization.sentences,
              decoration: const InputDecoration(hintText: 'Decrivez ce qui s\'est passe, dans l\'ordre.'),
              validator: (v) => (v == null || v.trim().length < 15) ? 'Decrivez l\'accident (15 caracteres minimum)' : null,
            ),
            const FieldLabel('Y a-t-il des degats sur votre vehicule ?', required: true),
            YesNo(value: d.vehicleDamage, onChanged: (v) => setState(() => d.vehicleDamage = v)),
            if (_triedSubmit && d.vehicleDamage == null) const _Err('Repondez a cette question'),
            if (d.vehicleDamage == true) ...[
              const FieldLabel('Ou sont les degats ?'),
              CarDamageMap(
                selected: d.zones,
                onToggle: (z) => setState(() => d.zones.contains(z) ? d.zones.remove(z) : d.zones.add(z)),
              ),
            ],
            const FieldLabel('D\'autres personnes etaient-elles impliquees ?', required: true),
            YesNo(value: d.thirdParties, onChanged: (v) => setState(() => d.thirdParties = v)),
            if (_triedSubmit && d.thirdParties == null) const _Err('Repondez a cette question'),
            const FieldLabel('Qui etait responsable ?', required: true),
            DropdownButtonFormField<String>(
              value: d.fault,
              isExpanded: true,
              icon: const Icon(Icons.keyboard_arrow_down),
              items: kFaultOptions.map((e) => DropdownMenuItem(value: e, child: Text(e))).toList(),
              onChanged: (v) => setState(() => d.fault = v ?? d.fault),
            ),
          ]),
        ),
      ],
    );
  }
}

class _Err extends StatelessWidget {
  const _Err(this.t);
  final String t;
  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.only(top: 6, left: 4),
        child: Text(t, style: const TextStyle(color: AppColors.notCovered, fontSize: 12)),
      );
}
