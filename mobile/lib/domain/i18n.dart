import 'ru.dart';

/// Current UI language ('en' or 'ru'); set from the settings before the app tree is (re)built.
String appLang = 'en';

/// Translates an English UI string; `{name}` placeholders are filled from [vars]. English is the fallback.
String tr(String s, [Map<String, Object?> vars = const {}]) {
  var out = appLang == 'ru' ? (ru[s] ?? s) : s;
  vars.forEach((k, v) => out = out.replaceAll('{$k}', '$v'));
  return out;
}
