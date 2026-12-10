/// Configuration par defaut. Surchargeable au build :
///   flutter run --dart-define=API_BASE_URL=http://192.168.1.10:8000
///   flutter run --dart-define=DEMO=true      (mode demo, sans serveur)
/// Elle reste modifiable dans l'appli (icone engrenage).
class AppConfig {
  static const baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://192.168.0.101:8000',
  );

  /// Par defaut l'appli parle au vrai backend. Le mode demo reste disponible.
  static const demoDefault = bool.fromEnvironment('DEMO', defaultValue: false);

  // Limites alignees sur backend/claims/validators.py
  static const maxPdfMb = 10;
  static const maxImageMb = 8;
  static const currency = 'MAD';
}
