import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/i18n.dart';

import 'package:material_ui/material_ui.dart';

import '../data/api.dart';
import 'providers.dart';
import 'settings_screen.dart';
import 'widgets.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  late final _email = TextEditingController(text: ref.read(authProvider).me?.email ?? '');
  final _password = TextEditingController();
  bool _busy = false;
  String? _error;

  Future<void> _submit() async {
    if (_email.text.trim().isEmpty || _password.text.isEmpty) {
      setState(() => _error = tr('Enter email and password'));
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(authProvider.notifier).login(_email.text.trim(), _password.text);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.isNetwork ? e.message : '${e.message} (${e.code})');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final baseUrl = ref.watch(settingsProvider.select((s) => s.baseUrl));
    return Scaffold(
      appBar: AppBar(
        actions: [
          IconButton(
            tooltip: tr('Settings'),
            icon: const Icon(Icons.settings),
            onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const SettingsScreen())),
          ),
        ],
      ),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: AutofillGroup(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const AppLogo(),
                const SizedBox(height: 16),
                Text(
                  tr('FixFlow Technician'),
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700),
                ),
                const SizedBox(height: 4),
                Text(
                  tr('Sign in'),
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodyLarge?.copyWith(color: Theme.of(context).colorScheme.outline),
                ),
                const SizedBox(height: 32),
                TextField(
                  controller: _email,
                  decoration: InputDecoration(labelText: tr('Email'), prefixIcon: const Icon(Icons.mail_outline)),
                  keyboardType: TextInputType.emailAddress,
                  autofillHints: const [AutofillHints.email],
                  textInputAction: TextInputAction.next,
                ),
                const SizedBox(height: 12),
                TextField(
                  controller: _password,
                  decoration: InputDecoration(labelText: tr('Password'), prefixIcon: const Icon(Icons.lock_outline)),
                  obscureText: true,
                  autofillHints: const [AutofillHints.password],
                  onSubmitted: (_) => _submit(),
                ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!, style: TextStyle(color: Theme.of(context).colorScheme.error)),
                ],
                const SizedBox(height: 16),
                FilledButton(
                  onPressed: _busy ? null : _submit,
                  child: _busy
                      ? const SizedBox(height: 20, width: 20, child: CircularProgressIndicator(strokeWidth: 2))
                      : Text(tr('Sign in')),
                ),
                const SizedBox(height: 16),
                Text(
                  tr('Server: {url}', {'url': baseUrl}),
                  textAlign: TextAlign.center,
                  style: Theme.of(context).textTheme.bodySmall,
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}

class OrganizationScreen extends ConsumerStatefulWidget {
  const OrganizationScreen({super.key});

  @override
  ConsumerState<OrganizationScreen> createState() => _OrganizationScreenState();
}

class _OrganizationScreenState extends ConsumerState<OrganizationScreen> {
  String? _busy;

  @override
  Widget build(BuildContext context) {
    final me = ref.watch(authProvider).me!;
    return Scaffold(
      appBar: AppBar(
        title: Text(tr('Choose organization')),
        actions: [TextButton(onPressed: () => ref.read(authProvider.notifier).logout(), child: Text(tr('Sign out')))],
      ),
      body: me.memberships.isEmpty
          ? StateView(
              icon: Icons.domain_disabled,
              title: tr('No active memberships'),
              message: tr('Your account has no active organization membership. Contact your administrator.'),
            )
          : ListView(
              children: [
                Padding(
                  padding: const EdgeInsets.all(16),
                  child: Text(
                    tr('Signed in as {name}. Data is shown only for the organization you choose.', {
                      'name': me.fullName,
                    }),
                  ),
                ),
                for (final m in me.memberships)
                  ListTile(
                    leading: const Icon(Icons.business),
                    title: Text(m.orgName),
                    subtitle: Text('${humanRole(m.role)} · ${m.timezone}'),
                    trailing: _busy == m.orgId ? const CircularProgressIndicator() : const Icon(Icons.chevron_right),
                    onTap: _busy != null
                        ? null
                        : () async {
                            setState(() => _busy = m.orgId);
                            try {
                              await ref.read(authProvider.notifier).selectOrganization(m.orgId);
                            } catch (e) {
                              if (context.mounted) showApiError(context, e);
                            } finally {
                              if (mounted) setState(() => _busy = null);
                            }
                          },
                  ),
              ],
            ),
    );
  }
}

String humanRole(String role) => tr(role[0] + role.substring(1).toLowerCase());

class ExpiredScreen extends ConsumerWidget {
  const ExpiredScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);
    return Scaffold(
      appBar: AppBar(title: Text(tr('Session expired'))),
      body: FutureBuilder(
        future: ref.read(dbProvider).queueCount(),
        builder: (context, snap) => StateView(
          icon: Icons.lock_clock,
          title: tr('Your session has expired'),
          message: [
            auth.message ?? tr('Sign in again to continue.'),
            if ((snap.data ?? 0) > 0)
              tr('{n} queued draft(s) are kept on this device and will be sent after you sign in again.', {
                'n': snap.data,
              }),
          ].join('\n\n'),
          action: tr('Sign in again'),
          onAction: () => ref.read(authProvider.notifier).logout(),
        ),
      ),
    );
  }
}
