import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/i18n.dart';

import 'package:material_ui/material_ui.dart';

import '../data/api.dart';
import '../domain/models.dart';
import 'job_screen.dart';
import 'providers.dart';
import 'widgets.dart';

class InboxScreen extends ConsumerWidget {
  const InboxScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final data = ref.watch(notificationsProvider);
    final tz = ref.watch(authProvider).me?.timezone ?? 'UTC';
    final unread = (data.value?['unread_count'] as int?) ?? 0;
    return Scaffold(
      appBar: AppBar(
        title: Text(unread > 0 ? tr('Inbox ({n} unread)', {'n': unread}) : tr('Inbox')),
        actions: [
          IconButton(
            tooltip: tr('Mark all as read'),
            icon: const Icon(Icons.done_all),
            onPressed: unread == 0
                ? null
                : () async {
                    try {
                      await ref.read(apiProvider).markAllRead();
                      ref.invalidate(notificationsProvider);
                    } catch (e) {
                      if (context.mounted) showApiError(context, e);
                    }
                  },
          ),
        ],
      ),
      body: Column(
        children: [
          const OfflineBanner(),
          Expanded(
            child: data.when(
              loading: () => const Center(child: CircularProgressIndicator()),
              error: (e, _) => e is ApiException
                  ? StateView.error(e, onRetry: () => ref.invalidate(notificationsProvider))
                  : Center(child: Text('$e')),
              data: (page) {
                final items = (page['items'] as List).cast<Json>();
                if (items.isEmpty) {
                  return StateView(
                    icon: Icons.notifications_none,
                    title: tr('No notifications'),
                    message: tr('New assignments and changes to your jobs appear here.'),
                  );
                }
                return RefreshIndicator(
                  onRefresh: () => ref.refresh(notificationsProvider.future),
                  child: ListView.separated(
                    itemCount: items.length,
                    separatorBuilder: (_, _) => const Divider(height: 1),
                    itemBuilder: (context, i) {
                      final n = items[i];
                      final isUnread = n['read_at'] == null;
                      return ListTile(
                        leading: Icon(
                          isUnread ? Icons.mark_email_unread : Icons.drafts_outlined,
                          color: isUnread ? Theme.of(context).colorScheme.primary : null,
                        ),
                        title: Text(
                          n['title'] as String,
                          style: TextStyle(fontWeight: isUnread ? FontWeight.bold : null),
                        ),
                        subtitle: Text(
                          [
                            if ((n['body'] as String).isNotEmpty) n['body'] as String,
                            fmtDateTime(DateTime.parse(n['created_at'] as String), tz),
                          ].join('\n'),
                        ),
                        onTap: () async {
                          if (isUnread) {
                            try {
                              await ref.read(apiProvider).markRead(n['id'] as String);
                              ref.invalidate(notificationsProvider);
                            } catch (_) {}
                          }
                          final rid = n['request_id'] as String?;
                          if (rid != null && context.mounted) {
                            await Navigator.push(context, MaterialPageRoute(builder: (_) => JobScreen(rid)));
                          }
                        },
                      );
                    },
                  ),
                );
              },
            ),
          ),
        ],
      ),
    );
  }
}
