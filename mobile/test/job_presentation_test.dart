import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart' show Value, driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:fixflow_mobile/data/db.dart';
import 'package:fixflow_mobile/domain/i18n.dart';
import 'package:fixflow_mobile/domain/models.dart';
import 'package:fixflow_mobile/ui/job_screen.dart';
import 'package:fixflow_mobile/ui/providers.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:timezone/data/latest.dart' as tzdata;

class OfflineForTest extends OnlineNotifier {
  @override
  bool build() => false;
}

final me = Me({
  'user': {'id': 'tech-1', 'email': 'tech1@example.test', 'full_name': 'Azamat Plumber'},
  'memberships': [
    {
      'organization_id': 'org-a',
      'organization_name': 'Bishkek Facility Services',
      'timezone': 'Asia/Bishkek',
      'role': 'TECHNICIAN',
    },
  ],
  'current_organization_id': 'org-a',
  'current_role': 'TECHNICIAN',
  'session_expires_at': '2026-11-20T00:00:00Z',
});

final job = {
  'id': 'req-1',
  'number': 11,
  'title': 'Leaking pipe in the basement',
  'status': 'SCHEDULED',
  'priority': 'HIGH',
  'category': {'id': 'c1', 'name': 'Plumbing'},
  'property': {'id': 'p1', 'name': 'School No. 61'},
  'address': 'Bishkek, Toktonalieva 4',
  'technician': {'id': 't1', 'name': 'Azamat Plumber'},
  'created_at': '2026-11-13T10:00:00Z',
  'sla': {
    'budget_minutes': 480,
    'due_at': '2026-11-16T09:00:00Z',
    'remaining_minutes': 95,
    'state': 'AT_RISK',
    'paused': false,
  },
  'description': 'Water is dripping from the main pipe next to the boiler room door.',
  'asset': {'id': 'a1', 'name': 'BOIL-01 · Main boiler'},
  'requester': {'id': 'r1', 'name': 'Rustam Requester'},
  'preferred_start_at': null,
  'preferred_end_at': null,
  'assignment': {
    'id': 'asg-1',
    'technician_id': 't1',
    'technician_name': 'Azamat Plumber',
    'start_at': '2026-11-16T04:00:00Z',
    'end_at': '2026-11-16T05:30:00Z',
    'status': 'SCHEDULED',
  },
  'estimate_status': 'APPROVED',
  'estimate_total': 150000,
  'currency': 'KGS',
  'updated_at': '2026-11-13T10:00:00Z',
  'allowed_actions': ['accept', 'decline'],
};

