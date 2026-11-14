import 'dart:io';

import 'package:drift/drift.dart' show driftRuntimeOptions;
import 'package:drift/native.dart';
import 'package:fixflow_mobile/data/api.dart';
import 'package:fixflow_mobile/data/db.dart';
import 'package:fixflow_mobile/data/repository.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:path/path.dart' as p;

import 'fakes.dart';

void main() {
  driftRuntimeOptions.dontWarnAboutMultipleDatabases = true;
  late Directory dir;
  late File dbFile;

  setUp(() async {
    dir = await Directory.systemTemp.createTemp('fixflow_test');
    dbFile = File(p.join(dir.path, 'app.sqlite'));
  });

  tearDown(() async => dir.delete(recursive: true));

  Future<String> photo(String name) async {
    final f = File(p.join(dir.path, name));
    await f.writeAsBytes(List.generate(64, (i) => i));
    return f.path;
  }

  Future<String> enqueue(QueueRepository repo, {int photos = 2}) async => repo.enqueueNote(
    orgId: 'org-a',
    userId: 'tech-1',
    requestId: 'req-1',
    requestTitle: '#11 Leaking pipe',
    assignmentId: 'asg-1',
    body: 'Replaced the valve gasket, leak stopped',
    visibility: 'INTERNAL',
    photos: [for (var i = 0; i < photos; i++) PickedPhoto(await photo('pick$i.jpg'), 'pick$i.jpg')],
  );

  test('queued note and photos survive an app restart', () async {
    var db = AppDb(NativeDatabase(dbFile));
    final id = await enqueue(QueueRepository(db, dir));
    await File(p.join(dir.path, 'pick0.jpg')).delete();
    await db.close();

    db = AppDb(NativeDatabase(dbFile));
    final pending = await db.pendingNotes('org-a', 'tech-1');
    expect(pending.map((n) => n.id), [id]);
    expect(pending.single.status, QueueStatus.pending);
    expect(pending.single.body, 'Replaced the valve gasket, leak stopped');
    expect(pending.single.assignmentId, 'asg-1');
    final photos = await db.photosOf(id);
    expect(photos, hasLength(2));
    for (final ph in photos) {
      expect(File(ph.path).existsSync(), isTrue, reason: 'photo copy must not depend on the picker cache');
    }
    expect(await db.pendingNotes('org-b', 'tech-1'), isEmpty);
    await db.close();
  });

  test('replay reuses client command IDs and creates one note and one file per photo', () async {
    final db = AppDb(NativeDatabase(dbFile));
    final repo = QueueRepository(db, dir);
    final server = FakeServer();
    final id = await enqueue(repo);

    server.offline = true;
    var out = await repo.replayAll(server, 'org-a', 'tech-1');
    expect(out.stoppedBy?.isNetwork, isTrue);
    expect((await db.pendingNotes('org-a', 'tech-1')).single.attempts, 1);

    server
      ..offline = false
      ..loseNextNoteResponse = true;
    out = await repo.replayAll(server, 'org-a', 'tech-1');
    expect(out.stoppedBy?.isNetwork, isTrue);
    expect(server.savedNotes, hasLength(1), reason: 'server committed but the response was lost');
    expect(await db.pendingNotes('org-a', 'tech-1'), hasLength(1));

    out = await repo.replayAll(server, 'org-a', 'tech-1');
    expect(out.sent, 1);
    expect(server.noteCalls, [id, id]);
    expect(server.savedNotes, hasLength(1));
    expect(server.savedFiles, hasLength(2));
    expect(server.uploadCalls.toSet(), hasLength(2), reason: 'photos keep their command IDs across attempts');
    expect(server.savedNotes[id]!['attachments'], hasLength(2));
    expect(await db.pendingNotes('org-a', 'tech-1'), isEmpty);
    expect(await db.photosOf(id), isEmpty);

    out = await repo.replayAll(server, 'org-a', 'tech-1');
    expect(out.sent, 0);
    expect(server.savedNotes, hasLength(1));
    await db.close();
  });

  test('409 assignment_changed keeps the draft as a conflict until discarded', () async {
    final db = AppDb(NativeDatabase(dbFile));
    final repo = QueueRepository(db, dir);
    final server = FakeServer()
      ..failWith = ApiException(
        409,
        'assignment_changed',
        'The job was reassigned or unassigned since this was written',
        {'your_assignment_id': 'asg-1', 'assignment_status': 'UNASSIGNED', 'current_assignment_id': 'asg-2'},
      );
    final id = await enqueue(repo, photos: 1);

    final out = await repo.replayAll(server, 'org-a', 'tech-1');
    expect(out.conflicts, 1);
    expect(server.savedNotes, isEmpty);
    expect(await db.pendingNotes('org-a', 'tech-1'), isEmpty, reason: 'conflicts are not auto-replayed');
    final all = await db.watchQueue('org-a', 'tech-1').first;
    expect(all.single.id, id);
    expect(all.single.status, QueueStatus.conflict);
    expect(all.single.errorCode, 'assignment_changed');
    expect(all.single.errorMessage, contains('reassigned'));
    final photos = await db.photosOf(id);
    expect(photos, hasLength(1));
    expect(File(photos.single.path).existsSync(), isTrue);

    await repo.replayAll(server, 'org-a', 'tech-1');
    expect((await db.watchQueue('org-a', 'tech-1').first).single.status, QueueStatus.conflict);

    await repo.discard(id);
    expect(await db.watchQueue('org-a', 'tech-1').first, isEmpty);
    expect(File(photos.single.path).existsSync(), isFalse);
    await db.close();
  });
}
