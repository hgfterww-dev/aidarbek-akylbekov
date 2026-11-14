import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/i18n.dart';

import 'package:material_ui/material_ui.dart';

import '../data/db.dart';
import '../domain/models.dart';
import 'job_screen.dart';
import 'providers.dart';
import 'widgets.dart';

class QueueScreen extends ConsumerWidget {
  const QueueScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final queue = ref.watch(queueProvider);
    final sync = ref.watch(syncProvider);
    final online = ref.watch(onlineProvider);
    final items = queue.value ?? const [];
    return Scaffold(
      appBar: AppBar(
        title: Text(tr('Sync queue')),
        actions: [
          IconButton(
            tooltip: tr('Send pending now'),
            icon: const Icon(Icons.sync),
            onPressed: online && !sync.syncing ? () => ref.read(syncProvider.notifier).syncNow() : null,
          ),
        ],
      ),
      body: Column(
        children: [
          const OfflineBanner(),
          Expanded(
            child: queue.isLoading
                ? const Center(child: CircularProgressIndicator())
                : items.isEmpty
                ? StateView(
                    icon: Icons.cloud_done_outlined,
                    title: tr('Everything is synced'),
                    message: tr('Notes written offline wait here until they reach the server.'),
                  )
                : ListView(
                    padding: const EdgeInsets.all(8),
                    children: [
                      if (sync.error != null && sync.error!.status == 401)
                        ListTile(
                          leading: Icon(Icons.lock_clock),
                          title: Text(tr('Session expired; drafts are kept until you sign in again.')),
                        ),
                      for (final q in items)
                        Card(
                          child: Padding(padding: const EdgeInsets.all(8), child: QueuedNoteTile(q, showJob: true)),
                        ),
                    ],
                  ),
          ),
        ],
      ),
    );
  }
}

class QueuedNoteTile extends ConsumerStatefulWidget {
  const QueuedNoteTile(this.note, {super.key, this.showJob = false});

  final QueuedNote note;
  final bool showJob;

  @override
  ConsumerState<QueuedNoteTile> createState() => _QueuedNoteTileState();
}

class _QueuedNoteTileState extends ConsumerState<QueuedNoteTile> {
  bool _busy = false;

  Future<void> _retry() async {
    setState(() => _busy = true);
    final err = await ref.read(syncProvider.notifier).retry(widget.note);
    if (mounted) {
      setState(() => _busy = false);
      err == null ? showInfo(context, tr('Note sent')) : showApiError(context, err);
    }
  }

  Future<void> _discard() async {
    final ok = await confirm(
      context,
      tr('Discard draft?'),
      tr('This note and its photos will be deleted from this device and never sent. This cannot be undone.'),
      tr('Discard'),
    );
    if (ok) await ref.read(queueRepoProvider).discard(widget.note.id);
  }

  @override
  Widget build(BuildContext context) {
    final n = widget.note;
    final tz = ref.watch(authProvider).me?.timezone ?? 'UTC';
    final photos = ref.watch(photosProvider).value?[n.id] ?? const <QueuedPhoto>[];
    final online = ref.watch(onlineProvider);
    final (label, color, icon) = switch (n.status) {
      QueueStatus.conflict => (tr('Sync conflict'), Colors.red.shade700, Icons.report_problem_outlined),
      QueueStatus.failed => (tr('Rejected by server'), Colors.red.shade700, Icons.error_outline),
      _ => (tr('Pending sync'), Colors.orange.shade800, Icons.schedule),
    };
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Wrap(
            spacing: 6,
            runSpacing: 4,
            crossAxisAlignment: WrapCrossAlignment.center,
            children: [
              Pill(label, color: color, icon: icon),
              Text(
                tr('Queued {time}', {'time': fmtDateTime(n.createdAt, tz)}),
                style: Theme.of(context).textTheme.bodySmall,
              ),
              Pill(n.visibility == 'INTERNAL' ? tr('Internal') : tr('Public'), color: Colors.blueGrey),
            ],
          ),
          if (widget.showJob)
            InkWell(
              onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => JobScreen(n.requestId))),
              child: Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  n.requestTitle,
                  style: Theme.of(context).textTheme.titleSmall?.copyWith(decoration: TextDecoration.underline),
                ),
              ),
            ),
          const SizedBox(height: 4),
          Text(n.body),
          if (photos.isNotEmpty)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Wrap(
                spacing: 6,
                children: [for (final p in photos) PhotoThumb(p.path, uploaded: p.fileId != null)],
              ),
            ),
          if (n.errorMessage != null)
            Padding(
              padding: const EdgeInsets.only(top: 6),
              child: Text(
                n.status == QueueStatus.pending
                    ? tr('Last attempt failed: {msg} (attempts: {n})', {'msg': n.errorMessage, 'n': n.attempts})
                    : '${n.errorMessage} [${n.errorCode}]',
                style: TextStyle(color: n.status == QueueStatus.pending ? null : Theme.of(context).colorScheme.error),
              ),
            ),
          if (n.status == QueueStatus.conflict)
            Padding(
              padding: EdgeInsets.only(top: 4),
              child: Text(
                tr(
                  'The draft is kept on this device. Copy what you need, then discard it, or retry if access was restored.',
                ),
              ),
            ),
          Row(
            children: [
              TextButton.icon(
                onPressed: online && !_busy ? _retry : null,
                icon: _busy
                    ? const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2))
                    : const Icon(Icons.refresh),
                label: Text(tr('Retry')),
              ),
              TextButton.icon(
                onPressed: _busy ? null : _discard,
                icon: const Icon(Icons.delete_outline),
                label: Text(tr('Discard')),
              ),
            ],
          ),
        ],
      ),
    );
  }
}
