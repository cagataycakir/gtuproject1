import 'package:flutter/material.dart';
import 'package:flutter_application_1/settings_service.dart';
import 'package:flutter_application_1/theme_provider.dart';
import 'package:provider/provider.dart';

class SettingsPage extends StatelessWidget {
  const SettingsPage({super.key});

  @override
  Widget build(BuildContext context) {
    final themeProvider = Provider.of<ThemeProvider>(context);
    final settingsService = Provider.of<SettingsService>(context);

    return Scaffold(
      appBar: AppBar(
        title: const Text('Settings'),
      ),
      body: ListView(
        children: [
          ListTile(
            title: const Text('Theme'),
            trailing: DropdownButton<ThemeMode>(
              value: themeProvider.themeMode,
              items: const [
                DropdownMenuItem(
                  value: ThemeMode.system,
                  child: Text('System'),
                ),
                DropdownMenuItem(
                  value: ThemeMode.light,
                  child: Text('Light'),
                ),
                DropdownMenuItem(
                  value: ThemeMode.dark,
                  child: Text('Dark'),
                ),
              ],
              onChanged: (ThemeMode? mode) {
                if (mode != null) {
                  themeProvider.setThemeMode(mode);
                }
              },
            ),
          ),
          CheckboxListTile(
            title: const Text('Contribute to AI dataset'),
            subtitle: const Text(
                'Allow uploading images of unrecognized items to improve the AI.'),
            value: settingsService.allowContribution,
            onChanged: (bool? value) {
              if (value != null) {
                settingsService.setContributionPreference(value);
              }
            },
          ),
        ],
      ),
    );
  }
}