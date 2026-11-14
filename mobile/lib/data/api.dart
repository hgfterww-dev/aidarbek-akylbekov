import 'dart:typed_data';

import 'package:dio/dio.dart';

import '../domain/i18n.dart';
import '../domain/models.dart' show Json;

export '../domain/models.dart' show Json;

class ApiException implements Exception {
  ApiException(this.status, this.code, this.message, [this.details]);

  final int? status;
  final String code;
  final String message;
  final Object? details;

  bool get isNetwork => status == null;
  bool get isRetryable => status == null || status! >= 500 || status == 429;
  bool get isExpired => status == 401;

  @override
  String toString() => status == null ? message : '$message ($status $code)';
}

class Api {
  Api(String baseUrl, this.token, {Dio? dio, this.onUnauthorized})
    : dio =
          dio ??
          Dio(
            BaseOptions(
              baseUrl: '${baseUrl.replaceAll(RegExp(r'/+$'), '')}/api/v1',
              connectTimeout: const Duration(seconds: 8),
              sendTimeout: const Duration(seconds: 60),
              receiveTimeout: const Duration(seconds: 30),
            ),
          );

  final Dio dio;
  final String? token;
  final void Function(ApiException)? onUnauthorized;

  Future<dynamic> _send(
    String method,
    String path, {
    Object? data,
    Map<String, dynamic>? query,
    String? idempotencyKey,
    Duration? timeout,
  }) async {
    final auth = token == null ? null : 'Bearer $token';
    try {
      final res = await dio.request<dynamic>(
        path,
        data: data,
        queryParameters: query,
        options: Options(
          method: method,
          receiveTimeout: timeout,
          headers: {'Authorization': ?auth, 'Idempotency-Key': ?idempotencyKey},
        ),
      );
      return res.data;
    } on DioException catch (e) {
      final res = e.response;
      if (res == null) {
        throw ApiException(null, 'network_error', tr('Server is unreachable. Check the connection and the API URL.'));
      }
      final body = res.data;
      final err = body is Map && body['code'] is String
          ? ApiException(
              res.statusCode,
              body['code'] as String,
              tr('${body['message'] ?? 'Request failed'}'),
              body['details'],
            )
          : ApiException(
              res.statusCode,
              'http_${res.statusCode}',
              tr('Request failed with HTTP {status}', {'status': res.statusCode}),
            );
      if (err.isExpired) onUnauthorized?.call(err);
      throw err;
    }
  }

  Future<void> live() => _send('GET', '/health/live', timeout: const Duration(seconds: 4));

  Future<Json> login(String email, String password) async =>
      await _send('POST', '/auth/login', data: {'email': email, 'password': password, 'client': 'mobile'}) as Json;

  Future<Json> me() async => await _send('GET', '/auth/me') as Json;

  Future<Json> selectOrganization(String orgId) async =>
      await _send('POST', '/auth/organization', data: {'organization_id': orgId}) as Json;

  Future<void> logout() => _send('POST', '/auth/logout');

  Future<List<Json>> jobs() async {
    final page = await _send('GET', '/requests', query: {'page_size': 100, 'sort': 'due'}) as Json;
    return (page['items'] as List).cast<Json>();
  }

  Future<Json> job(String id) async => await _send('GET', '/requests/$id') as Json;

  Future<List<Json>> notes(String id) async => (await _send('GET', '/requests/$id/notes') as List).cast<Json>();

  Future<List<Json>> activity(String id) async => (await _send('GET', '/requests/$id/activity') as List).cast<Json>();

  Future<List<Json>> materials(String id) async => (await _send('GET', '/requests/$id/materials') as List).cast<Json>();

  Future<Json> assetHistory(String assetId) async => await _send('GET', '/assets/$assetId/history') as Json;

  Future<Json> action(String id, String action, {Json? body, required String idempotencyKey}) async =>
      await _send('POST', '/requests/$id/$action', data: body, idempotencyKey: idempotencyKey) as Json;

  Future<Json> uploadFile(
    String requestId, {
    required Uint8List bytes,
    required String name,
    required String kind,
    required String commandId,
    String? assignmentId,
  }) async {
    final form = FormData.fromMap({
      'file': MultipartFile.fromBytes(bytes, filename: name),
      'kind': kind,
      'client_command_id': commandId,
      'assignment_id': ?assignmentId,
    });
    return await _send('POST', '/requests/$requestId/files', data: form) as Json;
  }

  Future<Json> createNote(
    String requestId, {
    required String commandId,
    required String body,
    required String visibility,
    required List<String> attachmentIds,
    String? assignmentId,
  }) async => await _send(
    'POST',
    '/requests/$requestId/notes',
    data: {
      'client_command_id': commandId,
      'body': body,
      'visibility': visibility,
      'attachment_ids': attachmentIds,
      'assignment_id': ?assignmentId,
    },
  ) as Json;

  Future<List<Json>> inventory(String q) async {
    final page = await _send('GET', '/inventory', query: {'page_size': 100, if (q.isNotEmpty) 'q': q}) as Json;
    return (page['items'] as List).cast<Json>();
  }

  Future<Json> consume(
    String requestId, {
    required String commandId,
    required String itemId,
    required int quantity,
  }) async => await _send(
    'POST',
    '/requests/$requestId/materials',
    data: {'client_command_id': commandId, 'item_id': itemId, 'quantity': quantity},
  ) as Json;

  Future<Json> notifications() async => await _send('GET', '/notifications', query: {'page_size': 50}) as Json;

  Future<void> markRead(String id) => _send('POST', '/notifications/$id/read');

  Future<void> markAllRead() => _send('POST', '/notifications/read-all');

  Future<List<Json>> technicians() async => (await _send('GET', '/technicians') as List).cast<Json>();

  Future<Uint8List> fileBytes(String url) async {
    final path = url.startsWith('/api/v1') ? url.substring(7) : url;
    try {
      final res = await dio.get<List<int>>(
        path,
        options: Options(
          responseType: ResponseType.bytes,
          headers: {if (token != null) 'Authorization': 'Bearer $token'},
        ),
      );
      return Uint8List.fromList(res.data ?? const []);
    } on DioException {
      throw ApiException(null, 'file_unavailable', tr('Image could not be loaded'));
    }
  }
}
