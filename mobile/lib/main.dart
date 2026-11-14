import 'package:drift_flutter/drift_flutter.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:path_provider/path_provider.dart';
import 'package:timezone/data/latest.dart' as tzdata;

import 'data/db.dart';
import 'ui/app.dart';
import 'ui/providers.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  tzdata.initializeTimeZones();
  await initializeDateFormatting('ru');
  final db = AppDb(driftDatabase(name: 'fixflow'));
  final dir = await getApplicationDocumentsDirectory();
  final boot = await Boot.load(db);
  runApp(
    ProviderScope(
      retry: (_, _) => null,
      overrides: [
        dbProvider.overrideWithValue(db),
        filesDirProvider.overrideWithValue(dir),
        bootProvider.overrideWithValue(boot),
      ],
      child: const FixFlowApp(),
    ),
  );
}
