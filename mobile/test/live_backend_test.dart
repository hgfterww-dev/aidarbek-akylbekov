// Opt-in check against a running seeded backend:
//   FIXFLOW_API=http://localhost:8000 flutter test test/live_backend_test.dart
// It writes notes to the local demo data and reassigns one SCHEDULED job of tech1.bfs to the same slot.
import 'dart:convert';
import 'dart:io';

import 'package:drift/native.dart';
import 'package:fixflow_mobile/data/api.dart';
import 'package:fixflow_mobile/data/db.dart';
import 'package:fixflow_mobile/data/repository.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:path/path.dart' as p;

const password = 'FixFlow-demo-2026';
final png = base64Decode(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8DwHwAFBQIAX8jx0gAAAABJRU5ErkJggg==',
);

class DroppingApi extends Api {
  DroppingApi(super.baseUrl, super.token);

  bool drop = true;

  @override
  Future<Json> createNote(
    String requestId, {
    required String commandId,
    required String body,
    required String visibility,
    required List<String> attachmentIds,
    String? assignmentId,
  }) async {
    final res = await super.createNote(
      requestId,
      commandId: commandId,
      body: body,
      visibility: visibility,
      attachmentIds: attachmentIds,
      assignmentId: assignmentId,
    );
    if (drop) {
      drop = false;
      throw ApiException(null, 'network_error', 'response lost');
    }
    return res;
  }
}

void main() {
  final base = Platform.environment['FIXFLOW_API'];

  Future<String> login(String user) async =>
      (await Api(base!, null).login('$user@demo.fixflow.test', password))['token'] as String;

  test('offline note replay and reassignment conflict against the real backend', () async {
    final dir = await Directory.systemTemp.createTemp('fixflow_live');
    final db = AppDb(NativeDatabase(File(p.join(dir.path, 'app.sqlite'))));
    final repo = QueueRepository(db, dir);
    final tech = DroppingApi(base!, await login('tech1.bfs'));
    final me = await tech.me();
    final org = me['current_organization_id'] as String;
    final userId = (me['user'] as Json)['id'] as String;
    final jobs = await tech.jobs();
    final active = jobs.firstWhere((j) => j['status'] == 'IN_PROGRESS');
    final detail = await tech.job(active['id'] as String);
    final photo = File(p.join(dir.path, 'evidence.png'))..writeAsBytesSync(png);

    Future<String> enqueue(Json job, String assignmentId, String body) => repo.enqueueNote(
      orgId: org,
      userId: userId,
      requestId: job['id'] as String,
      requestTitle: '#${job['number']}',
      assignmentId: assignmentId,
      body: body,
      visibility: 'INTERNAL',
      photos: [PickedPhoto(photo.path, 'evidence.png')],
    );

    final body = 'Live replay check ${DateTime.now().toIso8601String()}';
    final id = await enqueue(detail, (detail['assignment'] as Json)['id'] as String, body);
    var out = await repo.replayAll(tech, org, userId);
    expect(out.stoppedBy?.isNetwork, isTrue, reason: 'first response is dropped after the server committed');
    out = await repo.replayAll(tech, org, userId);
    expect(out.sent, 1);
    final mine = (await tech.notes(detail['id'] as String)).where((n) => n['client_command_id'] == id).toList();
    expect(mine, hasLength(1));
    expect(mine.single['body'], body);
    expect(mine.single['attachments'], hasLength(1));

    final scheduled = await tech.job(jobs.firstWhere((j) => j['status'] == 'SCHEDULED')['id'] as String);
    final old = scheduled['assignment'] as Json;
    final noteId = await enqueue(scheduled, old['id'] as String, 'Written offline before reassignment');
    final dispatcher = Api(base, await login('dispatcher.bfs'));
    final rid = scheduled['id'] as String;
    await dispatcher.action(rid, 'unassign', body: {'reason': 'Live check reassignment'}, idempotencyKey: uuid.v4());
    await dispatcher.action(
      rid,
      'assign',
      body: {'technician_id': old['technician_id'], 'start_at': old['start_at'], 'end_at': old['end_at']},
      idempotencyKey: uuid.v4(),
    );
    out = await repo.replayAll(tech, org, userId);
    expect(out.conflicts, 1);
    final q = (await db.watchQueue(org, userId).first).single;
    expect(q.id, noteId);
    expect(q.status, QueueStatus.conflict);
    expect(q.errorCode, 'assignment_changed');
    expect((await tech.notes(rid)).where((n) => n['client_command_id'] == noteId), isEmpty);

    await db.close();
    await dir.delete(recursive: true);
  }, skip: base == null ? 'set FIXFLOW_API to run against a live backend' : false);
}
