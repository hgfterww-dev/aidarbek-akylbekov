import 'dart:io';

import '../domain/i18n.dart';

import 'dart:async';
import 'dart:typed_data';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../data/api.dart';
import '../data/db.dart';
import '../data/repository.dart';
import '../domain/models.dart';
import 'note_screen.dart';
import 'providers.dart';
import 'queue_screen.dart';
import 'widgets.dart';

final fileBytesProvider = FutureProvider.autoDispose.family<Uint8List, String>(
  (ref, url) => ref.read(apiProvider).fileBytes(url),
);

class JobScreen extends ConsumerStatefulWidget {
  const JobScreen(this.id, {super.key});

  final String id;

  @override
  ConsumerState<JobScreen> createState() => _JobScreenState();
}

class _JobScreenState extends ConsumerState<JobScreen> {
  ApiException? _error;
  bool _loading = false;
  String? _busyAction;

  @override
  void initState() {
    super.initState();
    Future.microtask(_refresh);
  }

  String get _org => ref.read(authProvider).me!.currentOrgId!;

  Future<void> _refresh() async {
    if (!ref.read(onlineProvider)) return;
    setState(() => _loading = true);
    try {
      await ref.read(jobsRepoProvider).refresh(ref.read(apiProvider), _org, widget.id);
      if (mounted) setState(() => _error = null);
    } on ApiException catch (e) {
      if (e.isNetwork) ref.read(onlineProvider.notifier).networkFailed();
      // Reassigned or removed: drop the stale cached copy so the job and its actions disappear.
      if (e.status == 404) await ref.read(dbProvider).deleteJob(_org, widget.id);
      if (mounted) setState(() => _error = e);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _act(Job job, String action) async {
    Json? body;
    if (action == 'complete') {
      await Navigator.push(context, MaterialPageRoute(builder: (_) => CompleteScreen(job)));
      return;
    }
    if (const {'decline', 'block', 'unblock'}.contains(action)) {
      final reason = await askReason(context, tr(actionLabels[action]!), switch (action) {
        'decline' => tr('Why are you declining this job?'),
        'block' => tr('What is blocking the work?'),
        _ => tr('How was the blocker resolved?'),
      });
      if (reason == null) return;
      body = {'reason': reason};
    } else if (!await confirm(
      context,
      '${tr(actionLabels[action]!)}?',
      tr('Job #{n}: {title}', {'n': job.number, 'title': job.title}),
      tr(actionLabels[action]!),
    )) {
      return;
    }
    setState(() => _busyAction = action);
    try {
      final detail = await ref.read(apiProvider).action(job.id, action, body: body, idempotencyKey: uuid.v4());
      await ref.read(jobsRepoProvider).store(_org, detail);
      if (mounted) {
        showInfo(
          context,
          tr('{action}: job is now {status}', {
            'action': tr(actionLabels[action]!),
            'status': humanize(detail['status'] as String),
          }),
        );
      }
      await _refresh();
    } on ApiException catch (e) {
      if (e.isNetwork) ref.read(onlineProvider.notifier).networkFailed();
      if (mounted) showApiError(context, e);
      await _refresh();
    } finally {
      if (mounted) setState(() => _busyAction = null);
    }
  }

  @override
  Widget build(BuildContext context) {
    final view = ref.watch(jobProvider(widget.id));
    final online = ref.watch(onlineProvider);
    final me = ref.watch(authProvider).me!;
    final tz = me.timezone;
    final queue = (ref.watch(queueProvider).value ?? const <QueuedNote>[])
        .where((q) => q.requestId == widget.id)
        .toList();
    final v = view.value;

    Widget body;
    if (view.isLoading || (v == null && _loading)) {
      body = const Center(child: CircularProgressIndicator());
    } else if (v == null) {
      body = _error != null
          ? (_error!.status == 404
                ? StateView(
                    icon: Icons.search_off,
                    title: tr('Job not available'),
                    message: tr('This job is no longer assigned to you or does not exist.'),
                  )
                : StateView.error(_error!, onRetry: _refresh))
          : StateView(
              icon: Icons.cloud_off,
              title: tr('Not cached'),
              message: tr('Open this job while online to make it available offline.'),
            );
    } else {
      final job = v.job;
      final a = job.assignment;
      final sla = job.sla;
      final actions = job.allowedActions.where(actionLabels.containsKey).toList();
      final canNote = a != null && job.status != 'CLOSED' && job.status != 'CANCELED';
      body = RefreshIndicator(
        onRefresh: _refresh,
        child: ListView(
          padding: const EdgeInsets.only(bottom: 96),
          children: [
            if (_error != null)
              ListTile(
                tileColor: Theme.of(context).colorScheme.errorContainer,
                leading: const Icon(Icons.error_outline),
                title: Text(
                  _error!.status == 404
                      ? tr('No longer assigned to you')
                      : _error!.status == 403
                      ? tr('Permission denied')
                      : _error!.isNetwork
                      ? tr('Offline')
                      : tr('Could not refresh'),
                ),
                subtitle: Text(
                  tr('{msg}. Showing data cached {time}.', {
                    'msg': _error!.message,
                    'time': fmtDateTime(v.syncedAt, tz),
                  }),
                ),
              ),
            Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(job.title, style: Theme.of(context).textTheme.titleLarge),
                  const SizedBox(height: 8),
                  Wrap(
                    spacing: 6,
                    runSpacing: 4,
                    children: [
                      Pill(humanize(job.status)),
                      Pill(humanize(job.priority), color: priorityColor(job.priority)),
                      Pill('SLA ${humanize(sla.state)}', color: slaColor(sla.state), icon: slaIcon(sla.state)),
                    ],
                  ),
                ],
              ),
            ),
            Section(tr('Actions'), [
              if (!job.isDetail)
                Text(tr('Open this job while online to load the available actions.'))
              else if (actions.isEmpty)
                Text(tr('No technician actions are available in the current status.'))
              else ...[
                if (!online)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 8),
                    child: Text(
                      tr(
                        'Status changes need a connection to the server and are disabled offline. Notes and photos can still be queued.',
                      ),
                      style: TextStyle(color: Theme.of(context).colorScheme.error),
                    ),
                  ),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final act in actions)
                      (act == 'decline' || act == 'block' ? OutlinedButton.new : FilledButton.new)(
                        onPressed: online && _busyAction == null ? () => _act(job, act) : null,
                        child: _busyAction == act
                            ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                            : Text(tr(actionLabels[act]!)),
                      ),
                  ],
                ),
              ],
              if (job.status == 'ACCEPTED' && !actions.contains('start') && job.estimateStatus != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(
                    tr('Work can start after the customer approves the estimate (now {status}).', {
                      'status': humanize(job.estimateStatus!),
                    }),
                  ),
                ),
            ]),
            Section(tr('Visit'), [
              Field(tr('Appointment'), a == null ? tr('Not scheduled') : fmtWindow(a.startAt, a.endAt, tz)),
              if (a != null) Field(tr('Duration'), fmtMinutes(a.endAt.difference(a.startAt).inMinutes)),
              if (job.preferredStart != null && job.preferredEnd != null)
                Field(tr('Preferred'), fmtWindow(job.preferredStart!, job.preferredEnd!, tz)),
              if (a != null) Field(tr('Assignment'), humanize(a.status)),
            ]),
            Section(tr('Location and equipment'), [
              Field(tr('Property'), job.property),
              Field(tr('Address'), job.address),
              Field(tr('Asset'), job.asset ?? tr('None')),
              Field(tr('Category'), job.category),
              if (job.requester != null) Field(tr('Customer'), job.requester!),
            ]),
            if (job.description != null) Section(tr('Description'), [Text(job.description!)]),
            Section(tr('Estimate and SLA'), [
              Field(tr('Estimate'), job.estimateStatus == null ? tr('No estimate') : humanize(job.estimateStatus!)),
              if (job.estimateTotal != null) Field(tr('Estimated total'), money(job.estimateTotal!, job.currency)),
              Field(tr('SLA state'), humanize(sla.state) + (sla.paused ? ' (paused)' : '')),
              Field(tr('Due'), sla.dueAt == null ? tr('Paused') : fmtDateTime(sla.dueAt!, tz)),
              Field(
                sla.state == 'OVERDUE' ? tr('Overdue') : tr('Remaining'),
                tr('{time} business time', {'time': fmtMinutes(sla.remainingMinutes)}),
              ),
            ]),
            Section(tr('Notes'), [
              for (final q in queue) QueuedNoteTile(q),
              for (final n in v.list('notes').reversed) _NoteTile(n, tz),
              if (queue.isEmpty && v.list('notes').isEmpty) Text(tr('No notes yet')),
            ]),
            Section(tr('Materials used'), [
              for (final m in v.list('materials'))
                Field(
                  '${m['quantity']} ${m['unit']}',
                  '${m['item_name']} (${m['item_code']}) · ${money(m['total'] as int)}',
                ),
              if (v.list('materials').isEmpty) Text(tr('No materials recorded')),
              if (job.status == 'IN_PROGRESS' && job.allowedActions.contains('complete')) ...[
                const SizedBox(height: 8),
                OutlinedButton.icon(
                  icon: const Icon(Icons.inventory_2_outlined),
                  label: Text(tr('Record material')),
                  onPressed: online
                      ? () async {
                          await Navigator.push(context, MaterialPageRoute(builder: (_) => MaterialScreen(job)));
                          await _refresh();
                        }
                      : null,
                ),
                if (!online) Text(tr('Recording materials changes stock and needs a connection.')),
              ],
            ]),
            if (v.extras['asset_history'] is Map) _assetHistory(v.extras['asset_history'] as Json, tz),
            Section(tr('History'), [
              for (final e in v.list('activity').reversed.take(30))
                Field(
                  fmtDateTime(DateTime.parse(e['at'] as String), tz),
                  '${humanize((e['action'] as String).replaceAll('.', ' '))}${e['actor_name'] != null ? ' · ${e['actor_name']}' : ''}',
                ),
              if (v.list('activity').isEmpty) Text(tr('No history available offline')),
            ]),
          ],
        ),
      );
      return Scaffold(
        appBar: AppBar(
          title: Text(tr('Job #{n}', {'n': job.number})),
          actions: [
            if (_loading)
              const Padding(
                padding: EdgeInsets.all(16),
                child: SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)),
              ),
          ],
        ),
        floatingActionButton: canNote
            ? FloatingActionButton.extended(
                icon: const Icon(Icons.note_add_outlined),
                label: Text(tr('Add note')),
                onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => NoteScreen(job))),
              )
            : null,
        body: Column(
          children: [
            const OfflineBanner(),
            Expanded(child: body),
          ],
        ),
      );
    }
    return Scaffold(
      appBar: AppBar(title: Text(tr('Job'))),
      body: Column(
        children: [
          const OfflineBanner(),
          Expanded(child: body),
        ],
      ),
    );
  }
}

