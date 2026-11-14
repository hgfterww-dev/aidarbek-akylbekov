import 'dart:async';

import '../domain/i18n.dart';

import 'dart:convert';
import 'dart:io';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../data/api.dart';
import '../data/db.dart';
import '../data/repository.dart';
import '../domain/models.dart';

const defaultBaseUrl = 'http://10.0.2.2:8000';

final dbProvider = Provider<AppDb>((ref) => throw UnimplementedError());
final filesDirProvider = Provider<Directory>((ref) => throw UnimplementedError());

class AppSettings {
  const AppSettings({this.baseUrl = defaultBaseUrl, this.forceOffline = false, this.lang = 'en'});

  final String baseUrl;
  final bool forceOffline;
  final String lang;

  AppSettings copy({String? baseUrl, bool? forceOffline, String? lang}) => AppSettings(
    baseUrl: baseUrl ?? this.baseUrl,
    forceOffline: forceOffline ?? this.forceOffline,
    lang: lang ?? this.lang,
  );
}

class AuthState {
  const AuthState({this.token, this.me, this.expired = false, this.message});

  final String? token;
  final Me? me;
  final bool expired;
  final String? message;

  bool get signedIn => token != null && me != null && !expired && me!.currentOrgId != null;
  bool get needsOrg => token != null && me != null && !expired && me!.currentOrgId == null;
}

class Boot {
  const Boot(this.settings, this.auth);

  final AppSettings settings;
  final AuthState auth;

  static Future<Boot> load(AppDb db) async {
    final meJson = await db.getValue('me');
    final token = await db.getValue('token');
    final me = meJson == null ? null : Me(jsonDecode(meJson) as Json);
    return Boot(
      AppSettings(
        baseUrl: await db.getValue('base_url') ?? defaultBaseUrl,
        forceOffline: await db.getValue('force_offline') == 'true',
        lang: await db.getValue('lang') == 'ru' ? 'ru' : 'en',
      ),
      AuthState(token: token, me: me, expired: await db.getValue('expired') == 'true'),
    );
  }
}

final bootProvider = Provider<Boot>((ref) => throw UnimplementedError());

class SettingsNotifier extends Notifier<AppSettings> {
  @override
  AppSettings build() => ref.read(bootProvider).settings;

  Future<void> setBaseUrl(String url) async {
    await ref.read(dbProvider).setValue('base_url', url);
    state = state.copy(baseUrl: url);
  }

  Future<void> setLang(String lang) async {
    await ref.read(dbProvider).setValue('lang', lang);
    state = state.copy(lang: lang);
  }

  Future<void> setForceOffline(bool v) async {
    await ref.read(dbProvider).setValue('force_offline', '$v');
    state = state.copy(forceOffline: v);
    unawaited(ref.read(onlineProvider.notifier).check());
  }
}

final settingsProvider = NotifierProvider<SettingsNotifier, AppSettings>(SettingsNotifier.new);

class AuthNotifier extends Notifier<AuthState> {
  @override
  AuthState build() => ref.read(bootProvider).auth;

  AppDb get _db => ref.read(dbProvider);

  Api get _api => buildApi(ref.read(settingsProvider), state.token, onUnauthorized: (e) => _expireOn401(ref, e));

  Future<void> _save(String token, Me me) async {
    await _db.setValue('token', token);
    await _db.setValue('me', jsonEncode(me.raw));
    await _db.setValue('expired', null);
    final org = me.currentOrgId;
    if (org != null) await _db.clearJobsExcept(org);
    state = AuthState(token: token, me: me);
  }

  Future<void> login(String email, String password) async {
    final api = buildApi(ref.read(settingsProvider), null);
    final res = await api.login(email, password);
    final me = Me(res);
    if (state.me != null && state.me!.userId != me.userId) await _db.clearJobs();
    await _save(res['token'] as String, me);
  }

  Future<void> selectOrganization(String orgId) async {
    final me = Me(await _api.selectOrganization(orgId));
    await _save(state.token!, me);
  }

