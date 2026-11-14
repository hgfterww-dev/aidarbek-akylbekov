// GENERATED CODE - DO NOT MODIFY BY HAND

part of 'db.dart';

// ignore_for_file: type=lint
class $KeyValuesTable extends KeyValues with TableInfo<$KeyValuesTable, KeyValue> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $KeyValuesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _keyMeta = const VerificationMeta('key');
  @override
  late final GeneratedColumn<String> key = GeneratedColumn<String>(
    'key',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _valueMeta = const VerificationMeta('value');
  @override
  late final GeneratedColumn<String> value = GeneratedColumn<String>(
    'value',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [key, value];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'key_values';
  @override
  VerificationContext validateIntegrity(Insertable<KeyValue> instance, {bool isInserting = false}) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('key')) {
      context.handle(_keyMeta, key.isAcceptableOrUnknown(data['key']!, _keyMeta));
    } else if (isInserting) {
      context.missing(_keyMeta);
    }
    if (data.containsKey('value')) {
      context.handle(_valueMeta, value.isAcceptableOrUnknown(data['value']!, _valueMeta));
    } else if (isInserting) {
      context.missing(_valueMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {key};
  @override
  KeyValue map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return KeyValue(
      key: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}key'])!,
      value: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}value'])!,
    );
  }

  @override
  $KeyValuesTable createAlias(String alias) {
    return $KeyValuesTable(attachedDatabase, alias);
  }
}