void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
  setUpAll(tzdata.initializeTimeZones);

  testWidgets('job detail shows assignment essentials offline with actions disabled', (tester) async {
    final db = AppDb(NativeDatabase.memory());
    await db.upsertJob(
      CachedJobsCompanion.insert(
        orgId: 'org-a',
        id: 'req-1',
        json: jsonEncode(job),
        extras: Value(
          jsonEncode({
            'notes': [
              {
                'id': 'n1',
                'author_name': 'Dana Dispatcher',
                'visibility': 'INTERNAL',
                'body': 'Key is at the security desk',
                'created_at': '2026-11-13T11:00:00Z',
                'attachments': [],
              },
            ],
            'activity': [],
            'materials': [],
            'asset_history': {
              'open_requests': [{}],
              'next_maintenance': {'plan_id': 'p1', 'title': 'Boiler inspection', 'occurrence_date': '2026-12-01'},
              'history': [
                {
                  'number': 7,
                  'technician_name': 'Kanat HVAC',
                  'serviced_at': '2026-10-01T08:00:00Z',
                  'outcome': 'Replaced pressure valve',
                  'materials': [
                    {'total': 2500},
                  ],
                  'materials_total': 2500,
                },
              ],
            },
          }),
        ),
        syncedAt: DateTime.utc(2026, 11, 14, 6),
      ),
    );
    await db.enqueue(
      QueuedNotesCompanion.insert(
        id: 'cmd-1',
        orgId: 'org-a',
        userId: 'tech-1',
        requestId: 'req-1',
        requestTitle: '#11 Leaking pipe',
        assignmentId: 'asg-1',
        body: 'Arrived, shutting off the water',
        visibility: 'INTERNAL',
        createdAt: DateTime.utc(2026, 11, 14, 7),
        status: QueueStatus.pending,
      ),
      const [],
    );

    await tester.pumpWidget(
      ProviderScope(
        retry: (_, _) => null,
        overrides: [
          dbProvider.overrideWithValue(db),
          filesDirProvider.overrideWithValue(Directory.systemTemp),
          bootProvider.overrideWithValue(Boot(const AppSettings(), AuthState(token: 't', me: me))),
          onlineProvider.overrideWith(OfflineForTest.new),
        ],
        child: const MaterialApp(home: JobScreen('req-1')),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Job #11'), findsOneWidget);
    expect(find.text('Leaking pipe in the basement'), findsOneWidget);
    expect(find.text('Bishkek, Toktonalieva 4'), findsOneWidget);
    expect(find.text('School No. 61'), findsOneWidget);
    expect(find.text('BOIL-01 · Main boiler'), findsOneWidget);
    expect(find.text('Plumbing'), findsOneWidget);
    expect(find.text('High'), findsOneWidget);
    expect(find.text('Mon 16 Nov, 10:00 - 11:30'), findsOneWidget, reason: 'appointment in the organization time zone');
    expect(find.text('SLA At risk'), findsOneWidget);
    expect(find.textContaining('disabled offline'), findsOneWidget);

    final accept = tester.widget<FilledButton>(find.widgetWithText(FilledButton, 'Accept'));
    expect(accept.onPressed, isNull, reason: 'online-only actions are disabled offline');
    final decline = tester.widget<OutlinedButton>(find.widgetWithText(OutlinedButton, 'Decline'));
    expect(decline.onPressed, isNull);
    expect(find.text('Start work'), findsNothing, reason: 'only server-allowed actions are shown');

    await tester.scrollUntilVisible(find.text('1,500.00 KGS'), 200);
    expect(find.text('1 h 35 min business time'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Key is at the security desk'), 200);
    expect(find.text('Arrived, shutting off the water'), findsOneWidget);
    expect(find.text('Pending sync'), findsOneWidget);
    expect(find.text('Add note'), findsOneWidget, reason: 'notes can be queued offline');

    await tester.scrollUntilVisible(find.text('Asset service history'), 200);
    expect(find.text('2026-12-01 · Boiler inspection'), findsOneWidget);
    expect(find.textContaining('Replaced pressure valve'), findsOneWidget);
    expect(find.textContaining('Materials: 25.00 KGS'), findsOneWidget);

    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(seconds: 1));
    await tester.runAsync(db.close);
  });

  testWidgets('job detail is shown in Russian when the language is switched', (tester) async {
    await initializeDateFormatting('ru');
    appLang = 'ru';
    addTearDown(() => appLang = 'en');
    final db = AppDb(NativeDatabase.memory());
    await db.upsertJob(
      CachedJobsCompanion.insert(
        orgId: 'org-a',
        id: 'req-1',
        json: jsonEncode(job),
        syncedAt: DateTime.utc(2026, 11, 14, 6),
      ),
    );
    await tester.pumpWidget(
      ProviderScope(
        retry: (_, _) => null,
        overrides: [
          dbProvider.overrideWithValue(db),
          filesDirProvider.overrideWithValue(Directory.systemTemp),
          bootProvider.overrideWithValue(Boot(const AppSettings(lang: 'ru'), AuthState(token: 't', me: me))),
          onlineProvider.overrideWith(OfflineForTest.new),
        ],
        child: const MaterialApp(home: JobScreen('req-1')),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Задание №11'), findsOneWidget);
    expect(find.text('Назначена'), findsWidgets, reason: 'status labels');
    expect(find.text('Принять'), findsOneWidget);
    expect(find.text('Отказаться'), findsOneWidget);
    expect(find.textContaining('недоступна офлайн'), findsOneWidget);
    expect(find.text('пн 16 нояб., 10:00 - 11:30'), findsOneWidget, reason: 'dates use the Russian locale');
    expect(find.text('Accept'), findsNothing);

    await tester.pumpWidget(const SizedBox());
    await tester.pump(const Duration(seconds: 1));
    await tester.runAsync(db.close);
  });
}
