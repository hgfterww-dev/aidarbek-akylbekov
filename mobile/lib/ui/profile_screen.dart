import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/i18n.dart';

import 'package:material_ui/material_ui.dart';

import '../data/api.dart';
import '../domain/models.dart';
import 'login_screen.dart';
import 'providers.dart';
import 'settings_screen.dart';
import 'widgets.dart';

const weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

class ProfileScreen extends ConsumerWidget {
  const ProfileScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final me = ref.watch(authProvider).me!;
    final tech = ref.watch(myTechnicianProvider);
    final queue = ref.watch(queueProvider).value ?? const [];
    return Scaffold(
      appBar: AppBar(title: Text(tr('Profile'))),
      body: ListView(
        children: [
          const OfflineBanner(),
          Section(tr('Account'), [
            Field(tr('Name'), me.fullName),
            Field(tr('Email'), me.email),
            Field(tr('Organization'), me.current?.orgName ?? '-'),
            Field(tr('Role'), me.currentRole == null ? '-' : humanRole(me.currentRole!)),
            Field(tr('Time zone'), me.timezone),
          ]),
          Section(tr('My availability'), [
            tech.when(
              loading: () => const LinearProgressIndicator(),
              error: (e, _) =>
                  Text(e is ApiException ? tr('Availability is shown online only: {msg}', {'msg': e.message}) : '$e'),
              data: (t) {
                if (t == null) return Text(tr('No technician profile in this organization'));
                final slots = (t['availability'] as List).cast<Json>();
                final skills = (t['skills'] as List).cast<String>();
                return Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Field(tr('Status'), t['is_active'] == true ? tr('Active') : tr('Inactive')),
                    Field(tr('Skills'), skills.isEmpty ? tr('None') : skills.join(', ')),
                    const SizedBox(height: 4),
                    if (slots.isEmpty) Text(tr('No weekly availability set')),
                    for (final s in slots)
                      Field(
                        tr(weekdays[(s['weekday'] as int) % 7]),
                        '${(s['start_time'] as String).substring(0, 5)} - ${(s['end_time'] as String).substring(0, 5)} (${me.timezone})',
                      ),
                  ],
                );
              },
            ),
          ]),
          if (me.memberships.length > 1)
            ListTile(
              leading: const Icon(Icons.swap_horiz),
              title: Text(tr('Switch organization')),
              subtitle: Text(tr('{n} memberships', {'n': me.memberships.length})),
              onTap: () => _switch(context, ref, me),
            ),
          ListTile(
            leading: const Icon(Icons.settings),
            title: Text(tr('Settings')),
            onTap: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SettingsScreen())),
          ),
          ListTile(
            leading: const Icon(Icons.logout),
            title: Text(tr('Sign out')),
            onTap: () async {
              final ok = await confirm(
                context,
                tr('Sign out?'),
                queue.isEmpty
                    ? tr('Cached jobs will be removed from this device.')
                    : tr(
                        '{n} unsent draft(s) stay on this device and are sent after you sign in again. Cached jobs will be removed.',
                        {'n': queue.length},
                      ),
                tr('Sign out'),
              );
              if (ok) await ref.read(authProvider.notifier).logout();
            },
          ),
        ],
      ),
    );
  }

  Future<void> _switch(BuildContext context, WidgetRef ref, Me me) async {
    final id = await showDialog<String>(
      context: context,
      builder: (c) => SimpleDialog(
        title: Text(tr('Switch organization')),
        children: [
          for (final m in me.memberships)
            SimpleDialogOption(
              onPressed: () => Navigator.pop(c, m.orgId),
              child: Text('${m.orgName} · ${humanRole(m.role)}${m.orgId == me.currentOrgId ? ' (current)' : ''}'),
            ),
        ],
      ),
    );
    if (id == null || id == me.currentOrgId) return;
    try {
      await ref.read(authProvider.notifier).selectOrganization(id);
    } catch (e) {
      if (context.mounted) showApiError(context, e);
    }
  }
}