Widget _assetHistory(Json h, String tz) {
  final entries = ((h['history'] as List?) ?? const []).cast<Json>();
  final next = h['next_maintenance'] as Json?;
  final open = ((h['open_requests'] as List?) ?? const []).length;
  return Section(tr('Asset service history'), [
    Field(tr('Open work'), tr('{n} request(s)', {'n': open})),
    Field(
      tr('Next maintenance'),
      next == null ? tr('None scheduled') : '${next['occurrence_date']} · ${next['title']}',
    ),
    if (entries.isEmpty) Text(tr('No completed service yet')),
    for (final e in entries.take(5))
      Field(
        fmtDateTime(DateTime.parse(e['serviced_at'] as String), tz),
        [
          '#${e['number']} · ${e['technician_name'] ?? tr('Unknown')}',
          '${e['outcome']}',
          if ((e['materials'] as List).isNotEmpty) tr('Materials: {sum}', {'sum': money(e['materials_total'] as int)}),
        ].join('\n'),
      ),
  ]);
}

class _NoteTile extends StatelessWidget {
  const _NoteTile(this.n, this.tz);

  final Json n;
  final String tz;

  @override
  Widget build(BuildContext context) {
    final files = (n['attachments'] as List).cast<Json>();
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(
                child: Text(
                  '${n['author_name']} · ${fmtDateTime(DateTime.parse(n['created_at'] as String), tz)}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ),
              Pill(n['visibility'] == 'INTERNAL' ? tr('Internal') : tr('Public'), color: Colors.blueGrey),
            ],
          ),
          const SizedBox(height: 2),
          Text(n['body'] as String),
          if (files.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Wrap(
                spacing: 6,
                children: [for (final f in files) RemoteImage(f['url'] as String, label: f['original_name'] as String)],
              ),
            ),
        ],
      ),
    );
  }
}