  Future<void> refreshMe() async {
    if (state.token == null || state.expired) return;
    final me = Me(await _api.me());
    if (me.currentOrgId != state.me?.currentOrgId) await _db.clearJobs();
    await _save(state.token!, me);
  }

  Future<void> expire(String message) async {
    if (state.token == null || state.expired) return;
    await _db.setValue('expired', 'true');
    state = AuthState(token: state.token, me: state.me, expired: true, message: message);
  }

  Future<void> logout() async {
    final token = state.token;
    if (token != null && !state.expired) {
      try {
        await _api.logout();
      } on ApiException {
        // Signing out locally still works offline; the server session expires on its own.
      }
    }
    await _db.setValue('token', null);
    await _db.setValue('expired', null);
    await _db.clearJobs();
    state = AuthState(me: state.me);
  }
}

final authProvider = NotifierProvider<AuthNotifier, AuthState>(AuthNotifier.new);

Api buildApi(AppSettings settings, String? token, {void Function(ApiException)? onUnauthorized}) {
  final dio = Dio(
    BaseOptions(
      baseUrl: '${settings.baseUrl.replaceAll(RegExp(r'/+$'), '')}/api/v1',
      connectTimeout: const Duration(seconds: 8),
      sendTimeout: const Duration(seconds: 60),
      receiveTimeout: const Duration(seconds: 30),
    ),
  );
  if (settings.forceOffline) {
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (o, h) =>
            h.reject(DioException.connectionError(requestOptions: o, reason: 'Simulated offline mode')),
      ),
    );
  }
  return Api(settings.baseUrl, token, dio: dio, onUnauthorized: onUnauthorized);
}

void _expireOn401(Ref ref, ApiException e) {
  if (e.code == 'invalid_credentials') return;
  ref.read(authProvider.notifier).expire(e.message);
}

final apiProvider = Provider<Api>(
  (ref) => buildApi(
    ref.watch(settingsProvider),
    ref.watch(authProvider.select((s) => s.token)),
    onUnauthorized: (e) => _expireOn401(ref, e),
  ),
);

class OnlineNotifier extends Notifier<bool> {
  Timer? _timer;

  @override
  bool build() {
    ref.onDispose(() => _timer?.cancel());
    _timer = Timer.periodic(const Duration(seconds: 10), (_) => check());
    Future.microtask(check);
    return !ref.read(settingsProvider).forceOffline;
  }

  Future<void> check() async {
    try {
      await ref.read(apiProvider).live();
      state = true;
    } on ApiException {
      state = false;
    }
  }

  void networkFailed() => state = false;
}

final onlineProvider = NotifierProvider<OnlineNotifier, bool>(OnlineNotifier.new);

final jobsRepoProvider = Provider((ref) => JobsRepository(ref.watch(dbProvider)));
final queueRepoProvider = Provider((ref) => QueueRepository(ref.watch(dbProvider), ref.watch(filesDirProvider)));

final jobsProvider = StreamProvider<List<(Job, DateTime)>>((ref) {
  final org = ref.watch(authProvider.select((s) => s.me?.currentOrgId));
  if (org == null) return Stream.value(const []);
  return ref
      .watch(dbProvider)
      .watchJobs(org)
      .map((rows) => [for (final r in rows) (Job(jsonDecode(r.json) as Json), r.syncedAt)]);
});

class JobView {
  JobView(this.job, this.extras, this.syncedAt);

  final Job job;
  final Json extras;
  final DateTime syncedAt;

  List<Json> list(String key) => ((extras[key] as List?) ?? const []).cast<Json>();
}

final jobProvider = StreamProvider.autoDispose.family<JobView?, String>((ref, id) {
  final org = ref.watch(authProvider.select((s) => s.me?.currentOrgId));
  if (org == null) return Stream.value(null);
  return ref
      .watch(dbProvider)
      .watchJob(org, id)
      .map(
        (r) => r == null
            ? null
            : JobView(
                Job(jsonDecode(r.json) as Json),
                r.extras == null ? const {} : jsonDecode(r.extras!) as Json,
                r.syncedAt,
              ),
      );
});

