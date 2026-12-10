import 'package:flutter/material.dart';

import '../core/theme.dart';
import '../models/claim.dart';

/// Vue de dessus du vehicule avec points "+" cliquables (comme la maquette).
class CarDamageMap extends StatelessWidget {
  const CarDamageMap({super.key, required this.selected, required this.onToggle});
  final Set<String> selected;
  final ValueChanged<String> onToggle;

  // Position relative (x, y) de chaque zone sur la vue de dessus.
  static const Map<String, Offset> _pos = {
    'avant': Offset(0.50, 0.045),
    'avant_gauche': Offset(0.14, 0.14),
    'avant_droit': Offset(0.86, 0.14),
    'porte_av_gauche': Offset(0.08, 0.36),
    'porte_av_droite': Offset(0.92, 0.36),
    'toit': Offset(0.50, 0.50),
    'porte_ar_gauche': Offset(0.08, 0.62),
    'porte_ar_droite': Offset(0.92, 0.62),
    'arriere_gauche': Offset(0.14, 0.84),
    'arriere_droit': Offset(0.86, 0.84),
    'arriere': Offset(0.50, 0.955),
  };

  @override
  Widget build(BuildContext context) {
    return Column(children: [
      Center(
        child: AspectRatio(
          aspectRatio: 0.62,
          child: LayoutBuilder(builder: (context, c) {
            final w = c.maxWidth, h = c.maxHeight;
            return Stack(children: [
              Positioned.fill(child: CustomPaint(painter: _CarPainter())),
              for (final e in _pos.entries)
                Positioned(
                  left: e.value.dx * w - 22,
                  top: e.value.dy * h - 22,
                  child: _Hotspot(
                    on: selected.contains(e.key),
                    semantics: kCarZones[e.key] ?? e.key,
                    onTap: () => onToggle(e.key),
                  ),
                ),
            ]);
          }),
        ),
      ),
      const SizedBox(height: 8),
      if (selected.isEmpty)
        const Text('Touchez les "+" pour indiquer les zones endommagees.',
            style: TextStyle(color: AppColors.grey), textAlign: TextAlign.center)
      else
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final z in selected)
              InputChip(
                label: Text(kCarZones[z] ?? z),
                onDeleted: () => onToggle(z),
                backgroundColor: AppColors.tealSoft,
                side: const BorderSide(color: AppColors.teal),
              ),
          ],
        ),
    ]);
  }
}

class _Hotspot extends StatelessWidget {
  const _Hotspot({required this.on, required this.onTap, required this.semantics});
  final bool on;
  final VoidCallback onTap;
  final String semantics;
  @override
  Widget build(BuildContext context) => Semantics(
        button: true,
        label: semantics,
        child: GestureDetector(
          onTap: onTap,
          child: AnimatedContainer(
            duration: const Duration(milliseconds: 150),
            width: 44,
            height: 44,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: on ? AppColors.purple : AppColors.teal,
              boxShadow: [BoxShadow(color: Colors.black.withOpacity(0.18), blurRadius: 8, offset: const Offset(0, 3))],
            ),
            child: Icon(on ? Icons.check : Icons.add, color: on ? Colors.white : AppColors.ink, size: 26),
          ),
        ),
      );
}

class _CarPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size s) {
    final w = s.width, h = s.height;
    final body = RRect.fromRectAndRadius(
      Rect.fromLTWH(w * 0.2, h * 0.02, w * 0.6, h * 0.96),
      Radius.circular(w * 0.26),
    );
    // ombre
    canvas.drawRRect(body.shift(const Offset(0, 8)), Paint()
      ..color = Colors.black.withOpacity(0.10)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 14));
    // roues
    final wheel = Paint()..color = const Color(0xFF2B2B33);
    for (final dy in [0.17, 0.77]) {
      for (final dx in [0.16, 0.76]) {
        canvas.drawRRect(
          RRect.fromRectAndRadius(Rect.fromLTWH(w * dx, h * dy, w * 0.08, h * 0.1), const Radius.circular(5)),
          wheel,
        );
      }
    }
    // retros
    final mirror = Paint()..color = const Color(0xFFD9D9DE);
    canvas.drawOval(Rect.fromLTWH(w * 0.12, h * 0.30, w * 0.1, h * 0.04), mirror);
    canvas.drawOval(Rect.fromLTWH(w * 0.78, h * 0.30, w * 0.1, h * 0.04), mirror);
    // carrosserie
    canvas.drawRRect(
      body,
      Paint()
        ..shader = const LinearGradient(
          begin: Alignment.centerLeft,
          end: Alignment.centerRight,
          colors: [Color(0xFFE4E6EA), Color(0xFFFFFFFF), Color(0xFFDADCE1)],
        ).createShader(body.outerRect),
    );
    canvas.drawRRect(body, Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5
      ..color = const Color(0xFFBFC2CA));
    // pare-brise & lunette
    final glass = Paint()..color = const Color(0xFF15151B);
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.27, h * 0.25, w * 0.46, h * 0.1), const Radius.circular(14)), glass);
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.28, h * 0.68, w * 0.44, h * 0.08), const Radius.circular(14)), glass);
    // toit
    canvas.drawRRect(
      RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.3, h * 0.37, w * 0.4, h * 0.29), const Radius.circular(18)),
      Paint()..color = const Color(0xFFF1F2F4),
    );
    // phares / feux
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.27, h * 0.045, w * 0.12, h * 0.02), const Radius.circular(4)), Paint()..color = const Color(0xFFFFE9A6));
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.61, h * 0.045, w * 0.12, h * 0.02), const Radius.circular(4)), Paint()..color = const Color(0xFFFFE9A6));
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.27, h * 0.935, w * 0.12, h * 0.02), const Radius.circular(4)), Paint()..color = const Color(0xFFD92D20));
    canvas.drawRRect(RRect.fromRectAndRadius(Rect.fromLTWH(w * 0.61, h * 0.935, w * 0.12, h * 0.02), const Radius.circular(4)), Paint()..color = const Color(0xFFD92D20));
  }

  @override
  bool shouldRepaint(covariant CustomPainter old) => false;
}