class KeyValue extends DataClass implements Insertable<KeyValue> {
  final String key;
  final String value;
  const KeyValue({required this.key, required this.value});
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['key'] = Variable<String>(key);
    map['value'] = Variable<String>(value);
    return map;
  }

  KeyValuesCompanion toCompanion(bool nullToAbsent) {
    return KeyValuesCompanion(key: Value(key), value: Value(value));
  }

  factory KeyValue.fromJson(Map<String, dynamic> json, {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return KeyValue(key: serializer.fromJson<String>(json['key']), value: serializer.fromJson<String>(json['value']));
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{'key': serializer.toJson<String>(key), 'value': serializer.toJson<String>(value)};
  }

  KeyValue copyWith({String? key, String? value}) => KeyValue(key: key ?? this.key, value: value ?? this.value);
  KeyValue copyWithCompanion(KeyValuesCompanion data) {
    return KeyValue(
      key: data.key.present ? data.key.value : this.key,
      value: data.value.present ? data.value.value : this.value,
    );
  }

  @override
  String toString() {
    return (StringBuffer('KeyValue(')
          ..write('key: $key, ')
          ..write('value: $value')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(key, value);
  @override
  bool operator ==(Object other) =>
      identical(this, other) || (other is KeyValue && other.key == this.key && other.value == this.value);
}

class KeyValuesCompanion extends UpdateCompanion<KeyValue> {
  final Value<String> key;
  final Value<String> value;
  final Value<int> rowid;
  const KeyValuesCompanion({
    this.key = const Value.absent(),
    this.value = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  KeyValuesCompanion.insert({required String key, required String value, this.rowid = const Value.absent()})
    : key = Value(key),
      value = Value(value);
  static Insertable<KeyValue> custom({Expression<String>? key, Expression<String>? value, Expression<int>? rowid}) {
    return RawValuesInsertable({
      if (key != null) 'key': key,
      if (value != null) 'value': value,
      if (rowid != null) 'rowid': rowid,
    });
  }

  KeyValuesCompanion copyWith({Value<String>? key, Value<String>? value, Value<int>? rowid}) {
    return KeyValuesCompanion(key: key ?? this.key, value: value ?? this.value, rowid: rowid ?? this.rowid);
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (key.present) {
      map['key'] = Variable<String>(key.value);
    }
    if (value.present) {
      map['value'] = Variable<String>(value.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('KeyValuesCompanion(')
          ..write('key: $key, ')
          ..write('value: $value, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $CachedJobsTable extends CachedJobs with TableInfo<$CachedJobsTable, CachedJob> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $CachedJobsTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _orgIdMeta = const VerificationMeta('orgId');
  @override
  late final GeneratedColumn<String> orgId = GeneratedColumn<String>(
    'org_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _jsonMeta = const VerificationMeta('json');
  @override
  late final GeneratedColumn<String> json = GeneratedColumn<String>(
    'json',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _extrasMeta = const VerificationMeta('extras');
  @override
  late final GeneratedColumn<String> extras = GeneratedColumn<String>(
    'extras',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _syncedAtMeta = const VerificationMeta('syncedAt');
  @override
  late final GeneratedColumn<DateTime> syncedAt = GeneratedColumn<DateTime>(
    'synced_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [orgId, id, json, extras, syncedAt];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'cached_jobs';
  @override
  VerificationContext validateIntegrity(Insertable<CachedJob> instance, {bool isInserting = false}) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('org_id')) {
      context.handle(_orgIdMeta, orgId.isAcceptableOrUnknown(data['org_id']!, _orgIdMeta));
    } else if (isInserting) {
      context.missing(_orgIdMeta);
    }
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('json')) {
      context.handle(_jsonMeta, json.isAcceptableOrUnknown(data['json']!, _jsonMeta));
    } else if (isInserting) {
      context.missing(_jsonMeta);
    }
    if (data.containsKey('extras')) {
      context.handle(_extrasMeta, extras.isAcceptableOrUnknown(data['extras']!, _extrasMeta));
    }
    if (data.containsKey('synced_at')) {
      context.handle(_syncedAtMeta, syncedAt.isAcceptableOrUnknown(data['synced_at']!, _syncedAtMeta));
    } else if (isInserting) {
      context.missing(_syncedAtMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {orgId, id};
  @override
  CachedJob map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return CachedJob(
      orgId: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}org_id'])!,
      id: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}id'])!,
      json: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}json'])!,
      extras: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}extras']),
      syncedAt: attachedDatabase.typeMapping.read(DriftSqlType.dateTime, data['${effectivePrefix}synced_at'])!,
    );
  }

  @override
  $CachedJobsTable createAlias(String alias) {
    return $CachedJobsTable(attachedDatabase, alias);
  }
}

class CachedJob extends DataClass implements Insertable<CachedJob> {
  final String orgId;
  final String id;
  final String json;
  final String? extras;
  final DateTime syncedAt;
  const CachedJob({required this.orgId, required this.id, required this.json, this.extras, required this.syncedAt});
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['org_id'] = Variable<String>(orgId);
    map['id'] = Variable<String>(id);
    map['json'] = Variable<String>(json);
    if (!nullToAbsent || extras != null) {
      map['extras'] = Variable<String>(extras);
    }
    map['synced_at'] = Variable<DateTime>(syncedAt);
    return map;
  }

  CachedJobsCompanion toCompanion(bool nullToAbsent) {
    return CachedJobsCompanion(
      orgId: Value(orgId),
      id: Value(id),
      json: Value(json),
      extras: extras == null && nullToAbsent ? const Value.absent() : Value(extras),
      syncedAt: Value(syncedAt),
    );
  }

  factory CachedJob.fromJson(Map<String, dynamic> json, {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return CachedJob(
      orgId: serializer.fromJson<String>(json['orgId']),
      id: serializer.fromJson<String>(json['id']),
      json: serializer.fromJson<String>(json['json']),
      extras: serializer.fromJson<String?>(json['extras']),
      syncedAt: serializer.fromJson<DateTime>(json['syncedAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'orgId': serializer.toJson<String>(orgId),
      'id': serializer.toJson<String>(id),
      'json': serializer.toJson<String>(json),
      'extras': serializer.toJson<String?>(extras),
      'syncedAt': serializer.toJson<DateTime>(syncedAt),
    };
  }

  CachedJob copyWith({
    String? orgId,
    String? id,
    String? json,
    Value<String?> extras = const Value.absent(),
    DateTime? syncedAt,
  }) => CachedJob(
    orgId: orgId ?? this.orgId,
    id: id ?? this.id,
    json: json ?? this.json,
    extras: extras.present ? extras.value : this.extras,
    syncedAt: syncedAt ?? this.syncedAt,
  );
  CachedJob copyWithCompanion(CachedJobsCompanion data) {
    return CachedJob(
      orgId: data.orgId.present ? data.orgId.value : this.orgId,
      id: data.id.present ? data.id.value : this.id,
      json: data.json.present ? data.json.value : this.json,
      extras: data.extras.present ? data.extras.value : this.extras,
      syncedAt: data.syncedAt.present ? data.syncedAt.value : this.syncedAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('CachedJob(')
          ..write('orgId: $orgId, ')
          ..write('id: $id, ')
          ..write('json: $json, ')
          ..write('extras: $extras, ')
          ..write('syncedAt: $syncedAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(orgId, id, json, extras, syncedAt);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is CachedJob &&
          other.orgId == this.orgId &&
          other.id == this.id &&
          other.json == this.json &&
          other.extras == this.extras &&
          other.syncedAt == this.syncedAt);
}

class CachedJobsCompanion extends UpdateCompanion<CachedJob> {
  final Value<String> orgId;
  final Value<String> id;
  final Value<String> json;
  final Value<String?> extras;
  final Value<DateTime> syncedAt;
  final Value<int> rowid;
  const CachedJobsCompanion({
    this.orgId = const Value.absent(),
    this.id = const Value.absent(),
    this.json = const Value.absent(),
    this.extras = const Value.absent(),
    this.syncedAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  CachedJobsCompanion.insert({
    required String orgId,
    required String id,
    required String json,
    this.extras = const Value.absent(),
    required DateTime syncedAt,
    this.rowid = const Value.absent(),
  }) : orgId = Value(orgId),
       id = Value(id),
       json = Value(json),
       syncedAt = Value(syncedAt);
  static Insertable<CachedJob> custom({
    Expression<String>? orgId,
    Expression<String>? id,
    Expression<String>? json,
    Expression<String>? extras,
    Expression<DateTime>? syncedAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (orgId != null) 'org_id': orgId,
      if (id != null) 'id': id,
      if (json != null) 'json': json,
      if (extras != null) 'extras': extras,
      if (syncedAt != null) 'synced_at': syncedAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  CachedJobsCompanion copyWith({
    Value<String>? orgId,
    Value<String>? id,
    Value<String>? json,
    Value<String?>? extras,
    Value<DateTime>? syncedAt,
    Value<int>? rowid,
  }) {
    return CachedJobsCompanion(
      orgId: orgId ?? this.orgId,
      id: id ?? this.id,
      json: json ?? this.json,
      extras: extras ?? this.extras,
      syncedAt: syncedAt ?? this.syncedAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (orgId.present) {
      map['org_id'] = Variable<String>(orgId.value);
    }
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (json.present) {
      map['json'] = Variable<String>(json.value);
    }
    if (extras.present) {
      map['extras'] = Variable<String>(extras.value);
    }
    if (syncedAt.present) {
      map['synced_at'] = Variable<DateTime>(syncedAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('CachedJobsCompanion(')
          ..write('orgId: $orgId, ')
          ..write('id: $id, ')
          ..write('json: $json, ')
          ..write('extras: $extras, ')
          ..write('syncedAt: $syncedAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $QueuedNotesTable extends QueuedNotes with TableInfo<$QueuedNotesTable, QueuedNote> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $QueuedNotesTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _orgIdMeta = const VerificationMeta('orgId');
  @override
  late final GeneratedColumn<String> orgId = GeneratedColumn<String>(
    'org_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _userIdMeta = const VerificationMeta('userId');
  @override
  late final GeneratedColumn<String> userId = GeneratedColumn<String>(
    'user_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _requestIdMeta = const VerificationMeta('requestId');
  @override
  late final GeneratedColumn<String> requestId = GeneratedColumn<String>(
    'request_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _requestTitleMeta = const VerificationMeta('requestTitle');
  @override
  late final GeneratedColumn<String> requestTitle = GeneratedColumn<String>(
    'request_title',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _assignmentIdMeta = const VerificationMeta('assignmentId');
  @override
  late final GeneratedColumn<String> assignmentId = GeneratedColumn<String>(
    'assignment_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _bodyMeta = const VerificationMeta('body');
  @override
  late final GeneratedColumn<String> body = GeneratedColumn<String>(
    'body',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _visibilityMeta = const VerificationMeta('visibility');
  @override
  late final GeneratedColumn<String> visibility = GeneratedColumn<String>(
    'visibility',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _createdAtMeta = const VerificationMeta('createdAt');
  @override
  late final GeneratedColumn<DateTime> createdAt = GeneratedColumn<DateTime>(
    'created_at',
    aliasedName,
    false,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _statusMeta = const VerificationMeta('status');
  @override
  late final GeneratedColumn<String> status = GeneratedColumn<String>(
    'status',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _errorCodeMeta = const VerificationMeta('errorCode');
  @override
  late final GeneratedColumn<String> errorCode = GeneratedColumn<String>(
    'error_code',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _errorMessageMeta = const VerificationMeta('errorMessage');
  @override
  late final GeneratedColumn<String> errorMessage = GeneratedColumn<String>(
    'error_message',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _attemptsMeta = const VerificationMeta('attempts');
  @override
  late final GeneratedColumn<int> attempts = GeneratedColumn<int>(
    'attempts',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: false,
    defaultValue: const Constant(0),
  );
  static const VerificationMeta _lastAttemptAtMeta = const VerificationMeta('lastAttemptAt');
  @override
  late final GeneratedColumn<DateTime> lastAttemptAt = GeneratedColumn<DateTime>(
    'last_attempt_at',
    aliasedName,
    true,
    type: DriftSqlType.dateTime,
    requiredDuringInsert: false,
  );
  @override
  List<GeneratedColumn> get $columns => [
    id,
    orgId,
    userId,
    requestId,
    requestTitle,
    assignmentId,
    body,
    visibility,
    createdAt,
    status,
    errorCode,
    errorMessage,
    attempts,
    lastAttemptAt,
  ];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'queued_notes';
  @override
  VerificationContext validateIntegrity(Insertable<QueuedNote> instance, {bool isInserting = false}) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('org_id')) {
      context.handle(_orgIdMeta, orgId.isAcceptableOrUnknown(data['org_id']!, _orgIdMeta));
    } else if (isInserting) {
      context.missing(_orgIdMeta);
    }
    if (data.containsKey('user_id')) {
      context.handle(_userIdMeta, userId.isAcceptableOrUnknown(data['user_id']!, _userIdMeta));
    } else if (isInserting) {
      context.missing(_userIdMeta);
    }
    if (data.containsKey('request_id')) {
      context.handle(_requestIdMeta, requestId.isAcceptableOrUnknown(data['request_id']!, _requestIdMeta));
    } else if (isInserting) {
      context.missing(_requestIdMeta);
    }
    if (data.containsKey('request_title')) {
      context.handle(_requestTitleMeta, requestTitle.isAcceptableOrUnknown(data['request_title']!, _requestTitleMeta));
    } else if (isInserting) {
      context.missing(_requestTitleMeta);
    }
    if (data.containsKey('assignment_id')) {
      context.handle(_assignmentIdMeta, assignmentId.isAcceptableOrUnknown(data['assignment_id']!, _assignmentIdMeta));
    } else if (isInserting) {
      context.missing(_assignmentIdMeta);
    }
    if (data.containsKey('body')) {
      context.handle(_bodyMeta, body.isAcceptableOrUnknown(data['body']!, _bodyMeta));
    } else if (isInserting) {
      context.missing(_bodyMeta);
    }
    if (data.containsKey('visibility')) {
      context.handle(_visibilityMeta, visibility.isAcceptableOrUnknown(data['visibility']!, _visibilityMeta));
    } else if (isInserting) {
      context.missing(_visibilityMeta);
    }
    if (data.containsKey('created_at')) {
      context.handle(_createdAtMeta, createdAt.isAcceptableOrUnknown(data['created_at']!, _createdAtMeta));
    } else if (isInserting) {
      context.missing(_createdAtMeta);
    }
    if (data.containsKey('status')) {
      context.handle(_statusMeta, status.isAcceptableOrUnknown(data['status']!, _statusMeta));
    } else if (isInserting) {
      context.missing(_statusMeta);
    }
    if (data.containsKey('error_code')) {
      context.handle(_errorCodeMeta, errorCode.isAcceptableOrUnknown(data['error_code']!, _errorCodeMeta));
    }
    if (data.containsKey('error_message')) {
      context.handle(_errorMessageMeta, errorMessage.isAcceptableOrUnknown(data['error_message']!, _errorMessageMeta));
    }
    if (data.containsKey('attempts')) {
      context.handle(_attemptsMeta, attempts.isAcceptableOrUnknown(data['attempts']!, _attemptsMeta));
    }
    if (data.containsKey('last_attempt_at')) {
      context.handle(
        _lastAttemptAtMeta,
        lastAttemptAt.isAcceptableOrUnknown(data['last_attempt_at']!, _lastAttemptAtMeta),
      );
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  QueuedNote map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return QueuedNote(
      id: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}id'])!,
      orgId: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}org_id'])!,
      userId: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}user_id'])!,
      requestId: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}request_id'])!,
      requestTitle: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}request_title'])!,
      assignmentId: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}assignment_id'])!,
      body: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}body'])!,
      visibility: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}visibility'])!,
      createdAt: attachedDatabase.typeMapping.read(DriftSqlType.dateTime, data['${effectivePrefix}created_at'])!,
      status: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}status'])!,
      errorCode: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}error_code']),
      errorMessage: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}error_message']),
      attempts: attachedDatabase.typeMapping.read(DriftSqlType.int, data['${effectivePrefix}attempts'])!,
      lastAttemptAt: attachedDatabase.typeMapping.read(
        DriftSqlType.dateTime,
        data['${effectivePrefix}last_attempt_at'],
      ),
    );
  }

  @override
  $QueuedNotesTable createAlias(String alias) {
    return $QueuedNotesTable(attachedDatabase, alias);
  }
}

class QueuedNote extends DataClass implements Insertable<QueuedNote> {
  final String id;
  final String orgId;
  final String userId;
  final String requestId;
  final String requestTitle;
  final String assignmentId;
  final String body;
  final String visibility;
  final DateTime createdAt;
  final String status;
  final String? errorCode;
  final String? errorMessage;
  final int attempts;
  final DateTime? lastAttemptAt;
  const QueuedNote({
    required this.id,
    required this.orgId,
    required this.userId,
    required this.requestId,
    required this.requestTitle,
    required this.assignmentId,
    required this.body,
    required this.visibility,
    required this.createdAt,
    required this.status,
    this.errorCode,
    this.errorMessage,
    required this.attempts,
    this.lastAttemptAt,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['org_id'] = Variable<String>(orgId);
    map['user_id'] = Variable<String>(userId);
    map['request_id'] = Variable<String>(requestId);
    map['request_title'] = Variable<String>(requestTitle);
    map['assignment_id'] = Variable<String>(assignmentId);
    map['body'] = Variable<String>(body);
    map['visibility'] = Variable<String>(visibility);
    map['created_at'] = Variable<DateTime>(createdAt);
    map['status'] = Variable<String>(status);
    if (!nullToAbsent || errorCode != null) {
      map['error_code'] = Variable<String>(errorCode);
    }
    if (!nullToAbsent || errorMessage != null) {
      map['error_message'] = Variable<String>(errorMessage);
    }
    map['attempts'] = Variable<int>(attempts);
    if (!nullToAbsent || lastAttemptAt != null) {
      map['last_attempt_at'] = Variable<DateTime>(lastAttemptAt);
    }
    return map;
  }

  QueuedNotesCompanion toCompanion(bool nullToAbsent) {
    return QueuedNotesCompanion(
      id: Value(id),
      orgId: Value(orgId),
      userId: Value(userId),
      requestId: Value(requestId),
      requestTitle: Value(requestTitle),
      assignmentId: Value(assignmentId),
      body: Value(body),
      visibility: Value(visibility),
      createdAt: Value(createdAt),
      status: Value(status),
      errorCode: errorCode == null && nullToAbsent ? const Value.absent() : Value(errorCode),
      errorMessage: errorMessage == null && nullToAbsent ? const Value.absent() : Value(errorMessage),
      attempts: Value(attempts),
      lastAttemptAt: lastAttemptAt == null && nullToAbsent ? const Value.absent() : Value(lastAttemptAt),
    );
  }

  factory QueuedNote.fromJson(Map<String, dynamic> json, {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return QueuedNote(
      id: serializer.fromJson<String>(json['id']),
      orgId: serializer.fromJson<String>(json['orgId']),
      userId: serializer.fromJson<String>(json['userId']),
      requestId: serializer.fromJson<String>(json['requestId']),
      requestTitle: serializer.fromJson<String>(json['requestTitle']),
      assignmentId: serializer.fromJson<String>(json['assignmentId']),
      body: serializer.fromJson<String>(json['body']),
      visibility: serializer.fromJson<String>(json['visibility']),
      createdAt: serializer.fromJson<DateTime>(json['createdAt']),
      status: serializer.fromJson<String>(json['status']),
      errorCode: serializer.fromJson<String?>(json['errorCode']),
      errorMessage: serializer.fromJson<String?>(json['errorMessage']),
      attempts: serializer.fromJson<int>(json['attempts']),
      lastAttemptAt: serializer.fromJson<DateTime?>(json['lastAttemptAt']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'orgId': serializer.toJson<String>(orgId),
      'userId': serializer.toJson<String>(userId),
      'requestId': serializer.toJson<String>(requestId),
      'requestTitle': serializer.toJson<String>(requestTitle),
      'assignmentId': serializer.toJson<String>(assignmentId),
      'body': serializer.toJson<String>(body),
      'visibility': serializer.toJson<String>(visibility),
      'createdAt': serializer.toJson<DateTime>(createdAt),
      'status': serializer.toJson<String>(status),
      'errorCode': serializer.toJson<String?>(errorCode),
      'errorMessage': serializer.toJson<String?>(errorMessage),
      'attempts': serializer.toJson<int>(attempts),
      'lastAttemptAt': serializer.toJson<DateTime?>(lastAttemptAt),
    };
  }

  QueuedNote copyWith({
    String? id,
    String? orgId,
    String? userId,
    String? requestId,
    String? requestTitle,
    String? assignmentId,
    String? body,
    String? visibility,
    DateTime? createdAt,
    String? status,
    Value<String?> errorCode = const Value.absent(),
    Value<String?> errorMessage = const Value.absent(),
    int? attempts,
    Value<DateTime?> lastAttemptAt = const Value.absent(),
  }) => QueuedNote(
    id: id ?? this.id,
    orgId: orgId ?? this.orgId,
    userId: userId ?? this.userId,
    requestId: requestId ?? this.requestId,
    requestTitle: requestTitle ?? this.requestTitle,
    assignmentId: assignmentId ?? this.assignmentId,
    body: body ?? this.body,
    visibility: visibility ?? this.visibility,
    createdAt: createdAt ?? this.createdAt,
    status: status ?? this.status,
    errorCode: errorCode.present ? errorCode.value : this.errorCode,
    errorMessage: errorMessage.present ? errorMessage.value : this.errorMessage,
    attempts: attempts ?? this.attempts,
    lastAttemptAt: lastAttemptAt.present ? lastAttemptAt.value : this.lastAttemptAt,
  );
  QueuedNote copyWithCompanion(QueuedNotesCompanion data) {
    return QueuedNote(
      id: data.id.present ? data.id.value : this.id,
      orgId: data.orgId.present ? data.orgId.value : this.orgId,
      userId: data.userId.present ? data.userId.value : this.userId,
      requestId: data.requestId.present ? data.requestId.value : this.requestId,
      requestTitle: data.requestTitle.present ? data.requestTitle.value : this.requestTitle,
      assignmentId: data.assignmentId.present ? data.assignmentId.value : this.assignmentId,
      body: data.body.present ? data.body.value : this.body,
      visibility: data.visibility.present ? data.visibility.value : this.visibility,
      createdAt: data.createdAt.present ? data.createdAt.value : this.createdAt,
      status: data.status.present ? data.status.value : this.status,
      errorCode: data.errorCode.present ? data.errorCode.value : this.errorCode,
      errorMessage: data.errorMessage.present ? data.errorMessage.value : this.errorMessage,
      attempts: data.attempts.present ? data.attempts.value : this.attempts,
      lastAttemptAt: data.lastAttemptAt.present ? data.lastAttemptAt.value : this.lastAttemptAt,
    );
  }

  @override
  String toString() {
    return (StringBuffer('QueuedNote(')
          ..write('id: $id, ')
          ..write('orgId: $orgId, ')
          ..write('userId: $userId, ')
          ..write('requestId: $requestId, ')
          ..write('requestTitle: $requestTitle, ')
          ..write('assignmentId: $assignmentId, ')
          ..write('body: $body, ')
          ..write('visibility: $visibility, ')
          ..write('createdAt: $createdAt, ')
          ..write('status: $status, ')
          ..write('errorCode: $errorCode, ')
          ..write('errorMessage: $errorMessage, ')
          ..write('attempts: $attempts, ')
          ..write('lastAttemptAt: $lastAttemptAt')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(
    id,
    orgId,
    userId,
    requestId,
    requestTitle,
    assignmentId,
    body,
    visibility,
    createdAt,
    status,
    errorCode,
    errorMessage,
    attempts,
    lastAttemptAt,
  );
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is QueuedNote &&
          other.id == this.id &&
          other.orgId == this.orgId &&
          other.userId == this.userId &&
          other.requestId == this.requestId &&
          other.requestTitle == this.requestTitle &&
          other.assignmentId == this.assignmentId &&
          other.body == this.body &&
          other.visibility == this.visibility &&
          other.createdAt == this.createdAt &&
          other.status == this.status &&
          other.errorCode == this.errorCode &&
          other.errorMessage == this.errorMessage &&
          other.attempts == this.attempts &&
          other.lastAttemptAt == this.lastAttemptAt);
}

class QueuedNotesCompanion extends UpdateCompanion<QueuedNote> {
  final Value<String> id;
  final Value<String> orgId;
  final Value<String> userId;
  final Value<String> requestId;
  final Value<String> requestTitle;
  final Value<String> assignmentId;
  final Value<String> body;
  final Value<String> visibility;
  final Value<DateTime> createdAt;
  final Value<String> status;
  final Value<String?> errorCode;
  final Value<String?> errorMessage;
  final Value<int> attempts;
  final Value<DateTime?> lastAttemptAt;
  final Value<int> rowid;
  const QueuedNotesCompanion({
    this.id = const Value.absent(),
    this.orgId = const Value.absent(),
    this.userId = const Value.absent(),
    this.requestId = const Value.absent(),
    this.requestTitle = const Value.absent(),
    this.assignmentId = const Value.absent(),
    this.body = const Value.absent(),
    this.visibility = const Value.absent(),
    this.createdAt = const Value.absent(),
    this.status = const Value.absent(),
    this.errorCode = const Value.absent(),
    this.errorMessage = const Value.absent(),
    this.attempts = const Value.absent(),
    this.lastAttemptAt = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  QueuedNotesCompanion.insert({
    required String id,
    required String orgId,
    required String userId,
    required String requestId,
    required String requestTitle,
    required String assignmentId,
    required String body,
    required String visibility,
    required DateTime createdAt,
    required String status,
    this.errorCode = const Value.absent(),
    this.errorMessage = const Value.absent(),
    this.attempts = const Value.absent(),
    this.lastAttemptAt = const Value.absent(),
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       orgId = Value(orgId),
       userId = Value(userId),
       requestId = Value(requestId),
       requestTitle = Value(requestTitle),
       assignmentId = Value(assignmentId),
       body = Value(body),
       visibility = Value(visibility),
       createdAt = Value(createdAt),
       status = Value(status);
  static Insertable<QueuedNote> custom({
    Expression<String>? id,
    Expression<String>? orgId,
    Expression<String>? userId,
    Expression<String>? requestId,
    Expression<String>? requestTitle,
    Expression<String>? assignmentId,
    Expression<String>? body,
    Expression<String>? visibility,
    Expression<DateTime>? createdAt,
    Expression<String>? status,
    Expression<String>? errorCode,
    Expression<String>? errorMessage,
    Expression<int>? attempts,
    Expression<DateTime>? lastAttemptAt,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (orgId != null) 'org_id': orgId,
      if (userId != null) 'user_id': userId,
      if (requestId != null) 'request_id': requestId,
      if (requestTitle != null) 'request_title': requestTitle,
      if (assignmentId != null) 'assignment_id': assignmentId,
      if (body != null) 'body': body,
      if (visibility != null) 'visibility': visibility,
      if (createdAt != null) 'created_at': createdAt,
      if (status != null) 'status': status,
      if (errorCode != null) 'error_code': errorCode,
      if (errorMessage != null) 'error_message': errorMessage,
      if (attempts != null) 'attempts': attempts,
      if (lastAttemptAt != null) 'last_attempt_at': lastAttemptAt,
      if (rowid != null) 'rowid': rowid,
    });
  }

  QueuedNotesCompanion copyWith({
    Value<String>? id,
    Value<String>? orgId,
    Value<String>? userId,
    Value<String>? requestId,
    Value<String>? requestTitle,
    Value<String>? assignmentId,
    Value<String>? body,
    Value<String>? visibility,
    Value<DateTime>? createdAt,
    Value<String>? status,
    Value<String?>? errorCode,
    Value<String?>? errorMessage,
    Value<int>? attempts,
    Value<DateTime?>? lastAttemptAt,
    Value<int>? rowid,
  }) {
    return QueuedNotesCompanion(
      id: id ?? this.id,
      orgId: orgId ?? this.orgId,
      userId: userId ?? this.userId,
      requestId: requestId ?? this.requestId,
      requestTitle: requestTitle ?? this.requestTitle,
      assignmentId: assignmentId ?? this.assignmentId,
      body: body ?? this.body,
      visibility: visibility ?? this.visibility,
      createdAt: createdAt ?? this.createdAt,
      status: status ?? this.status,
      errorCode: errorCode ?? this.errorCode,
      errorMessage: errorMessage ?? this.errorMessage,
      attempts: attempts ?? this.attempts,
      lastAttemptAt: lastAttemptAt ?? this.lastAttemptAt,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (orgId.present) {
      map['org_id'] = Variable<String>(orgId.value);
    }
    if (userId.present) {
      map['user_id'] = Variable<String>(userId.value);
    }
    if (requestId.present) {
      map['request_id'] = Variable<String>(requestId.value);
    }
    if (requestTitle.present) {
      map['request_title'] = Variable<String>(requestTitle.value);
    }
    if (assignmentId.present) {
      map['assignment_id'] = Variable<String>(assignmentId.value);
    }
    if (body.present) {
      map['body'] = Variable<String>(body.value);
    }
    if (visibility.present) {
      map['visibility'] = Variable<String>(visibility.value);
    }
    if (createdAt.present) {
      map['created_at'] = Variable<DateTime>(createdAt.value);
    }
    if (status.present) {
      map['status'] = Variable<String>(status.value);
    }
    if (errorCode.present) {
      map['error_code'] = Variable<String>(errorCode.value);
    }
    if (errorMessage.present) {
      map['error_message'] = Variable<String>(errorMessage.value);
    }
    if (attempts.present) {
      map['attempts'] = Variable<int>(attempts.value);
    }
    if (lastAttemptAt.present) {
      map['last_attempt_at'] = Variable<DateTime>(lastAttemptAt.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('QueuedNotesCompanion(')
          ..write('id: $id, ')
          ..write('orgId: $orgId, ')
          ..write('userId: $userId, ')
          ..write('requestId: $requestId, ')
          ..write('requestTitle: $requestTitle, ')
          ..write('assignmentId: $assignmentId, ')
          ..write('body: $body, ')
          ..write('visibility: $visibility, ')
          ..write('createdAt: $createdAt, ')
          ..write('status: $status, ')
          ..write('errorCode: $errorCode, ')
          ..write('errorMessage: $errorMessage, ')
          ..write('attempts: $attempts, ')
          ..write('lastAttemptAt: $lastAttemptAt, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

class $QueuedPhotosTable extends QueuedPhotos with TableInfo<$QueuedPhotosTable, QueuedPhoto> {
  @override
  final GeneratedDatabase attachedDatabase;
  final String? _alias;
  $QueuedPhotosTable(this.attachedDatabase, [this._alias]);
  static const VerificationMeta _idMeta = const VerificationMeta('id');
  @override
  late final GeneratedColumn<String> id = GeneratedColumn<String>(
    'id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _noteIdMeta = const VerificationMeta('noteId');
  @override
  late final GeneratedColumn<String> noteId = GeneratedColumn<String>(
    'note_id',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _pathMeta = const VerificationMeta('path');
  @override
  late final GeneratedColumn<String> path = GeneratedColumn<String>(
    'path',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _nameMeta = const VerificationMeta('name');
  @override
  late final GeneratedColumn<String> name = GeneratedColumn<String>(
    'name',
    aliasedName,
    false,
    type: DriftSqlType.string,
    requiredDuringInsert: true,
  );
  static const VerificationMeta _fileIdMeta = const VerificationMeta('fileId');
  @override
  late final GeneratedColumn<String> fileId = GeneratedColumn<String>(
    'file_id',
    aliasedName,
    true,
    type: DriftSqlType.string,
    requiredDuringInsert: false,
  );
  static const VerificationMeta _positionMeta = const VerificationMeta('position');
  @override
  late final GeneratedColumn<int> position = GeneratedColumn<int>(
    'position',
    aliasedName,
    false,
    type: DriftSqlType.int,
    requiredDuringInsert: true,
  );
  @override
  List<GeneratedColumn> get $columns => [id, noteId, path, name, fileId, position];
  @override
  String get aliasedName => _alias ?? actualTableName;
  @override
  String get actualTableName => $name;
  static const String $name = 'queued_photos';
  @override
  VerificationContext validateIntegrity(Insertable<QueuedPhoto> instance, {bool isInserting = false}) {
    final context = VerificationContext();
    final data = instance.toColumns(true);
    if (data.containsKey('id')) {
      context.handle(_idMeta, id.isAcceptableOrUnknown(data['id']!, _idMeta));
    } else if (isInserting) {
      context.missing(_idMeta);
    }
    if (data.containsKey('note_id')) {
      context.handle(_noteIdMeta, noteId.isAcceptableOrUnknown(data['note_id']!, _noteIdMeta));
    } else if (isInserting) {
      context.missing(_noteIdMeta);
    }
    if (data.containsKey('path')) {
      context.handle(_pathMeta, path.isAcceptableOrUnknown(data['path']!, _pathMeta));
    } else if (isInserting) {
      context.missing(_pathMeta);
    }
    if (data.containsKey('name')) {
      context.handle(_nameMeta, name.isAcceptableOrUnknown(data['name']!, _nameMeta));
    } else if (isInserting) {
      context.missing(_nameMeta);
    }
    if (data.containsKey('file_id')) {
      context.handle(_fileIdMeta, fileId.isAcceptableOrUnknown(data['file_id']!, _fileIdMeta));
    }
    if (data.containsKey('position')) {
      context.handle(_positionMeta, position.isAcceptableOrUnknown(data['position']!, _positionMeta));
    } else if (isInserting) {
      context.missing(_positionMeta);
    }
    return context;
  }

  @override
  Set<GeneratedColumn> get $primaryKey => {id};
  @override
  QueuedPhoto map(Map<String, dynamic> data, {String? tablePrefix}) {
    final effectivePrefix = tablePrefix != null ? '$tablePrefix.' : '';
    return QueuedPhoto(
      id: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}id'])!,
      noteId: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}note_id'])!,
      path: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}path'])!,
      name: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}name'])!,
      fileId: attachedDatabase.typeMapping.read(DriftSqlType.string, data['${effectivePrefix}file_id']),
      position: attachedDatabase.typeMapping.read(DriftSqlType.int, data['${effectivePrefix}position'])!,
    );
  }

  @override
  $QueuedPhotosTable createAlias(String alias) {
    return $QueuedPhotosTable(attachedDatabase, alias);
  }
}

class QueuedPhoto extends DataClass implements Insertable<QueuedPhoto> {
  final String id;
  final String noteId;
  final String path;
  final String name;
  final String? fileId;
  final int position;
  const QueuedPhoto({
    required this.id,
    required this.noteId,
    required this.path,
    required this.name,
    this.fileId,
    required this.position,
  });
  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    map['id'] = Variable<String>(id);
    map['note_id'] = Variable<String>(noteId);
    map['path'] = Variable<String>(path);
    map['name'] = Variable<String>(name);
    if (!nullToAbsent || fileId != null) {
      map['file_id'] = Variable<String>(fileId);
    }
    map['position'] = Variable<int>(position);
    return map;
  }

  QueuedPhotosCompanion toCompanion(bool nullToAbsent) {
    return QueuedPhotosCompanion(
      id: Value(id),
      noteId: Value(noteId),
      path: Value(path),
      name: Value(name),
      fileId: fileId == null && nullToAbsent ? const Value.absent() : Value(fileId),
      position: Value(position),
    );
  }

  factory QueuedPhoto.fromJson(Map<String, dynamic> json, {ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return QueuedPhoto(
      id: serializer.fromJson<String>(json['id']),
      noteId: serializer.fromJson<String>(json['noteId']),
      path: serializer.fromJson<String>(json['path']),
      name: serializer.fromJson<String>(json['name']),
      fileId: serializer.fromJson<String?>(json['fileId']),
      position: serializer.fromJson<int>(json['position']),
    );
  }
  @override
  Map<String, dynamic> toJson({ValueSerializer? serializer}) {
    serializer ??= driftRuntimeOptions.defaultSerializer;
    return <String, dynamic>{
      'id': serializer.toJson<String>(id),
      'noteId': serializer.toJson<String>(noteId),
      'path': serializer.toJson<String>(path),
      'name': serializer.toJson<String>(name),
      'fileId': serializer.toJson<String?>(fileId),
      'position': serializer.toJson<int>(position),
    };
  }

  QueuedPhoto copyWith({
    String? id,
    String? noteId,
    String? path,
    String? name,
    Value<String?> fileId = const Value.absent(),
    int? position,
  }) => QueuedPhoto(
    id: id ?? this.id,
    noteId: noteId ?? this.noteId,
    path: path ?? this.path,
    name: name ?? this.name,
    fileId: fileId.present ? fileId.value : this.fileId,
    position: position ?? this.position,
  );
  QueuedPhoto copyWithCompanion(QueuedPhotosCompanion data) {
    return QueuedPhoto(
      id: data.id.present ? data.id.value : this.id,
      noteId: data.noteId.present ? data.noteId.value : this.noteId,
      path: data.path.present ? data.path.value : this.path,
      name: data.name.present ? data.name.value : this.name,
      fileId: data.fileId.present ? data.fileId.value : this.fileId,
      position: data.position.present ? data.position.value : this.position,
    );
  }

  @override
  String toString() {
    return (StringBuffer('QueuedPhoto(')
          ..write('id: $id, ')
          ..write('noteId: $noteId, ')
          ..write('path: $path, ')
          ..write('name: $name, ')
          ..write('fileId: $fileId, ')
          ..write('position: $position')
          ..write(')'))
        .toString();
  }

  @override
  int get hashCode => Object.hash(id, noteId, path, name, fileId, position);
  @override
  bool operator ==(Object other) =>
      identical(this, other) ||
      (other is QueuedPhoto &&
          other.id == this.id &&
          other.noteId == this.noteId &&
          other.path == this.path &&
          other.name == this.name &&
          other.fileId == this.fileId &&
          other.position == this.position);
}

class QueuedPhotosCompanion extends UpdateCompanion<QueuedPhoto> {
  final Value<String> id;
  final Value<String> noteId;
  final Value<String> path;
  final Value<String> name;
  final Value<String?> fileId;
  final Value<int> position;
  final Value<int> rowid;
  const QueuedPhotosCompanion({
    this.id = const Value.absent(),
    this.noteId = const Value.absent(),
    this.path = const Value.absent(),
    this.name = const Value.absent(),
    this.fileId = const Value.absent(),
    this.position = const Value.absent(),
    this.rowid = const Value.absent(),
  });
  QueuedPhotosCompanion.insert({
    required String id,
    required String noteId,
    required String path,
    required String name,
    this.fileId = const Value.absent(),
    required int position,
    this.rowid = const Value.absent(),
  }) : id = Value(id),
       noteId = Value(noteId),
       path = Value(path),
       name = Value(name),
       position = Value(position);
  static Insertable<QueuedPhoto> custom({
    Expression<String>? id,
    Expression<String>? noteId,
    Expression<String>? path,
    Expression<String>? name,
    Expression<String>? fileId,
    Expression<int>? position,
    Expression<int>? rowid,
  }) {
    return RawValuesInsertable({
      if (id != null) 'id': id,
      if (noteId != null) 'note_id': noteId,
      if (path != null) 'path': path,
      if (name != null) 'name': name,
      if (fileId != null) 'file_id': fileId,
      if (position != null) 'position': position,
      if (rowid != null) 'rowid': rowid,
    });
  }

  QueuedPhotosCompanion copyWith({
    Value<String>? id,
    Value<String>? noteId,
    Value<String>? path,
    Value<String>? name,
    Value<String?>? fileId,
    Value<int>? position,
    Value<int>? rowid,
  }) {
    return QueuedPhotosCompanion(
      id: id ?? this.id,
      noteId: noteId ?? this.noteId,
      path: path ?? this.path,
      name: name ?? this.name,
      fileId: fileId ?? this.fileId,
      position: position ?? this.position,
      rowid: rowid ?? this.rowid,
    );
  }

  @override
  Map<String, Expression> toColumns(bool nullToAbsent) {
    final map = <String, Expression>{};
    if (id.present) {
      map['id'] = Variable<String>(id.value);
    }
    if (noteId.present) {
      map['note_id'] = Variable<String>(noteId.value);
    }
    if (path.present) {
      map['path'] = Variable<String>(path.value);
    }
    if (name.present) {
      map['name'] = Variable<String>(name.value);
    }
    if (fileId.present) {
      map['file_id'] = Variable<String>(fileId.value);
    }
    if (position.present) {
      map['position'] = Variable<int>(position.value);
    }
    if (rowid.present) {
      map['rowid'] = Variable<int>(rowid.value);
    }
    return map;
  }

  @override
  String toString() {
    return (StringBuffer('QueuedPhotosCompanion(')
          ..write('id: $id, ')
          ..write('noteId: $noteId, ')
          ..write('path: $path, ')
          ..write('name: $name, ')
          ..write('fileId: $fileId, ')
          ..write('position: $position, ')
          ..write('rowid: $rowid')
          ..write(')'))
        .toString();
  }
}

abstract class _$AppDb extends GeneratedDatabase {
  _$AppDb(QueryExecutor e) : super(e);
  $AppDbManager get managers => $AppDbManager(this);
  late final $KeyValuesTable keyValues = $KeyValuesTable(this);
  late final $CachedJobsTable cachedJobs = $CachedJobsTable(this);
  late final $QueuedNotesTable queuedNotes = $QueuedNotesTable(this);
  late final $QueuedPhotosTable queuedPhotos = $QueuedPhotosTable(this);
  @override
  Iterable<TableInfo<Table, Object?>> get allTables => allSchemaEntities.whereType<TableInfo<Table, Object?>>();
  @override
  List<DatabaseSchemaEntity> get allSchemaEntities => [keyValues, cachedJobs, queuedNotes, queuedPhotos];
}

typedef $$KeyValuesTableCreateCompanionBuilder = KeyValuesCompanion Function({
  required String key,
  required String value,
  Value<int> rowid,
});
typedef $$KeyValuesTableUpdateCompanionBuilder = KeyValuesCompanion Function({
  Value<String> key,
  Value<String> value,
  Value<int> rowid,
});

class $$KeyValuesTableFilterComposer extends Composer<_$AppDb, $KeyValuesTable> {
  $$KeyValuesTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get key => $composableBuilder(column: $table.key, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get value =>
      $composableBuilder(column: $table.value, builder: (column) => ColumnFilters(column));
}

class $$KeyValuesTableOrderingComposer extends Composer<_$AppDb, $KeyValuesTable> {
  $$KeyValuesTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get key =>
      $composableBuilder(column: $table.key, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get value =>
      $composableBuilder(column: $table.value, builder: (column) => ColumnOrderings(column));
}

class $$KeyValuesTableAnnotationComposer extends Composer<_$AppDb, $KeyValuesTable> {
  $$KeyValuesTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get key => $composableBuilder(column: $table.key, builder: (column) => column);

  GeneratedColumn<String> get value => $composableBuilder(column: $table.value, builder: (column) => column);
}

class $$KeyValuesTableTableManager
    extends
        RootTableManager<
          _$AppDb,
          $KeyValuesTable,
          KeyValue,
          $$KeyValuesTableFilterComposer,
          $$KeyValuesTableOrderingComposer,
          $$KeyValuesTableAnnotationComposer,
          $$KeyValuesTableCreateCompanionBuilder,
          $$KeyValuesTableUpdateCompanionBuilder,
          (KeyValue, BaseReferences<_$AppDb, $KeyValuesTable, KeyValue>),
          KeyValue,
          PrefetchHooks Function()
        > {
  $$KeyValuesTableTableManager(_$AppDb db, $KeyValuesTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () => $$KeyValuesTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () => $$KeyValuesTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () => $$KeyValuesTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback: ({
            Value<String> key = const Value.absent(),
            Value<String> value = const Value.absent(),
            Value<int> rowid = const Value.absent(),
          }) => KeyValuesCompanion(key: key, value: value, rowid: rowid),
          createCompanionCallback: ({
            required String key,
            required String value,
            Value<int> rowid = const Value.absent(),
          }) => KeyValuesCompanion.insert(key: key, value: value, rowid: rowid),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$KeyValuesTable, KeyValue>(table),
                  BaseReferences<_$AppDb, $KeyValuesTable, KeyValue>(db, table, e),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$KeyValuesTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDb,
      $KeyValuesTable,
      KeyValue,
      $$KeyValuesTableFilterComposer,
      $$KeyValuesTableOrderingComposer,
      $$KeyValuesTableAnnotationComposer,
      $$KeyValuesTableCreateCompanionBuilder,
      $$KeyValuesTableUpdateCompanionBuilder,
      (KeyValue, BaseReferences<_$AppDb, $KeyValuesTable, KeyValue>),
      KeyValue,
      PrefetchHooks Function()
    >;
typedef $$CachedJobsTableCreateCompanionBuilder = CachedJobsCompanion Function({
  required String orgId,
  required String id,
  required String json,
  Value<String?> extras,
  required DateTime syncedAt,
  Value<int> rowid,
});
typedef $$CachedJobsTableUpdateCompanionBuilder = CachedJobsCompanion Function({
  Value<String> orgId,
  Value<String> id,
  Value<String> json,
  Value<String?> extras,
  Value<DateTime> syncedAt,
  Value<int> rowid,
});

class $$CachedJobsTableFilterComposer extends Composer<_$AppDb, $CachedJobsTable> {
  $$CachedJobsTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get orgId =>
      $composableBuilder(column: $table.orgId, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get id => $composableBuilder(column: $table.id, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get json => $composableBuilder(column: $table.json, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get extras =>
      $composableBuilder(column: $table.extras, builder: (column) => ColumnFilters(column));

  ColumnFilters<DateTime> get syncedAt =>
      $composableBuilder(column: $table.syncedAt, builder: (column) => ColumnFilters(column));
}

class $$CachedJobsTableOrderingComposer extends Composer<_$AppDb, $CachedJobsTable> {
  $$CachedJobsTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get orgId =>
      $composableBuilder(column: $table.orgId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get id => $composableBuilder(column: $table.id, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get json =>
      $composableBuilder(column: $table.json, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get extras =>
      $composableBuilder(column: $table.extras, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<DateTime> get syncedAt =>
      $composableBuilder(column: $table.syncedAt, builder: (column) => ColumnOrderings(column));
}

class $$CachedJobsTableAnnotationComposer extends Composer<_$AppDb, $CachedJobsTable> {
  $$CachedJobsTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get orgId => $composableBuilder(column: $table.orgId, builder: (column) => column);

  GeneratedColumn<String> get id => $composableBuilder(column: $table.id, builder: (column) => column);

  GeneratedColumn<String> get json => $composableBuilder(column: $table.json, builder: (column) => column);

  GeneratedColumn<String> get extras => $composableBuilder(column: $table.extras, builder: (column) => column);

  GeneratedColumn<DateTime> get syncedAt => $composableBuilder(column: $table.syncedAt, builder: (column) => column);
}

class $$CachedJobsTableTableManager
    extends
        RootTableManager<
          _$AppDb,
          $CachedJobsTable,
          CachedJob,
          $$CachedJobsTableFilterComposer,
          $$CachedJobsTableOrderingComposer,
          $$CachedJobsTableAnnotationComposer,
          $$CachedJobsTableCreateCompanionBuilder,
          $$CachedJobsTableUpdateCompanionBuilder,
          (CachedJob, BaseReferences<_$AppDb, $CachedJobsTable, CachedJob>),
          CachedJob,
          PrefetchHooks Function()
        > {
  $$CachedJobsTableTableManager(_$AppDb db, $CachedJobsTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () => $$CachedJobsTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () => $$CachedJobsTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () => $$CachedJobsTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback: ({
            Value<String> orgId = const Value.absent(),
            Value<String> id = const Value.absent(),
            Value<String> json = const Value.absent(),
            Value<String?> extras = const Value.absent(),
            Value<DateTime> syncedAt = const Value.absent(),
            Value<int> rowid = const Value.absent(),
          }) => CachedJobsCompanion(orgId: orgId, id: id, json: json, extras: extras, syncedAt: syncedAt, rowid: rowid),
          createCompanionCallback:
              ({
                required String orgId,
                required String id,
                required String json,
                Value<String?> extras = const Value.absent(),
                required DateTime syncedAt,
                Value<int> rowid = const Value.absent(),
              }) => CachedJobsCompanion.insert(
                orgId: orgId,
                id: id,
                json: json,
                extras: extras,
                syncedAt: syncedAt,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$CachedJobsTable, CachedJob>(table),
                  BaseReferences<_$AppDb, $CachedJobsTable, CachedJob>(db, table, e),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$CachedJobsTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDb,
      $CachedJobsTable,
      CachedJob,
      $$CachedJobsTableFilterComposer,
      $$CachedJobsTableOrderingComposer,
      $$CachedJobsTableAnnotationComposer,
      $$CachedJobsTableCreateCompanionBuilder,
      $$CachedJobsTableUpdateCompanionBuilder,
      (CachedJob, BaseReferences<_$AppDb, $CachedJobsTable, CachedJob>),
      CachedJob,
      PrefetchHooks Function()
    >;
typedef $$QueuedNotesTableCreateCompanionBuilder = QueuedNotesCompanion Function({
  required String id,
  required String orgId,
  required String userId,
  required String requestId,
  required String requestTitle,
  required String assignmentId,
  required String body,
  required String visibility,
  required DateTime createdAt,
  required String status,
  Value<String?> errorCode,
  Value<String?> errorMessage,
  Value<int> attempts,
  Value<DateTime?> lastAttemptAt,
  Value<int> rowid,
});
typedef $$QueuedNotesTableUpdateCompanionBuilder = QueuedNotesCompanion Function({
  Value<String> id,
  Value<String> orgId,
  Value<String> userId,
  Value<String> requestId,
  Value<String> requestTitle,
  Value<String> assignmentId,
  Value<String> body,
  Value<String> visibility,
  Value<DateTime> createdAt,
  Value<String> status,
  Value<String?> errorCode,
  Value<String?> errorMessage,
  Value<int> attempts,
  Value<DateTime?> lastAttemptAt,
  Value<int> rowid,
});

class $$QueuedNotesTableFilterComposer extends Composer<_$AppDb, $QueuedNotesTable> {
  $$QueuedNotesTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get id => $composableBuilder(column: $table.id, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get orgId =>
      $composableBuilder(column: $table.orgId, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get userId =>
      $composableBuilder(column: $table.userId, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get requestId =>
      $composableBuilder(column: $table.requestId, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get requestTitle =>
      $composableBuilder(column: $table.requestTitle, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get assignmentId =>
      $composableBuilder(column: $table.assignmentId, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get body => $composableBuilder(column: $table.body, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get visibility =>
      $composableBuilder(column: $table.visibility, builder: (column) => ColumnFilters(column));

  ColumnFilters<DateTime> get createdAt =>
      $composableBuilder(column: $table.createdAt, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get status =>
      $composableBuilder(column: $table.status, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get errorCode =>
      $composableBuilder(column: $table.errorCode, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get errorMessage =>
      $composableBuilder(column: $table.errorMessage, builder: (column) => ColumnFilters(column));

  ColumnFilters<int> get attempts =>
      $composableBuilder(column: $table.attempts, builder: (column) => ColumnFilters(column));

  ColumnFilters<DateTime> get lastAttemptAt =>
      $composableBuilder(column: $table.lastAttemptAt, builder: (column) => ColumnFilters(column));
}

class $$QueuedNotesTableOrderingComposer extends Composer<_$AppDb, $QueuedNotesTable> {
  $$QueuedNotesTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get id => $composableBuilder(column: $table.id, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get orgId =>
      $composableBuilder(column: $table.orgId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get userId =>
      $composableBuilder(column: $table.userId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get requestId =>
      $composableBuilder(column: $table.requestId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get requestTitle =>
      $composableBuilder(column: $table.requestTitle, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get assignmentId =>
      $composableBuilder(column: $table.assignmentId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get body =>
      $composableBuilder(column: $table.body, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get visibility =>
      $composableBuilder(column: $table.visibility, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<DateTime> get createdAt =>
      $composableBuilder(column: $table.createdAt, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get status =>
      $composableBuilder(column: $table.status, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get errorCode =>
      $composableBuilder(column: $table.errorCode, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get errorMessage =>
      $composableBuilder(column: $table.errorMessage, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<int> get attempts =>
      $composableBuilder(column: $table.attempts, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<DateTime> get lastAttemptAt =>
      $composableBuilder(column: $table.lastAttemptAt, builder: (column) => ColumnOrderings(column));
}

class $$QueuedNotesTableAnnotationComposer extends Composer<_$AppDb, $QueuedNotesTable> {
  $$QueuedNotesTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get id => $composableBuilder(column: $table.id, builder: (column) => column);

  GeneratedColumn<String> get orgId => $composableBuilder(column: $table.orgId, builder: (column) => column);

  GeneratedColumn<String> get userId => $composableBuilder(column: $table.userId, builder: (column) => column);

  GeneratedColumn<String> get requestId => $composableBuilder(column: $table.requestId, builder: (column) => column);

  GeneratedColumn<String> get requestTitle =>
      $composableBuilder(column: $table.requestTitle, builder: (column) => column);

  GeneratedColumn<String> get assignmentId =>
      $composableBuilder(column: $table.assignmentId, builder: (column) => column);

  GeneratedColumn<String> get body => $composableBuilder(column: $table.body, builder: (column) => column);

  GeneratedColumn<String> get visibility => $composableBuilder(column: $table.visibility, builder: (column) => column);

  GeneratedColumn<DateTime> get createdAt => $composableBuilder(column: $table.createdAt, builder: (column) => column);

  GeneratedColumn<String> get status => $composableBuilder(column: $table.status, builder: (column) => column);

  GeneratedColumn<String> get errorCode => $composableBuilder(column: $table.errorCode, builder: (column) => column);

  GeneratedColumn<String> get errorMessage =>
      $composableBuilder(column: $table.errorMessage, builder: (column) => column);

  GeneratedColumn<int> get attempts => $composableBuilder(column: $table.attempts, builder: (column) => column);

  GeneratedColumn<DateTime> get lastAttemptAt =>
      $composableBuilder(column: $table.lastAttemptAt, builder: (column) => column);
}

class $$QueuedNotesTableTableManager
    extends
        RootTableManager<
          _$AppDb,
          $QueuedNotesTable,
          QueuedNote,
          $$QueuedNotesTableFilterComposer,
          $$QueuedNotesTableOrderingComposer,
          $$QueuedNotesTableAnnotationComposer,
          $$QueuedNotesTableCreateCompanionBuilder,
          $$QueuedNotesTableUpdateCompanionBuilder,
          (QueuedNote, BaseReferences<_$AppDb, $QueuedNotesTable, QueuedNote>),
          QueuedNote,
          PrefetchHooks Function()
        > {
  $$QueuedNotesTableTableManager(_$AppDb db, $QueuedNotesTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () => $$QueuedNotesTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () => $$QueuedNotesTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () => $$QueuedNotesTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> id = const Value.absent(),
                Value<String> orgId = const Value.absent(),
                Value<String> userId = const Value.absent(),
                Value<String> requestId = const Value.absent(),
                Value<String> requestTitle = const Value.absent(),
                Value<String> assignmentId = const Value.absent(),
                Value<String> body = const Value.absent(),
                Value<String> visibility = const Value.absent(),
                Value<DateTime> createdAt = const Value.absent(),
                Value<String> status = const Value.absent(),
                Value<String?> errorCode = const Value.absent(),
                Value<String?> errorMessage = const Value.absent(),
                Value<int> attempts = const Value.absent(),
                Value<DateTime?> lastAttemptAt = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => QueuedNotesCompanion(
                id: id,
                orgId: orgId,
                userId: userId,
                requestId: requestId,
                requestTitle: requestTitle,
                assignmentId: assignmentId,
                body: body,
                visibility: visibility,
                createdAt: createdAt,
                status: status,
                errorCode: errorCode,
                errorMessage: errorMessage,
                attempts: attempts,
                lastAttemptAt: lastAttemptAt,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String id,
                required String orgId,
                required String userId,
                required String requestId,
                required String requestTitle,
                required String assignmentId,
                required String body,
                required String visibility,
                required DateTime createdAt,
                required String status,
                Value<String?> errorCode = const Value.absent(),
                Value<String?> errorMessage = const Value.absent(),
                Value<int> attempts = const Value.absent(),
                Value<DateTime?> lastAttemptAt = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => QueuedNotesCompanion.insert(
                id: id,
                orgId: orgId,
                userId: userId,
                requestId: requestId,
                requestTitle: requestTitle,
                assignmentId: assignmentId,
                body: body,
                visibility: visibility,
                createdAt: createdAt,
                status: status,
                errorCode: errorCode,
                errorMessage: errorMessage,
                attempts: attempts,
                lastAttemptAt: lastAttemptAt,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$QueuedNotesTable, QueuedNote>(table),
                  BaseReferences<_$AppDb, $QueuedNotesTable, QueuedNote>(db, table, e),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$QueuedNotesTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDb,
      $QueuedNotesTable,
      QueuedNote,
      $$QueuedNotesTableFilterComposer,
      $$QueuedNotesTableOrderingComposer,
      $$QueuedNotesTableAnnotationComposer,
      $$QueuedNotesTableCreateCompanionBuilder,
      $$QueuedNotesTableUpdateCompanionBuilder,
      (QueuedNote, BaseReferences<_$AppDb, $QueuedNotesTable, QueuedNote>),
      QueuedNote,
      PrefetchHooks Function()
    >;
typedef $$QueuedPhotosTableCreateCompanionBuilder = QueuedPhotosCompanion Function({
  required String id,
  required String noteId,
  required String path,
  required String name,
  Value<String?> fileId,
  required int position,
  Value<int> rowid,
});
typedef $$QueuedPhotosTableUpdateCompanionBuilder = QueuedPhotosCompanion Function({
  Value<String> id,
  Value<String> noteId,
  Value<String> path,
  Value<String> name,
  Value<String?> fileId,
  Value<int> position,
  Value<int> rowid,
});

class $$QueuedPhotosTableFilterComposer extends Composer<_$AppDb, $QueuedPhotosTable> {
  $$QueuedPhotosTableFilterComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnFilters<String> get id => $composableBuilder(column: $table.id, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get noteId =>
      $composableBuilder(column: $table.noteId, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get path => $composableBuilder(column: $table.path, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get name => $composableBuilder(column: $table.name, builder: (column) => ColumnFilters(column));

  ColumnFilters<String> get fileId =>
      $composableBuilder(column: $table.fileId, builder: (column) => ColumnFilters(column));

  ColumnFilters<int> get position =>
      $composableBuilder(column: $table.position, builder: (column) => ColumnFilters(column));
}

class $$QueuedPhotosTableOrderingComposer extends Composer<_$AppDb, $QueuedPhotosTable> {
  $$QueuedPhotosTableOrderingComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  ColumnOrderings<String> get id => $composableBuilder(column: $table.id, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get noteId =>
      $composableBuilder(column: $table.noteId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get path =>
      $composableBuilder(column: $table.path, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get name =>
      $composableBuilder(column: $table.name, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<String> get fileId =>
      $composableBuilder(column: $table.fileId, builder: (column) => ColumnOrderings(column));

  ColumnOrderings<int> get position =>
      $composableBuilder(column: $table.position, builder: (column) => ColumnOrderings(column));
}

class $$QueuedPhotosTableAnnotationComposer extends Composer<_$AppDb, $QueuedPhotosTable> {
  $$QueuedPhotosTableAnnotationComposer({
    required super.$db,
    required super.$table,
    super.joinBuilder,
    super.$addJoinBuilderToRootComposer,
    super.$removeJoinBuilderFromRootComposer,
  });
  GeneratedColumn<String> get id => $composableBuilder(column: $table.id, builder: (column) => column);

  GeneratedColumn<String> get noteId => $composableBuilder(column: $table.noteId, builder: (column) => column);

  GeneratedColumn<String> get path => $composableBuilder(column: $table.path, builder: (column) => column);

  GeneratedColumn<String> get name => $composableBuilder(column: $table.name, builder: (column) => column);

  GeneratedColumn<String> get fileId => $composableBuilder(column: $table.fileId, builder: (column) => column);

  GeneratedColumn<int> get position => $composableBuilder(column: $table.position, builder: (column) => column);
}

class $$QueuedPhotosTableTableManager
    extends
        RootTableManager<
          _$AppDb,
          $QueuedPhotosTable,
          QueuedPhoto,
          $$QueuedPhotosTableFilterComposer,
          $$QueuedPhotosTableOrderingComposer,
          $$QueuedPhotosTableAnnotationComposer,
          $$QueuedPhotosTableCreateCompanionBuilder,
          $$QueuedPhotosTableUpdateCompanionBuilder,
          (QueuedPhoto, BaseReferences<_$AppDb, $QueuedPhotosTable, QueuedPhoto>),
          QueuedPhoto,
          PrefetchHooks Function()
        > {
  $$QueuedPhotosTableTableManager(_$AppDb db, $QueuedPhotosTable table)
    : super(
        TableManagerState(
          db: db,
          table: table,
          createFilteringComposer: () => $$QueuedPhotosTableFilterComposer($db: db, $table: table),
          createOrderingComposer: () => $$QueuedPhotosTableOrderingComposer($db: db, $table: table),
          createComputedFieldComposer: () => $$QueuedPhotosTableAnnotationComposer($db: db, $table: table),
          updateCompanionCallback:
              ({
                Value<String> id = const Value.absent(),
                Value<String> noteId = const Value.absent(),
                Value<String> path = const Value.absent(),
                Value<String> name = const Value.absent(),
                Value<String?> fileId = const Value.absent(),
                Value<int> position = const Value.absent(),
                Value<int> rowid = const Value.absent(),
              }) => QueuedPhotosCompanion(
                id: id,
                noteId: noteId,
                path: path,
                name: name,
                fileId: fileId,
                position: position,
                rowid: rowid,
              ),
          createCompanionCallback:
              ({
                required String id,
                required String noteId,
                required String path,
                required String name,
                Value<String?> fileId = const Value.absent(),
                required int position,
                Value<int> rowid = const Value.absent(),
              }) => QueuedPhotosCompanion.insert(
                id: id,
                noteId: noteId,
                path: path,
                name: name,
                fileId: fileId,
                position: position,
                rowid: rowid,
              ),
          withReferenceMapper: (p0) => p0
              .map(
                (e) => (
                  e.readTable<$QueuedPhotosTable, QueuedPhoto>(table),
                  BaseReferences<_$AppDb, $QueuedPhotosTable, QueuedPhoto>(db, table, e),
                ),
              )
              .toList(),
          prefetchHooksCallback: null,
        ),
      );
}

typedef $$QueuedPhotosTableProcessedTableManager =
    ProcessedTableManager<
      _$AppDb,
      $QueuedPhotosTable,
      QueuedPhoto,
      $$QueuedPhotosTableFilterComposer,
      $$QueuedPhotosTableOrderingComposer,
      $$QueuedPhotosTableAnnotationComposer,
      $$QueuedPhotosTableCreateCompanionBuilder,
      $$QueuedPhotosTableUpdateCompanionBuilder,
      (QueuedPhoto, BaseReferences<_$AppDb, $QueuedPhotosTable, QueuedPhoto>),
      QueuedPhoto,
      PrefetchHooks Function()
    >;

class $AppDbManager {
  final _$AppDb _db;
  $AppDbManager(this._db);
  $$KeyValuesTableTableManager get keyValues => $$KeyValuesTableTableManager(_db, _db.keyValues);
  $$CachedJobsTableTableManager get cachedJobs => $$CachedJobsTableTableManager(_db, _db.cachedJobs);
  $$QueuedNotesTableTableManager get queuedNotes => $$QueuedNotesTableTableManager(_db, _db.queuedNotes);
  $$QueuedPhotosTableTableManager get queuedPhotos => $$QueuedPhotosTableTableManager(_db, _db.queuedPhotos);
}
