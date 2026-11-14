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
      theme: ThemeData(colorSchemeSeed: const Color(0xFF1F5FAD), useMaterial3: true),
      home: home,
    );
  }
}
