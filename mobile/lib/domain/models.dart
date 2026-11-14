import 'package:intl/intl.dart';
import 'package:timezone/timezone.dart' as tz;

import 'i18n.dart';

typedef Json = Map<String, dynamic>;

class Membership {
  Membership(Json j)
    : orgId = j['organization_id'] as String,
      orgName = j['organization_name'] as String,
      timezone = j['timezone'] as String,
      role = j['role'] as String;

  final String orgId;
  final String orgName;
  final String timezone;
  final String role;
}

class Me {
  Me(this.raw)
    : userId = (raw['user'] as Json)['id'] as String,
      email = (raw['user'] as Json)['email'] as String,
      fullName = (raw['user'] as Json)['full_name'] as String,
      memberships = (raw['memberships'] as List).map((m) => Membership(m as Json)).toList(),
      currentOrgId = raw['current_organization_id'] as String?,
      currentRole = raw['current_role'] as String?;

  final Json raw;
  final String userId;
  final String email;
  final String fullName;
  final List<Membership> memberships;
  final String? currentOrgId;
  final String? currentRole;

  Membership? get current => memberships.where((m) => m.orgId == currentOrgId).firstOrNull;
  String get timezone => current?.timezone ?? 'UTC';
}

class JobAssignment {
  JobAssignment(Json j)
    : id = j['id'] as String,
      technicianName = j['technician_name'] as String,
      startAt = DateTime.parse(j['start_at'] as String),
      endAt = DateTime.parse(j['end_at'] as String),
      status = j['status'] as String;

  final String id;
  final String technicianName;
  final DateTime startAt;
  final DateTime endAt;
  final String status;
}

class Sla {
  Sla(Json j)
    : state = j['state'] as String,
      dueAt = j['due_at'] == null ? null : DateTime.parse(j['due_at'] as String),
      remainingMinutes = j['remaining_minutes'] as int,
      paused = j['paused'] as bool;

  final String state;
  final DateTime? dueAt;
  final int remainingMinutes;
  final bool paused;
}

class Job {
  Job(this.raw);

  final Json raw;

  String get id => raw['id'] as String;
  int get number => raw['number'] as int;
  String get title => raw['title'] as String;
  String get status => raw['status'] as String;
  String get priority => raw['priority'] as String;
  String get category => (raw['category'] as Json)['name'] as String;
  String get property => (raw['property'] as Json)['name'] as String;
  String get address => raw['address'] as String;
  Sla get sla => Sla(raw['sla'] as Json);
  bool get isDetail => raw.containsKey('allowed_actions');
  String? get description => raw['description'] as String?;
  String? get asset => (raw['asset'] as Json?)?['name'] as String?;
  String? get requester => (raw['requester'] as Json?)?['name'] as String?;
  JobAssignment? get assignment => raw['assignment'] == null ? null : JobAssignment(raw['assignment'] as Json);
  String? get estimateStatus => raw['estimate_status'] as String?;
  int? get estimateTotal => raw['estimate_total'] as int?;
  String get currency => (raw['currency'] as String?) ?? 'KGS';
  List<String> get allowedActions => ((raw['allowed_actions'] as List?) ?? const []).cast<String>();
  DateTime? get preferredStart => _dt(raw['preferred_start_at']);
  DateTime? get preferredEnd => _dt(raw['preferred_end_at']);

  bool get isActive => const {'SCHEDULED', 'ACCEPTED', 'IN_PROGRESS', 'BLOCKED'}.contains(status);
}

DateTime? _dt(Object? v) => v == null ? null : DateTime.parse(v as String);

const actionLabels = {
  'accept': 'Accept',
  'decline': 'Decline',
  'start': 'Start work',
  'block': 'Block',
  'unblock': 'Resume',
  'complete': 'Complete',
};

String money(int tyiyn, [String currency = 'KGS']) =>
    '${NumberFormat.decimalPattern('en').format(tyiyn ~/ 100)}.${(tyiyn % 100).toString().padLeft(2, '0')} $currency';

String humanize(String s) =>
    tr(s.replaceAll('_', ' ').toLowerCase().replaceFirstMapped(RegExp('^.'), (m) => m[0]!.toUpperCase()));

DateTime local(DateTime utc, String zone) {
  try {
    return tz.TZDateTime.from(utc, tz.getLocation(zone));
  } catch (_) {
    return utc.toLocal();
  }
}

String fmtDateTime(DateTime utc, String zone) =>
    DateFormat('EEE d MMM, HH:mm', appLang == 'ru' ? 'ru' : null).format(local(utc, zone));

String fmtTime(DateTime utc, String zone) => DateFormat('HH:mm').format(local(utc, zone));

String fmtWindow(DateTime start, DateTime end, String zone) => '${fmtDateTime(start, zone)} - ${fmtTime(end, zone)}';

String fmtMinutes(int minutes) {
  final m = minutes.abs();
  final text = m >= 60 ? '${m ~/ 60} ${tr('h')} ${m % 60} ${tr('min')}' : '$m ${tr('min')}';
  return minutes < 0 ? '-$text' : text;
}
