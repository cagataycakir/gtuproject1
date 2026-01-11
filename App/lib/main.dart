import 'package:flutter/material.dart';
import 'package:flutter_application_1/graph_generator_page.dart';
import 'package:flutter_application_1/contributor_page.dart';
import 'package:flutter_application_1/scanitem_page.dart';
import 'package:flutter_application_1/settings_page.dart';
import 'package:flutter_application_1/settings_service.dart';
import 'package:flutter_application_1/theme_provider.dart';
import 'package:provider/provider.dart';

void main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final settingsService = SettingsService();
  await settingsService.init();
  runApp(
    MultiProvider(
      providers: [
        ChangeNotifierProvider(create: (_) => ThemeProvider(settingsService)),
        ChangeNotifierProvider.value(value: settingsService),
      ],
      child: MainApp(settingsService: settingsService),
    ),
  );
}

class MainApp extends StatelessWidget {
  final SettingsService settingsService;
  const MainApp({super.key, required this.settingsService});

  @override
  Widget build(BuildContext context) {
    return Consumer<ThemeProvider>(
      builder: (context, themeProvider, child) {
        return MaterialApp(
          theme: ThemeData.light(),
          darkTheme: ThemeData.dark(),
          themeMode: themeProvider.themeMode,
          home: HomePage(settingsService: settingsService),
        );
      },
    );
  }
}

class HomePage extends StatelessWidget {
  final SettingsService settingsService;
  const HomePage({super.key, required this.settingsService});

  @override
  Widget build(BuildContext context) {
    return Consumer<SettingsService>(builder: (context, settings, child) {
      final tabs = [
        const Tab(text: 'Add price entry'),
        const Tab(text: 'Generate graph'),
      ];
      if (settings.allowContribution) {
        tabs.add(const Tab(text: 'Contributor'));
      }

      final tabBarViews = [
        const ScanItemPage(),
        const GraphGeneratorPage(),
      ];
      if (settings.allowContribution) {
        tabBarViews.add(const ContributorPage());
      }
      return DefaultTabController(
        length: tabs.length,
        child: Scaffold(
          appBar: AppBar(
            title: const Text('Price Tracker'),
            actions: [
              IconButton(
                icon: const Icon(Icons.settings),
                onPressed: () {
                  Navigator.of(context).push(MaterialPageRoute(
                    builder: (context) => const SettingsPage(),
                  ));
                },
              ),
            ],
            bottom: TabBar(
              tabs: tabs,
            ),
          ),
          body: TabBarView(
            physics: NeverScrollableScrollPhysics(),
            children: tabBarViews,
          ),
        ),
      );
    });
  }
}
