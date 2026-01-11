import 'package:flutter/material.dart';
import 'package:flutter_application_1/settings_service.dart';

class ThemeProvider with ChangeNotifier {
  final SettingsService _settingsService;
  late ThemeMode _themeMode;

  ThemeProvider(this._settingsService) {
    _themeMode = ThemeMode.system;
    loadTheme();
  }

  ThemeMode get themeMode => _themeMode;

  void loadTheme() async {
    _themeMode = await _settingsService.getThemeMode();
    notifyListeners();
  }

  void setThemeMode(ThemeMode mode) async {
    _themeMode = mode;
    await _settingsService.setThemeMode(mode);
    notifyListeners();
  }
}