class RemoteImage extends ConsumerWidget {
  const RemoteImage(this.url, {super.key, required this.label});

  final String url;
  final String label;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final bytes = ref.watch(fileBytesProvider(url));
    return SizedBox(
      width: 72,
      height: 72,
      child: bytes.when(
        data: (b) => ClipRRect(
          borderRadius: BorderRadius.circular(6),
          child: Image.memory(b, fit: BoxFit.cover, semanticLabel: label),
        ),
        loading: () => const Center(child: CircularProgressIndicator(strokeWidth: 2)),
        error: (_, _) => Tooltip(
          message: tr('{name} (available online)', {'name': label}),
          child: const Icon(Icons.image_not_supported_outlined),
        ),
      ),
    );
  }
}

Future<String?> askReason(BuildContext context, String title, String hint) {
  final c = TextEditingController();
  return showDialog<String>(
    context: context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, set) => AlertDialog(
        title: Text(title),
        content: TextField(
          controller: c,
          autofocus: true,
          maxLines: 3,
          maxLength: 1000,
          decoration: InputDecoration(labelText: hint, helperText: tr('At least 3 characters')),
          onChanged: (_) => set(() {}),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: Text(tr('Cancel'))),
          FilledButton(
            onPressed: c.text.trim().length >= 3 ? () => Navigator.pop(ctx, c.text.trim()) : null,
            child: Text(title),
          ),
        ],
      ),
    ),
  );
}

