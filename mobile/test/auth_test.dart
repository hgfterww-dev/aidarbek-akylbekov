import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:fixflow_mobile/data/db.dart';
import 'package:fixflow_mobile/ui/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;

  test('sign out works while apiProvider is alive and the server is unreachable', () async {
    final db = AppDb(NativeDatabase.memory());
    await db.setValue('token', 't');
    final container = ProviderContainer(
      overrides: [
        dbProvider.overrideWithValue(db),
        bootProvider.overrideWithValue(const Boot(AppSettings(forceOffline: true), AuthState(token: 't'))),
      ],
    );
    addTearDown(() async {
      container.dispose();
      await db.close();
    });

    expect(container.read(apiProvider).token, 't');
    await container.read(authProvider.notifier).logout();

    expect(container.read(authProvider).token, isNull);
    expect(container.read(apiProvider).token, isNull);
    expect(await db.getValue('token'), isNull);
  });
}
