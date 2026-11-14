import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../domain/i18n.dart';
import 'home_screen.dart';
import 'login_screen.dart';
import 'providers.dart';

final navigatorKey = GlobalKey<NavigatorState>();

class FixFlowApp extends ConsumerWidget {
  const FixFlowApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    ref.listen(authProvider.select((s) => (s.signedIn, s.expired, s.me?.currentOrgId)), (prev, next) {
      if (prev != next) navigatorKey.currentState?.popUntil((r) => r.isFirst);
    });
    final auth = ref.watch(authProvider);
    final lang = ref.watch(settingsProvider.select((s) => s.lang));
    appLang = lang;
    final Widget home;
    if (auth.expired) {
      home = const ExpiredScreen();
    } else if (auth.needsOrg) {
      home = const OrganizationScreen();
    } else if (auth.signedIn) {
      home = HomeScreen(key: ValueKey(auth.me!.currentOrgId));
    } else {
      home = const LoginScreen();
    }
    return MaterialApp(
      key: ValueKey(lang),
      title: tr('FixFlow Technician'),
      navigatorKey: navigatorKey,
      debugShowCheckedModeBanner: false,
      theme: appTheme(Brightness.light),
      darkTheme: appTheme(Brightness.dark),
      home: home,
    );
  }
}

const brandColor = Color(0xFF4F46E5);

ThemeData appTheme(Brightness brightness) {
  final scheme = ColorScheme.fromSeed(
    seedColor: brandColor,
    brightness: brightness,
    dynamicSchemeVariant: DynamicSchemeVariant.fidelity,
  );
  final radius = BorderRadius.circular(16);
  return ThemeData(
    useMaterial3: true,
    colorScheme: scheme,
    scaffoldBackgroundColor: scheme.surfaceContainerLowest,
    appBarTheme: AppBarTheme(
      backgroundColor: scheme.surfaceContainerLowest,
      surfaceTintColor: Colors.transparent,
      scrolledUnderElevation: 0,
      titleTextStyle: TextStyle(fontSize: 20, fontWeight: FontWeight.w700, color: scheme.onSurface),
    ),
    cardTheme: CardThemeData(
      elevation: 0,
      color: scheme.surface,
      clipBehavior: Clip.antiAlias,
      shape: RoundedRectangleBorder(
        borderRadius: radius,
        side: BorderSide(color: scheme.outlineVariant),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: scheme.surfaceContainerHigh,
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12), borderSide: BorderSide.none),
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        minimumSize: const Size(64, 48),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: scheme.surface,
      indicatorColor: scheme.primary.withValues(alpha: 0.14),
      surfaceTintColor: Colors.transparent,
    ),
    dialogTheme: DialogThemeData(shape: RoundedRectangleBorder(borderRadius: radius)),
    snackBarTheme: const SnackBarThemeData(behavior: SnackBarBehavior.floating),
  );
}