class CompleteScreen extends ConsumerStatefulWidget {
  const CompleteScreen(this.job, {super.key});

  final Job job;

  @override
  ConsumerState<CompleteScreen> createState() => _CompleteScreenState();
}

class _CompleteScreenState extends ConsumerState<CompleteScreen> {
  final _note = TextEditingController();
  final _photos = <(String commandId, XFile file, String? fileId)>[];
  final _key = uuid.v4();
  bool _busy = false;
  String? _progress;

  Future<void> _pick(ImageSource source) async {
    final picker = ImagePicker();
    final files = source == ImageSource.camera
        ? [?await picker.pickImage(source: source, imageQuality: 85, maxWidth: 2560)]
        : await picker.pickMultiImage(imageQuality: 85, maxWidth: 2560, limit: 5);
    for (final f in files) {
      if (await File(f.path).length() > 10 * 1024 * 1024) {
        if (mounted) showInfo(context, tr('{name} is larger than 10 MiB and was skipped', {'name': f.name}));
        continue;
      }
      setState(() => _photos.add((uuid.v4(), f, null)));
    }
  }

  Future<void> _submit() async {
    final api = ref.read(apiProvider);
    final org = ref.read(authProvider).me!.currentOrgId!;
    setState(() => _busy = true);
    try {
      for (var i = 0; i < _photos.length; i++) {
        final (cmd, file, fileId) = _photos[i];
        if (fileId != null) continue;
        setState(() => _progress = tr('Uploading photo {i} of {n}...', {'i': i + 1, 'n': _photos.length}));
        final res = await api.uploadFile(
          widget.job.id,
          bytes: await file.readAsBytes(),
          name: file.name,
          kind: 'COMPLETION',
          commandId: cmd,
          assignmentId: widget.job.assignment?.id,
        );
        _photos[i] = (cmd, file, res['id'] as String);
      }
      setState(() => _progress = tr('Completing job...'));
      final detail = await api.action(
        widget.job.id,
        'complete',
        body: {'completion_note': _note.text.trim()},
        idempotencyKey: _key,
      );
      await ref.read(jobsRepoProvider).store(org, detail);
      unawaited(ref.read(jobsRepoProvider).refresh(api, org, widget.job.id).catchError((_) {}));
      if (mounted) {
        showInfo(context, tr('Job #{n} completed', {'n': widget.job.number}));
        Navigator.pop(context);
      }
    } on ApiException catch (e) {
      if (e.isNetwork) ref.read(onlineProvider.notifier).networkFailed();
      if (mounted) showApiError(context, e);
    } finally {
      if (mounted) {
        setState(() {
          _busy = false;
          _progress = null;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final online = ref.watch(onlineProvider);
    final noteOk = _note.text.trim().length >= 20;
    final ready = online && noteOk && _photos.isNotEmpty && !_busy;
    return Scaffold(
      appBar: AppBar(title: Text(tr('Complete #{n}', {'n': widget.job.number}))),
      body: Column(
        children: [
          const OfflineBanner(),
          Expanded(
            child: ListView(
              padding: const EdgeInsets.all(16),
              children: [
                TextField(
                  controller: _note,
                  maxLines: 5,
                  maxLength: 3000,
                  enabled: !_busy,
                  onChanged: (_) => setState(() {}),
                  decoration: InputDecoration(
                    labelText: tr('Completion note'),
                    border: const OutlineInputBorder(),
                    helperText: tr('Visible to the customer. At least 20 characters.'),
                    errorText: _note.text.isNotEmpty && !noteOk
                        ? tr('{n}/20 characters', {'n': _note.text.trim().length})
                        : null,
                  ),
                ),
                const SizedBox(height: 12),
                Text(tr('Completion photos (at least one)'), style: Theme.of(context).textTheme.titleSmall),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  runSpacing: 8,
                  children: [
                    for (final (i, p) in _photos.indexed)
                      PhotoThumb(
                        p.$2.path,
                        uploaded: p.$3 != null,
                        onRemove: _busy || p.$3 != null ? null : () => setState(() => _photos.removeAt(i)),
                      ),
                  ],
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    OutlinedButton.icon(
                      onPressed: _busy ? null : () => _pick(ImageSource.camera),
                      icon: const Icon(Icons.photo_camera),
                      label: Text(tr('Camera')),
                    ),
                    const SizedBox(width: 8),
                    OutlinedButton.icon(
                      onPressed: _busy ? null : () => _pick(ImageSource.gallery),
                      icon: const Icon(Icons.photo_library),
                      label: Text(tr('Gallery')),
                    ),
                  ],
                ),
                const SizedBox(height: 24),
                if (!online)
                  Text(
                    tr('Completing a job needs a connection to the server.'),
                    style: TextStyle(color: Theme.of(context).colorScheme.error),
                  ),
                if (_progress != null) Padding(padding: const EdgeInsets.only(bottom: 8), child: Text(_progress!)),
                FilledButton(onPressed: ready ? _submit : null, child: Text(tr('Complete job'))),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class PhotoThumb extends StatelessWidget {
  const PhotoThumb(this.path, {super.key, this.onRemove, this.uploaded = false});

  final String path;
  final VoidCallback? onRemove;
  final bool uploaded;

  @override
  Widget build(BuildContext context) => Stack(
    children: [
      ClipRRect(
        borderRadius: BorderRadius.circular(6),
        child: Image.file(
          File(path),
          width: 84,
          height: 84,
          fit: BoxFit.cover,
          semanticLabel: tr('Selected photo'),
          errorBuilder: (_, _, _) => const SizedBox(width: 84, height: 84, child: Icon(Icons.broken_image)),
        ),
      ),
      if (uploaded) const Positioned(left: 2, bottom: 2, child: Icon(Icons.cloud_done, color: Colors.white, size: 18)),
      if (onRemove != null)
        Positioned(
          right: 0,
          top: 0,
          child: IconButton.filledTonal(
            visualDensity: VisualDensity.compact,
            tooltip: tr('Remove photo'),
            icon: const Icon(Icons.close, size: 16),
            onPressed: onRemove,
          ),
        ),
    ],
  );
}

class MaterialScreen extends ConsumerStatefulWidget {
  const MaterialScreen(this.job, {super.key});

  final Job job;

  @override
  ConsumerState<MaterialScreen> createState() => _MaterialScreenState();
}

class _MaterialScreenState extends ConsumerState<MaterialScreen> {
  final _q = TextEditingController();
  final _qty = TextEditingController(text: '1');
  Future<List<Json>>? _items;
  Json? _item;
  String? _key;
  String? _lastPayload;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _search();
  }

  void _search() => setState(() => _items = ref.read(apiProvider).inventory(_q.text.trim()));

  Future<void> _submit() async {
    final qty = int.tryParse(_qty.text.trim());
    if (_item == null || qty == null || qty <= 0) return;
    final payload = '${_item!['id']}:$qty';
    if (payload != _lastPayload) {
      _key = uuid.v4();
      _lastPayload = payload;
    }
    setState(() => _busy = true);
    try {
      final res = await ref
          .read(apiProvider)
          .consume(widget.job.id, commandId: _key!, itemId: _item!['id'] as String, quantity: qty);
      if (mounted) {
        showInfo(
          context,
          tr('Recorded {qty} {unit} of {item}. Remaining stock: {left}', {
            'qty': qty,
            'unit': res['unit'],
            'item': res['item_name'],
            'left': res['remaining_stock'],
          }),
        );
        Navigator.pop(context);
      }
    } on ApiException catch (e) {
      if (e.isNetwork) ref.read(onlineProvider.notifier).networkFailed();
      if (mounted) showApiError(context, e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final online = ref.watch(onlineProvider);
    final qty = int.tryParse(_qty.text.trim());
    return Scaffold(
      appBar: AppBar(title: Text(tr('Material for #{n}', {'n': widget.job.number}))),
      body: Column(
        children: [
          const OfflineBanner(),
          Padding(
            padding: const EdgeInsets.all(12),
            child: TextField(
              controller: _q,
              decoration: InputDecoration(
                labelText: tr('Search inventory'),
                border: const OutlineInputBorder(),
                suffixIcon: IconButton(icon: const Icon(Icons.search), onPressed: _search, tooltip: tr('Search')),
              ),
              onSubmitted: (_) => _search(),
            ),
          ),
          Expanded(
            child: FutureBuilder<List<Json>>(
              future: _items,
              builder: (context, snap) {
                if (snap.connectionState != ConnectionState.done) {
                  return const Center(child: CircularProgressIndicator());
                }
                if (snap.hasError) {
                  final e = snap.error;
                  return e is ApiException ? StateView.error(e, onRetry: _search) : Center(child: Text('$e'));
                }
                final items = snap.data!;
                if (items.isEmpty) return StateView(icon: Icons.inventory_2_outlined, title: tr('No items found'));
                return RadioGroup<String>(
                  groupValue: _item?['id'] as String?,
                  onChanged: (id) => setState(() => _item = items.firstWhere((i) => i['id'] == id)),
                  child: ListView(
                    children: [
                      for (final i in items)
                        RadioListTile<String>(
                          value: i['id'] as String,
                          enabled: i['is_active'] == true && (i['quantity'] as int) > 0,
                          title: Text('${i['name']} (${i['code']})'),
                          subtitle: Text(
                            tr('In stock: {qty} {unit} · {price} per {unit}', {
                                  'qty': i['quantity'],
                                  'unit': i['unit'],
                                  'price': money(i['unit_price'] as int),
                                }) +
                                (i['low_stock'] == true ? tr(' · low stock') : ''),
                          ),
                        ),
                    ],
                  ),
                );
              },
            ),
          ),
          SafeArea(
            child: Padding(
              padding: const EdgeInsets.all(12),
              child: Row(
                children: [
                  SizedBox(
                    width: 110,
                    child: TextField(
                      controller: _qty,
                      keyboardType: TextInputType.number,
                      onChanged: (_) => setState(() {}),
                      decoration: InputDecoration(
                        labelText: tr('Quantity'),
                        border: const OutlineInputBorder(),
                        errorText: qty == null || qty <= 0 ? tr('Positive number') : null,
                      ),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      onPressed: online && !_busy && _item != null && qty != null && qty > 0 ? _submit : null,
                      child: Text(_busy ? tr('Recording...') : tr('Record usage')),
                    ),
                  ),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