final queueProvider = StreamProvider<List<QueuedNote>>((ref) {
  final me = ref.watch(authProvider.select((s) => s.me));
  if (me?.currentOrgId == null) return Stream.value(const []);
  return ref.watch(dbProvider).watchQueue(me!.currentOrgId!, me.userId);
});

final photosProvider = StreamProvider<Map<String, List<QueuedPhoto>>>(
  (ref) => ref.watch(dbProvider).watchPhotos().map((rows) {
    final out = <String, List<QueuedPhoto>>{};
    for (final r in rows) {
      (out[r.noteId] ??= []).add(r);
    }
    return out;
  }),
);

class SyncState {
  const SyncState({this.syncing = false, this.error, this.lastSuccess, this.message});

  final bool syncing;
  final ApiException? error;
  final DateTime? lastSuccess;
  final String? message;
}

class SyncNotifier extends Notifier<SyncState> {
  @override
  SyncState build() {
    ref.listen(onlineProvider, (prev, next) {
      if (next && prev == false) syncNow();
    });
    ref.listen(authProvider.select((s) => s.signedIn), (prev, next) {
      if (next) syncNow();
    });
    return const SyncState();
  }

  Future<void> syncNow() async {
    final auth = ref.read(authProvider);
    if (!auth.signedIn || state.syncing) return;
    final me = auth.me!;
    final api = ref.read(apiProvider);
    state = SyncState(syncing: true, lastSuccess: state.lastSuccess);
    try {
      final out = await ref.read(queueRepoProvider).replayAll(api, me.currentOrgId!, me.userId);
      if (out.stoppedBy != null) throw out.stoppedBy!;
      await ref.read(jobsRepoProvider).sync(api, me.currentOrgId!);
      final parts = [
        if (out.sent > 0) tr('{n} queued note(s) sent', {'n': out.sent}),
        if (out.conflicts > 0) tr('{n} conflict(s) need your decision', {'n': out.conflicts}),
        if (out.failed > 0) tr('{n} failed', {'n': out.failed}),
      ];
      state = SyncState(lastSuccess: DateTime.now().toUtc(), message: parts.isEmpty ? null : parts.join(', '));
    } on ApiException catch (e) {
      if (e.isNetwork) ref.read(onlineProvider.notifier).networkFailed();
      state = SyncState(error: e, lastSuccess: state.lastSuccess);
    }
  }

  Future<ApiException?> retry(QueuedNote note) async {
    final auth = ref.read(authProvider);
    if (!auth.signedIn) return ApiException(401, 'session_expired', tr('Sign in again to send queued notes'));
    await ref.read(dbProvider).markNote(note.id, QueueStatus.pending);
    final err = await ref.read(queueRepoProvider).replay(ref.read(apiProvider), note);
    if (err?.isNetwork ?? false) ref.read(onlineProvider.notifier).networkFailed();
    if (err == null) {
      final api = ref.read(apiProvider);
      unawaited(ref.read(jobsRepoProvider).refresh(api, auth.me!.currentOrgId!, note.requestId).catchError((_) {}));
    }
    return err;
  }
}

final syncProvider = NotifierProvider<SyncNotifier, SyncState>(SyncNotifier.new);

final notificationsProvider = FutureProvider<Json>((ref) async {
  ref.watch(authProvider.select((s) => s.me?.currentOrgId));
  return ref.watch(apiProvider).notifications();
});

final myTechnicianProvider = FutureProvider<Json?>((ref) async {
  final me = ref.watch(authProvider.select((s) => s.me));
  final techs = await ref.watch(apiProvider).technicians();
  return techs.where((t) => t['user_id'] == me?.userId).firstOrNull;
});
