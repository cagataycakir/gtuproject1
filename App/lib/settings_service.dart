import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

class SettingsService with ChangeNotifier {
  static const String _contributionKey = 'allow_contribution';
  static const String _themeKey = 'theme_mode';
  late SharedPreferences _prefs;
  bool _allowContribution = true;
  ThemeMode _themeMode = ThemeMode.system;

  bool get allowContribution => _allowContribution;
  ThemeMode get themeMode => _themeMode;

  Future<void> init() async {
    _prefs = await SharedPreferences.getInstance();
    _allowContribution = _prefs.getBool(_contributionKey) ?? true;

    final themeString = _prefs.getString(_themeKey);
    if (themeString != null) {
      _themeMode = ThemeMode.values.firstWhere(
        (e) => e.toString() == themeString,
        orElse: () => ThemeMode.system,
      );
    }

    notifyListeners();
  }

  Future<void> setContributionPreference(bool value) async {
    _allowContribution = value;
    await _prefs.setBool(_contributionKey, value);
    notifyListeners();
  }

  Future<bool> getContributionPreference() async {
    _prefs = await SharedPreferences.getInstance();
    return _prefs.getBool(_contributionKey) ?? true;
  }

  Future<ThemeMode> getThemeMode() async {
    _prefs = await SharedPreferences.getInstance();
    final themeString = _prefs.getString(_themeKey);
    return ThemeMode.values.firstWhere((e) => e.toString() == themeString,
        orElse: () => ThemeMode.system);
  }

  Future<void> setThemeMode(ThemeMode mode) async {
    await _prefs.setString(_themeKey, mode.toString());
  }
}