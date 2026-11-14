import 'dart:typed_data';

import 'package:fixflow_mobile/data/api.dart';

/// In-memory stand-in for the backend notes/files endpoints with the same idempotency rules.
class FakeServer implements Api {
  final savedNotes = <String, Json>{};
  final savedFiles = <String, Json>{};
  final uploadCalls = <String>[];
  final noteCalls = <String>[];
  ApiException? failWith;
  bool loseNextNoteResponse = false;
  bool offline = false;

  @override
  String? get token => 'test';

  @override
  Future<Json> uploadFile(
    String requestId, {
    required Uint8List bytes,
    required String name,
    required String kind,
    required String commandId,
    String? assignmentId,
  }) async {
    if (offline) throw ApiException(null, 'network_error', 'offline');
    if (failWith != null) throw failWith!;
    uploadCalls.add(commandId);
    return savedFiles.putIfAbsent(
      commandId,
      () => {'id': 'file-$commandId', 'request_id': requestId, 'size': bytes.length},
    );
  }

  @override
  Future<Json> createNote(
    String requestId, {
    required String commandId,
    required String body,
    required String visibility,
    required List<String> attachmentIds,
    String? assignmentId,
  }) async {
    if (offline) throw ApiException(null, 'network_error', 'offline');
    if (failWith != null) throw failWith!;
    noteCalls.add(commandId);
    final payload = '$requestId|$body|$visibility|${attachmentIds.join(',')}|$assignmentId';
    final existing = savedNotes[commandId];
    if (existing != null && existing['payload'] != payload) {
      throw ApiException(409, 'idempotency_conflict', 'Idempotency key was already used with a different payload');
    }
    savedNotes[commandId] ??= {'id': 'note-$commandId', 'payload': payload, 'attachments': attachmentIds};
    if (loseNextNoteResponse) {
      loseNextNoteResponse = false;
      throw ApiException(null, 'network_error', 'connection dropped after the server committed');
    }
    return savedNotes[commandId]!;
  }

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}
