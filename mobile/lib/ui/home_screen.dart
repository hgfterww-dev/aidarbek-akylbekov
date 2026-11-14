import 'package:flutter_riverpod/flutter_riverpod.dart';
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
        appBar: AppBar(title: Text(me.current?.orgName ?? 'FixFlow')),
        body: StateView(
          icon: Icons.block,
          title: 'Permission denied',
          message:
              'This app is for technicians. Your role in ${me.current?.orgName} is '
              '${me.currentRole}. Use the web app, or switch to an organization where you are a technician.',
          action: 'Open profile',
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
          const NavigationDestination(icon: Icon(Icons.assignment_outlined), label: 'Jobs'),
          const NavigationDestination(icon: Icon(Icons.notifications_outlined), label: 'Inbox'),
          NavigationDestination(
            icon: Badge(
              isLabelVisible: queue.isNotEmpty,
              label: Text('${queue.length}'),
              backgroundColor: conflicts > 0 ? Colors.red : Colors.orange,
              child: const Icon(Icons.sync),
            ),
            label: 'Sync',
          ),
          const NavigationDestination(icon: Icon(Icons.person_outline), label: 'Profile'),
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
        title: 'No assigned jobs',
        message: 'New assignments from your dispatcher will appear here.',
        action: 'Refresh',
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
                title: Text(err.status == 403 ? 'Permission denied' : 'Sync failed'),
                subtitle: Text('${err.message} (${err.status} ${err.code}). Showing cached data.'),
              ),
            if (syncedAt != null)
              Padding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
                child: Text(
                  'Last synced ${fmtDateTime(syncedAt, me.timezone)}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ),
            _header(context, 'Active (${active.length})'),
            if (active.isEmpty) const ListTile(title: Text('No active jobs right now')),
            for (final r in active) JobTile(r.$1, timezone: me.timezone),
            if (done.isNotEmpty) _header(context, 'Recent history (${done.length})'),
            for (final r in done) JobTile(r.$1, timezone: me.timezone),
          ],
        ),
      );
    }
    return Scaffold(
      appBar: AppBar(
        title: Text('My jobs · ${me.current?.orgName ?? ''}'),
        actions: [
          sync.syncing
              ? const Padding(
                  padding: EdgeInsets.all(16),
                  child: SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)),
                )
              : IconButton(
                  tooltip: 'Sync now',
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
                  Pill(job.priority, color: priorityColor(job.priority)),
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
