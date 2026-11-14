import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/i18n.dart';

import 'package:material_ui/material_ui.dart';

import '../data/api.dart';
import 'providers.dart';
import 'widgets.dart';

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});

  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  late final _url = TextEditingController(text: ref.read(settingsProvider).baseUrl);
  String? _status;

  String? _validate(String v) {
    final uri = Uri.tryParse(v);
    if (uri == null || !(uri.scheme == 'http' || uri.scheme == 'https') || uri.host.isEmpty) {
      return tr('Enter a full URL like http://192.168.1.10:8000');
    }
    return null;
  }

  Future<void> _save() async {
    final v = _url.text.trim();
    final err = _validate(v);
    if (err != null) {
      setState(() => _status = err);
      return;
    }
    await ref.read(settingsProvider.notifier).setBaseUrl(v);
    setState(() => _status = tr('Saved. Checking connection...'));
    try {
      await Api(v, null).live();
      setState(() => _status = tr('Saved. Server is reachable.'));
    } on ApiException catch (e) {
      setState(() => _status = tr('Saved, but the server is not reachable: {msg}', {'msg': e.message}));
    }
    await ref.read(onlineProvider.notifier).check();
  }

  @override
  Widget build(BuildContext context) {
    final settings = ref.watch(settingsProvider);
    final signedIn = ref.watch(authProvider.select((s) => s.token != null));
    return Scaffold(
      appBar: AppBar(title: Text(tr('Settings'))),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(tr('API server'), style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          Text(
            tr(
              'Emulator: http://10.0.2.2:8000. Physical phone: http://<your computer LAN IP>:8000 (same Wi-Fi network). The URL is stored only on this device.',
            ),
          ),
          const SizedBox(height: 12),
          TextField(
            controller: _url,
            enabled: !signedIn,
            keyboardType: TextInputType.url,
            decoration: InputDecoration(
              labelText: tr('Base URL'),
              border: const OutlineInputBorder(),
              helperText: signedIn ? tr('Sign out to change the server') : null,
            ),
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              FilledButton(onPressed: signedIn ? null : _save, child: Text(tr('Save'))),
              const SizedBox(width: 8),
              TextButton(
                onPressed: signedIn ? null : () => setState(() => _url.text = defaultBaseUrl),
                child: Text(tr('Reset to emulator default')),
              ),
            ],
          ),
          if (_status != null) Padding(padding: const EdgeInsets.only(top: 8), child: Text(_status!)),
          const Divider(height: 32),
          Text(tr('Language'), style: Theme.of(context).textTheme.titleMedium),
          const SizedBox(height: 8),
          SegmentedButton<String>(
            segments: const [
              ButtonSegment(value: 'en', label: Text('English')),
              ButtonSegment(value: 'ru', label: Text('Русский')),
            ],
            selected: {settings.lang},
            onSelectionChanged: (s) => ref.read(settingsProvider.notifier).setLang(s.first),
          ),
          const Divider(height: 32),
          Text(tr('Development'), style: Theme.of(context).textTheme.titleMedium),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: Text(tr('Simulate offline')),
            subtitle: Text(
              tr(
                'Blocks all network calls from the app to exercise the offline queue without changing device network settings.',
              ),
            ),
            value: settings.forceOffline,
            onChanged: (v) async {
              await ref.read(settingsProvider.notifier).setForceOffline(v);
              if (!v && context.mounted) showInfo(context, tr('Back online, syncing queued work...'));
            },
          ),
        ],
      ),
    );
  }
}
