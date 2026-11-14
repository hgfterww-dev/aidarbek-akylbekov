import 'dart:convert';
import 'dart:io';

import 'package:drift/drift.dart';
import 'package:path/path.dart' as p;
import 'package:uuid/uuid.dart';

import '../domain/i18n.dart';
import 'api.dart';
import 'db.dart';

const uuid = Uuid();

class JobsRepository {
  JobsRepository(this.db);

  final AppDb db;

  Future<void> sync(Api api, String orgId) async {
    final items = await api.jobs();
    final now = DateTime.now().toUtc();
    final rows = <CachedJobsCompanion>[];
    for (final item in items) {
      final id = item['id'] as String;
      final old = await db.job(orgId, id);
      var json = item;
      String? extras = old?.extras;
      if (const {'SCHEDULED', 'ACCEPTED', 'IN_PROGRESS', 'BLOCKED'}.contains(item['status'])) {
        json = await api.job(id);
        extras = jsonEncode(await _extras(api, json));
      } else if (old != null && (jsonDecode(old.json) as Json)['updated_at'] != null) {
        json = {...jsonDecode(old.json) as Json, ...item, 'allowed_actions': <String>[]};
      }
      rows.add(
        CachedJobsCompanion.insert(orgId: orgId, id: id, json: jsonEncode(json), extras: Value(extras), syncedAt: now),
      );
    }
    await db.replaceJobs(orgId, rows);
  }

  Future<void> refresh(Api api, String orgId, String id) async {
    final json = await api.job(id);
    final extras = await _extras(api, json);
    await db.upsertJob(
      CachedJobsCompanion.insert(
        orgId: orgId,
        id: id,
        json: jsonEncode(json),
        extras: Value(jsonEncode(extras)),
        syncedAt: DateTime.now().toUtc(),
      ),
    );
  }

  Future<void> store(String orgId, Json detail) async {
    final old = await db.job(orgId, detail['id'] as String);
    await db.upsertJob(
      CachedJobsCompanion.insert(
        orgId: orgId,
        id: detail['id'] as String,
        json: jsonEncode(detail),
        extras: Value(old?.extras),
        syncedAt: DateTime.now().toUtc(),
      ),
    );
  }

  Future<Json> _extras(Api api, Json job) async {
    final id = job['id'] as String;
    final r = await Future.wait([api.notes(id), api.activity(id), api.materials(id)]);
    final assetId = (job['asset'] as Json?)?['id'] as String?;
    Json? history;
    if (assetId != null) {
      try {
        history = await api.assetHistory(assetId);
      } on ApiException catch (e) {
        if (e.isNetwork) rethrow;
      }
    }
    return {'notes': r[0], 'activity': r[1], 'materials': r[2], 'asset_history': history};
  }
}

class PickedPhoto {
  PickedPhoto(this.path, this.name);

  final String path;
  final String name;
}

class ReplayOutcome {
  int sent = 0;
  int conflicts = 0;
  int failed = 0;
  ApiException? stoppedBy;
}

class QueueRepository {
  QueueRepository(this.db, this.filesDir);

  final AppDb db;
  final Directory filesDir;
  bool _running = false;

  Future<String> enqueueNote({
    required String orgId,
    required String userId,
    required String requestId,
    required String requestTitle,
    required String assignmentId,
    required String body,
    required String visibility,
    required List<PickedPhoto> photos,
  }) async {
    final id = uuid.v4();
    final dir = Directory(p.join(filesDir.path, 'queue'));
    await dir.create(recursive: true);
    final rows = <QueuedPhotosCompanion>[];
    for (final (i, photo) in photos.indexed) {
      final photoId = uuid.v4();
      final copy = p.join(dir.path, '$photoId${p.extension(photo.path).toLowerCase()}');
      await File(photo.path).copy(copy);
      rows.add(QueuedPhotosCompanion.insert(id: photoId, noteId: id, path: copy, name: photo.name, position: i));
    }
    await db.enqueue(
      QueuedNotesCompanion.insert(
        id: id,
        orgId: orgId,
        userId: userId,
        requestId: requestId,
        requestTitle: requestTitle,
        assignmentId: assignmentId,
        body: body,
        visibility: visibility,
        createdAt: DateTime.now().toUtc(),
        status: QueueStatus.pending,
      ),
      rows,
    );
    return id;
  }

  Future<void> discard(String id) async {
    for (final photo in await db.photosOf(id)) {
      final f = File(photo.path);
      if (await f.exists()) await f.delete();
    }
    await db.removeNote(id);
  }

  Future<ReplayOutcome> replayAll(Api api, String orgId, String userId) async {
    final out = ReplayOutcome();
    if (_running) return out;
    _running = true;
    try {
      for (final note in await db.pendingNotes(orgId, userId)) {
        final err = await replay(api, note);
        if (err == null) {
          out.sent++;
        } else if (err.isRetryable || err.isExpired) {
          out.stoppedBy = err;
          break;
        } else if (isConflict(err)) {
          out.conflicts++;
        } else {
          out.failed++;
        }
      }
    } finally {
      _running = false;
    }
    return out;
  }

  /// Sends one queued note with its photos, reusing the same client command IDs on every attempt.
  Future<ApiException?> replay(Api api, QueuedNote note) async {
    try {
      final ids = <String>[];
      for (final photo in await db.photosOf(note.id)) {
        var fileId = photo.fileId;
        if (fileId == null) {
          final file = File(photo.path);
          if (!await file.exists()) {
            throw ApiException(422, 'local_file_missing', tr('A queued photo is missing on this device'));
          }
          final res = await api.uploadFile(
            note.requestId,
            bytes: await file.readAsBytes(),
            name: photo.name,
            kind: 'NOTE',
            commandId: photo.id,
            assignmentId: note.assignmentId,
          );
          fileId = res['id'] as String;
          await db.setPhotoFileId(photo.id, fileId);
        }
        ids.add(fileId);
      }
      await api.createNote(
        note.requestId,
        commandId: note.id,
        body: note.body,
        visibility: note.visibility,
        attachmentIds: ids,
        assignmentId: note.assignmentId,
      );
      await discard(note.id);
      return null;
    } on ApiException catch (e) {
      if (e.isRetryable || e.isExpired) {
        await db.markNote(note.id, QueueStatus.pending, code: e.code, message: e.message, attempt: true);
      } else if (isConflict(e)) {
        await db.markNote(note.id, QueueStatus.conflict, code: e.code, message: conflictReason(e), attempt: true);
      } else {
        await db.markNote(note.id, QueueStatus.failed, code: e.code, message: e.message, attempt: true);
      }
      return e;
    }
  }
}

bool isConflict(ApiException e) => const {403, 404, 409}.contains(e.status);

String conflictReason(ApiException e) {
  if (e.code == 'assignment_changed') {
    final st = e.details is Map ? (e.details as Map)['assignment_status'] : null;
    return switch (st) {
      'COMPLETED' => tr('The job was completed after this note was written. It was not published.'),
      'DECLINED' => tr('You declined this job after this note was written. It was not published.'),
      _ => tr(
        'The job was reassigned or unassigned after this note was written. It was not published to the new assignment.',
      ),
    };
  }
  if (e.status == 404) return tr('The job is no longer visible to you (reassigned, removed or another organization).');
  if (e.status == 403) return tr('You no longer have permission to add notes to this job ({code}).', {'code': e.code});
  if (e.code == 'invalid_state') return tr('The job is closed or canceled: {msg}', {'msg': e.message});
  if (e.code == 'idempotency_conflict') return tr('The server already has a different command with this ID.');
  return '${e.message} (${e.code})';
}
