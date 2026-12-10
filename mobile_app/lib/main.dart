import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'core/theme.dart';
import 'screens/declaration_screen.dart';
import 'state/claim_controller.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final controller = ClaimController();
  await controller.init();
  runApp(ChangeNotifierProvider.value(value: controller, child: const HackShieldApp()));
}

class HackShieldApp extends StatelessWidget {
  const HackShieldApp({super.key});
  @override
  Widget build(BuildContext context) => MaterialApp(
        title: 'HackShield Sinistres',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(),
        home: const DeclarationScreen(),
      );
}
