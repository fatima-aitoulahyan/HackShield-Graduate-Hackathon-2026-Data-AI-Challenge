import 'package:flutter/material.dart';

class AppColors {
  static const teal = Color(0xFF14EDD3);
  static const tealDark = Color(0xFF0BB5A0);
  static const tealSoft = Color(0xFFE3FDFA);
  static const purple = Color(0xFF2D1B8E);
  static const ink = Color(0xFF1E1B2E);
  static const grey = Color(0xFF6B6880);
  static const border = Color(0xFFE2E2E8);
  static const bg = Color(0xFFF7F8FA);
  static const covered = Color(0xFF12A150);
  static const coveredSoft = Color(0xFFE6F7EC);
  static const notCovered = Color(0xFFD92D20);
  static const notCoveredSoft = Color(0xFFFDECEA);
  static const review = Color(0xFFE08A00);
  static const reviewSoft = Color(0xFFFFF4DD);
}

ThemeData buildTheme() {
  final scheme = ColorScheme.fromSeed(
    seedColor: AppColors.teal,
    primary: AppColors.tealDark,
    secondary: AppColors.purple,
    surface: Colors.white,
  );
  final radius = BorderRadius.circular(10);
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: Colors.white,
    textTheme: const TextTheme(
      headlineMedium: TextStyle(fontSize: 28, height: 1.2, fontWeight: FontWeight.w500, color: AppColors.ink),
      titleMedium: TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: AppColors.ink),
      bodyMedium: TextStyle(fontSize: 15, color: AppColors.ink),
      bodySmall: TextStyle(fontSize: 13, color: AppColors.grey),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 16),
      border: OutlineInputBorder(borderRadius: radius, borderSide: const BorderSide(color: AppColors.border)),
      enabledBorder: OutlineInputBorder(borderRadius: radius, borderSide: const BorderSide(color: AppColors.border)),
      focusedBorder: OutlineInputBorder(borderRadius: radius, borderSide: const BorderSide(color: AppColors.teal, width: 2)),
      errorBorder: OutlineInputBorder(borderRadius: radius, borderSide: const BorderSide(color: AppColors.notCovered)),
    ),
  );
}
