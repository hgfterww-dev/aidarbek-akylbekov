import 'package:drift/drift.dart';

part 'db.g.dart';

class KeyValues extends Table {
  TextColumn get key => text()();
  TextColumn get value => text()();

  @override
  Set<Column> get primaryKey => {key};
}

class CachedJobs extends Table {
  TextColumn get orgId => text()();
  TextColumn get id => text()();
  TextColumn get json => text()();
  TextColumn get extras => text().nullable()();
  DateTimeColumn get syncedAt => dateTime()();

  @override
  Set<Column> get primaryKey => {orgId, id};
}

class QueuedNotes extends Table {
  TextColumn get id => text()();
  TextColumn get orgId => text()();
  TextColumn get userId => text()();
  TextColumn get requestId => text()();
  TextColumn get requestTitle => text()();
  TextColumn get assignmentId => text()();
  TextColumn get body => text()();
  TextColumn get visibility => text()();
  DateTimeColumn get createdAt => dateTime()();
  TextColumn get status => text()();
  TextColumn get errorCode => text().nullable()();
  TextColumn get errorMessage => text().nullable()();
  IntColumn get attempts => integer().withDefault(const Constant(0))();
  DateTimeColumn get lastAttemptAt => dateTime().nullable()();

  @override
  Set<Column> get primaryKey => {id};
}

class QueuedPhotos extends Table {
  TextColumn get id => text()();
  TextColumn get noteId => text()();
  TextColumn get path => text()();
  TextColumn get name => text()();
  TextColumn get fileId => text().nullable()();
  IntColumn get position => integer()();

  @override
  Set<Column> get primaryKey => {id};
}

abstract final class QueueStatus {
  static const pending = 'PENDING';
  static const conflict = 'CONFLICT';
  static const failed = 'FAILED';
}

@DriftDatabase(tables: [KeyValues, CachedJobs, QueuedNotes, QueuedPhotos])
class AppDb extends _$AppDb {
  AppDb(super.e);

  @override
  int get schemaVersion => 1;

  Future<String?> getValue(String key) async =>
      (await (select(keyValues)..where((t) => t.key.equals(key))).getSingleOrNull())?.value;

  Future<void> setValue(String key, String? value) => value == null
      ? (delete(keyValues)..where((t) => t.key.equals(key))).go()
      : into(keyValues).insertOnConflictUpdate(KeyValue(key: key, value: value));

  Stream<List<CachedJob>> watchJobs(String orgId) => (select(cachedJobs)..where((t) => t.orgId.equals(orgId))).watch();

  Stream<CachedJob?> watchJob(String orgId, String id) =>
      (select(cachedJobs)..where((t) => t.orgId.equals(orgId) & t.id.equals(id))).watchSingleOrNull();

  Future<CachedJob?> job(String orgId, String id) =>
      (select(cachedJobs)..where((t) => t.orgId.equals(orgId) & t.id.equals(id))).getSingleOrNull();

  Future<void> replaceJobs(String orgId, List<CachedJobsCompanion> rows) => transaction(() async {
    await (delete(cachedJobs)..where((t) => t.orgId.equals(orgId))).go();
    await batch((b) => b.insertAll(cachedJobs, rows));
  });

  Future<void> upsertJob(CachedJobsCompanion row) => into(cachedJobs).insertOnConflictUpdate(row);

  Future<void> clearJobsExcept(String orgId) => (delete(cachedJobs)..where((t) => t.orgId.equals(orgId).not())).go();

  Future<void> clearJobs() => delete(cachedJobs).go();

  Future<void> deleteJob(String orgId, String id) =>
      (delete(cachedJobs)..where((t) => t.orgId.equals(orgId) & t.id.equals(id))).go();

  Stream<List<QueuedNote>> watchQueue(String orgId, String userId) =>
      (select(queuedNotes)
            ..where((t) => t.orgId.equals(orgId) & t.userId.equals(userId))
            ..orderBy([(t) => OrderingTerm.asc(t.createdAt)]))
          .watch();

  Future<List<QueuedNote>> pendingNotes(String orgId, String userId) =>
      (select(queuedNotes)
            ..where((t) => t.orgId.equals(orgId) & t.userId.equals(userId) & t.status.equals(QueueStatus.pending))
            ..orderBy([(t) => OrderingTerm.asc(t.createdAt)]))
          .get();

  Future<int> queueCount() async => (await select(queuedNotes).get()).length;

  Future<List<QueuedPhoto>> photosOf(String noteId) =>
      (select(queuedPhotos)
            ..where((t) => t.noteId.equals(noteId))
            ..orderBy([(t) => OrderingTerm.asc(t.position)]))
          .get();

  Stream<List<QueuedPhoto>> watchPhotos() => select(queuedPhotos).watch();

  Future<void> enqueue(QueuedNotesCompanion note, List<QueuedPhotosCompanion> photos) => transaction(() async {
    await into(queuedNotes).insert(note);
    for (final p in photos) {
      await into(queuedPhotos).insert(p);
    }
  });

  Future<void> setPhotoFileId(String photoId, String fileId) =>
      (update(queuedPhotos)..where((t) => t.id.equals(photoId))).write(QueuedPhotosCompanion(fileId: Value(fileId)));

  Future<void> markNote(String id, String status, {String? code, String? message, bool attempt = false}) async {
    final note = await (select(queuedNotes)..where((t) => t.id.equals(id))).getSingleOrNull();
    if (note == null) return;
    await (update(queuedNotes)..where((t) => t.id.equals(id))).write(
      QueuedNotesCompanion(
        status: Value(status),
        errorCode: Value(code),
        errorMessage: Value(message),
        attempts: Value(note.attempts + (attempt ? 1 : 0)),
        lastAttemptAt: attempt ? Value(DateTime.now().toUtc()) : const Value.absent(),
      ),
    );
  }

  Future<void> removeNote(String id) => transaction(() async {
    await (delete(queuedPhotos)..where((t) => t.noteId.equals(id))).go();
    await (delete(queuedNotes)..where((t) => t.id.equals(id))).go();
  });
}
