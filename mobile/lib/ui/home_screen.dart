import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/i18n.dart';

import 'package:material_ui/material_ui.dart';

import '../data/db.dart';
import '../domain/models.dart';
import 'inbox_screen.dart';
import 'job_screen.dart';
import 'profile_screen.dart';
import 'providers.dart';
import 'queue_screen.dart';
import 'widgets.dart';

class HomeScreen extends ConsumerStatefulWidget {
  const HomeScreen({super.key});

  @override
  ConsumerState<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends ConsumerState<HomeScreen> {
  int _tab = 0;

  @override
  void initState() {
    super.initState();
    Future.microtask(() {
      ref.read(syncProvider.notifier).syncNow();
      ref.read(authProvider.notifier).refreshMe().catchError((_) {});
    });
  }

  @override
  Widget build(BuildContext context) {
    ref.listen(syncProvider.select((s) => s.message), (_, msg) {
      if (msg != null) showInfo(context, msg);
    });
    final me = ref.watch(authProvider).me!;
    final queue = ref.watch(queueProvider).value ?? const [];
    final conflicts = queue.where((q) => q.status != QueueStatus.pending).length;
    if (me.currentRole != 'TECHNICIAN') {
      return Scaffold(
        appBar: AppBar(title: Text(me.current?.orgName ?? tr('FixFlow'))),
        body: StateView(
          icon: Icons.block,
          title: tr('Permission denied'),
          message: tr(
            'This app is for technicians. Your role in {org} is {role}. Use the web app, or switch to an organization where you are a technician.',
            {'org': me.current?.orgName, 'role': me.currentRole},
          ),
          action: tr('Open profile'),
          onAction: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ProfileScreen())),
        ),
      );
    }
    final pages = [const JobsTab(), const InboxScreen(), const QueueScreen(), const ProfileScreen()];
    return Scaffold(
      body: pages[_tab],
      bottomNavigationBar: NavigationBar(
        selectedIndex: _tab,
        onDestinationSelected: (i) => setState(() => _tab = i),
        destinations: [
          NavigationDestination(icon: Icon(Icons.assignment_outlined), label: tr('Jobs')),
          NavigationDestination(icon: Icon(Icons.notifications_outlined), label: tr('Inbox')),
          NavigationDestination(
            icon: Badge(
              isLabelVisible: queue.isNotEmpty,
              label: Text('${queue.length}'),
              backgroundColor: conflicts > 0 ? Colors.red : Colors.orange,
              child: const Icon(Icons.sync),
            ),
            label: tr('Sync'),
          ),
          NavigationDestination(icon: Icon(Icons.person_outline), label: tr('Profile')),
        ],
      ),
    );
  }
}

class JobsTab extends ConsumerWidget {
  const JobsTab({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final jobs = ref.watch(jobsProvider);
    final sync = ref.watch(syncProvider);
    final me = ref.watch(authProvider).me!;
    final rows = jobs.value ?? const [];
    final active = rows.where((r) => r.$1.isActive).toList()
      ..sort(
        (a, b) => (a.$1.assignment?.startAt ?? DateTime(9999)).compareTo(b.$1.assignment?.startAt ?? DateTime(9999)),
      );
    final done = rows.where((r) => !r.$1.isActive).toList()..sort((a, b) => b.$1.number.compareTo(a.$1.number));
    final syncedAt = rows.isEmpty ? null : rows.first.$2;
    final err = sync.error;

    Widget body;
    if (jobs.isLoading || (rows.isEmpty && sync.syncing)) {
      body = const Center(child: CircularProgressIndicator());
    } else if (rows.isEmpty && err != null) {
      body = StateView.error(err, onRetry: () => ref.read(syncProvider.notifier).syncNow());
    } else if (rows.isEmpty) {
      body = StateView(
        icon: Icons.inbox_outlined,
        title: tr('No assigned jobs'),
        message: tr('New assignments from your dispatcher will appear here.'),
        action: tr('Refresh'),
        onAction: () => ref.read(syncProvider.notifier).syncNow(),
      );
    } else {
      body = RefreshIndicator(
        onRefresh: () => ref.read(syncProvider.notifier).syncNow(),
        child: ListView(
          children: [
            if (err != null && !err.isNetwork)
              ListTile(
                tileColor: Theme.of(context).colorScheme.errorContainer,
                leading: Icon(err.status == 403 ? Icons.block : Icons.error_outline),
                title: Text(err.status == 403 ? tr('Permission denied') : tr('Sync failed')),
                subtitle: Text(
                  tr('{msg} ({status} {code}). Showing cached data.', {
                    'msg': err.message,
                    'status': err.status,
                    'code': err.code,
                  }),
                ),
              ),
            if (syncedAt != null)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                child: Text(
                  tr('Last synced {time}', {'time': fmtDateTime(syncedAt, me.timezone)}),
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ),
            _header(context, tr('Active ({n})', {'n': active.length})),
            if (active.isEmpty) ListTile(title: Text(tr('No active jobs right now'))),
            for (final r in active) JobTile(r.$1, timezone: me.timezone),
            if (done.isNotEmpty) _header(context, tr('Recent history ({n})', {'n': done.length})),
            for (final r in done) JobTile(r.$1, timezone: me.timezone),
          ],
        ),
      );
    }
    return Scaffold(
      appBar: AppBar(
        title: Text(tr('My jobs · {org}', {'org': me.current?.orgName ?? ''})),
        actions: [
          sync.syncing
              ? const Padding(
                  padding: EdgeInsets.all(16),
                  child: SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)),
                )
              : IconButton(
                  tooltip: tr('Sync now'),
                  icon: const Icon(Icons.refresh),
                  onPressed: () => ref.read(syncProvider.notifier).syncNow(),
                ),
        ],
      ),
      body: Column(
        children: [
          const OfflineBanner(),
          Expanded(child: body),
        ],
      ),
    );
  }

  Widget _header(BuildContext context, String text) => Padding(
    padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
    child: Text(text, style: Theme.of(context).textTheme.titleSmall),
  );
}

class JobTile extends StatelessWidget {
  const JobTile(this.job, {super.key, required this.timezone});

  final Job job;
  final String timezone;

  @override
  Widget build(BuildContext context) {
    final a = job.assignment;
    final sla = job.sla;
    return Card(
      margin: const EdgeInsets.symmetric(horizontal: 12, vertical: 4),
      child: InkWell(
        onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => JobScreen(job.id))),
        child: Padding(
          padding: const EdgeInsets.all(12),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('#${job.number} ${job.title}', style: Theme.of(context).textTheme.titleSmall),
              const SizedBox(height: 4),
              Text('${job.property} · ${job.address}', maxLines: 1, overflow: TextOverflow.ellipsis),
              if (a != null) Text(fmtWindow(a.startAt, a.endAt, timezone)),
              const SizedBox(height: 6),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: [
                  Pill(humanize(job.status)),
                  Pill(humanize(job.priority), color: priorityColor(job.priority)),
                  Pill('SLA ${humanize(sla.state)}', color: slaColor(sla.state), icon: slaIcon(sla.state)),
                  Pill(job.category, color: Colors.blueGrey),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }
}
