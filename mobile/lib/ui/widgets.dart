import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../domain/i18n.dart';

import 'package:material_ui/material_ui.dart';

import '../data/api.dart';
import 'providers.dart';

class StateView extends StatelessWidget {
  const StateView({super.key, required this.icon, required this.title, this.message, this.action, this.onAction});

  final IconData icon;
  final String title;
  final String? message;
  final String? action;
  final VoidCallback? onAction;

  factory StateView.error(ApiException e, {VoidCallback? onRetry, Key? key}) => switch (e.status) {
    null => StateView(
      key: key,
      icon: Icons.cloud_off,
      title: tr('You are offline'),
      message: e.message,
      action: tr('Retry'),
      onAction: onRetry,
    ),
    401 => StateView(key: key, icon: Icons.lock_clock, title: tr('Session expired'), message: e.message),
    403 => StateView(
      key: key,
      icon: Icons.block,
      title: tr('Permission denied'),
      message: '${e.message} (${e.code})',
      action: tr('Retry'),
      onAction: onRetry,
    ),
    _ => StateView(
      key: key,
      icon: Icons.error_outline,
      title: tr('Something went wrong'),
      message: '${e.message} (${e.status} ${e.code})',
      action: tr('Retry'),
      onAction: onRetry,
    ),
  };

  @override
  Widget build(BuildContext context) => Center(
    child: SingleChildScrollView(
      padding: const EdgeInsets.all(32),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          Icon(icon, size: 48, color: Theme.of(context).colorScheme.outline),
          const SizedBox(height: 12),
          Text(title, style: Theme.of(context).textTheme.titleMedium, textAlign: TextAlign.center),
          if (message != null) ...[const SizedBox(height: 8), Text(message!, textAlign: TextAlign.center)],
          if (action != null) ...[
            const SizedBox(height: 16),
            FilledButton.tonal(onPressed: onAction, child: Text(action!)),
          ],
        ],
      ),
    ),
  );
}

class OfflineBanner extends ConsumerWidget {
  const OfflineBanner({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final online = ref.watch(onlineProvider);
    final forced = ref.watch(settingsProvider.select((s) => s.forceOffline));
    if (online) return const SizedBox.shrink();
    return MaterialBanner(
      leading: const Icon(Icons.cloud_off),
      content: Text(
        forced
            ? tr('Simulated offline mode (Settings). Showing cached data; notes are queued.')
            : tr('Offline. Showing cached data; notes are queued and sent when the server is reachable.'),
      ),
      actions: [TextButton(onPressed: () => ref.read(onlineProvider.notifier).check(), child: Text(tr('Check')))],
    );
  }
}

class Pill extends StatelessWidget {
  const Pill(this.text, {super.key, this.color, this.icon});

  final String text;
  final Color? color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    final c = color ?? Theme.of(context).colorScheme.secondary;
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(color: c.withValues(alpha: 0.12), borderRadius: BorderRadius.circular(999)),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[Icon(icon, size: 14, color: c), const SizedBox(width: 4)],
          Text(
            text,
            style: TextStyle(fontSize: 12, color: c, fontWeight: FontWeight.w600),
          ),
        ],
      ),
    );
  }
}

Color slaColor(String state) => switch (state) {
  'OVERDUE' => Colors.red.shade700,
  'AT_RISK' => Colors.orange.shade800,
  _ => Colors.green.shade700,
};

IconData slaIcon(String state) => switch (state) {
  'OVERDUE' => Icons.warning_amber,
  'AT_RISK' => Icons.schedule,
  _ => Icons.check_circle_outline,
};

Color priorityColor(String p) => switch (p) {
  'HIGH' => Colors.red.shade700,
  'LOW' => Colors.blueGrey,
  _ => Colors.indigo,
};

void showApiError(BuildContext context, Object e) {
  final text = e is ApiException ? (e.isNetwork ? e.message : '${e.message} (${e.status} ${e.code})') : '$e';
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(text), backgroundColor: Theme.of(context).colorScheme.error));
}

void showInfo(BuildContext context, String text) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(text)));
}

Future<bool> confirm(BuildContext context, String title, String message, String action) async =>
    await showDialog<bool>(
      context: context,
      builder: (c) => AlertDialog(
        title: Text(title),
        content: Text(message),
        actions: [
          TextButton(onPressed: () => Navigator.pop(c, false), child: Text(tr('Cancel'))),
          FilledButton(onPressed: () => Navigator.pop(c, true), child: Text(action)),
        ],
      ),
    ) ??
    false;

class Section extends StatelessWidget {
  const Section(this.title, this.children, {super.key, this.trailing});

  final String title;
  final List<Widget> children;
  final Widget? trailing;

  @override
  Widget build(BuildContext context) => Card(
    margin: const EdgeInsets.fromLTRB(12, 6, 12, 6),
    child: Padding(
      padding: const EdgeInsets.all(12),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: Text(title, style: Theme.of(context).textTheme.titleSmall)),
              ?trailing,
            ],
          ),
          const SizedBox(height: 8),
          ...children,
        ],
      ),
    ),
  );
}

class Field extends StatelessWidget {
  const Field(this.label, this.value, {super.key});

  final String label;
  final String value;

  @override
  Widget build(BuildContext context) => Padding(
    padding: const EdgeInsets.symmetric(vertical: 3),
    child: Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        SizedBox(
          width: 110,
          child: Text(label, style: TextStyle(color: Theme.of(context).colorScheme.outline)),
        ),
        Expanded(child: Text(value)),
      ],
    ),
  );
}

class AppLogo extends StatelessWidget {
  const AppLogo({super.key, this.size = 72});

  final double size;

  @override
  Widget build(BuildContext context) => Center(
    child: Container(
      width: size,
      height: size,
      decoration: BoxDecoration(
        borderRadius: BorderRadius.circular(size * 0.28),
        gradient: const LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [Color(0xFF6366F1), Color(0xFF4338CA)],
        ),
      ),
      child: CustomPaint(painter: _LogoPainter()),
    ),
  );
}

class _LogoPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size size) {
    final k = size.width * 0.76 / 66;
    final off = size.width * 0.12 - 21 * k;
    Rect r(double x, double y, double w, double h) => Rect.fromLTWH(off + x * k, off + y * k, w * k, h * k);
    final white = Paint()..color = Colors.white;
    for (final b in [r(35, 30, 12, 48), r(35, 30, 35, 12), r(35, 50, 27, 11)]) {
      canvas.drawRRect(RRect.fromRectAndRadius(b, Radius.circular(5 * k)), white);
    }
    canvas.drawCircle(Offset(off + 68 * k, off + 72 * k), 6 * k, Paint()..color = const Color(0xFFFBBF24));
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}
