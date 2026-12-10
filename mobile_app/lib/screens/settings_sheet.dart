import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/theme.dart';
import '../state/claim_controller.dart';
import '../widgets/common.dart';

Future<void> showSettingsSheet(BuildContext context) {
  return showModalBottomSheet(
    context: context,
    isScrollControlled: true,
    shape: const RoundedRectangleBorder(borderRadius: BorderRadius.vertical(top: Radius.circular(20))),
    builder: (_) => Padding(
      padding: EdgeInsets.only(bottom: MediaQuery.of(context).viewInsets.bottom),
      child: const _Settings(),
    ),
  );
}

class _Settings extends StatefulWidget {
  const _Settings();
  @override
  State<_Settings> createState() => _SettingsState();
}

class _SettingsState extends State<_Settings> {
  late bool demo;
  late final TextEditingController url;

  @override
  void initState() {
    super.initState();
    final c = context.read<ClaimController>();
    demo = c.demo;
    url = TextEditingController(text: c.baseUrl);
  }

  @override
  void dispose() {
    url.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Padding(
        padding: const EdgeInsets.all(24),
        child: Column(mainAxisSize: MainAxisSize.min, crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text('Connexion au backend', style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            activeColor: AppColors.tealDark,
            title: const Text('Mode demo (sans serveur)'),
            subtitle: const Text('Simule les reponses du backend et les cas de test.'),
            value: demo,
            onChanged: (v) => setState(() => demo = v),
          ),
          if (!demo) ...[
            const SizedBox(height: 8),
            TextField(
              controller: url,
              keyboardType: TextInputType.url,
              decoration: const InputDecoration(labelText: 'URL du backend', hintText: 'http://192.168.1.10:8000'),
            ),
            const SizedBox(height: 6),
            const Text(
              'Emulateur Android : http://10.0.2.2:8000\nTelephone : http://<IP du PC>:8000 (meme Wi-Fi)\nServeur : python manage.py runserver 0.0.0.0:8000',
              style: TextStyle(color: AppColors.grey, fontSize: 12),
            ),
          ],
          const SizedBox(height: 20),
          PrimaryButton('Enregistrer', onPressed: () async {
            await context.read<ClaimController>().saveSettings(demo, url.text);
            if (context.mounted) Navigator.pop(context);
          }),
        ]),
      );
}
