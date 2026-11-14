# FixFlow Technician (Android)

Flutter app for technicians: Riverpod for state, drift (SQLite) for the offline cache and queue, dio for HTTP.

## Build

```sh
cd mobile
flutter pub get
flutter build apk --debug
# -> mobile/build/app/outputs/flutter-apk/app-debug.apk
adb install -r build/app/outputs/flutter-apk/app-debug.apk
```

Checks: `dart format --output=none --set-exit-if-changed lib test && flutter analyze && flutter test`.
After changing `lib/data/db.dart` regenerate drift code: `dart run build_runner build --delete-conflicting-outputs`.

## API base URL

- Emulator: default `http://10.0.2.2:8000` (host machine's port 8000).
- Physical phone: on the login screen open **Settings** and enter `http://<computer LAN IP>:8000`; phone and computer on the same Wi-Fi, port 8000 allowed by the firewall.
- The URL is stored only on the device; the APK has no secrets. Cleartext HTTP is enabled only in the debug/profile manifests.

Demo technician (disposable seed data): `tech1.bfs@demo.fixflow.test` / `FixFlow-demo-2026`.

## Offline behaviour

- Jobs (list + detail + notes/activity/materials of active jobs) are cached per organization and shown after restart without network.
- Notes with photos are always written to the local queue first (photos are copied into app storage). Each note and each photo gets a UUID client command ID at creation; replay uploads photos (`kind=NOTE`, `client_command_id`, `assignment_id`) and then posts the note with the same IDs, so retries never duplicate.
- 409 `assignment_changed`, 403, 404 and other 409s mark the draft as **Sync conflict** with a reason; it is never sent automatically again and is deleted only by **Discard**.
- Lifecycle actions, completion and material usage are online-only and disabled offline.
- Settings → **Simulate offline** blocks all app network calls (development aid for the offline scenario).
