import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_application_1/item_selector_page.dart';
import 'package:flutter_application_1/contribution_labeling_page.dart';
import 'package:flutter_application_1/settings_service.dart';

class UnrecognizedItemPage extends StatelessWidget {
  final File imageFile;
  final Function(Map<String, dynamic>) onItemSelected;

  const UnrecognizedItemPage({
    super.key,
    required this.imageFile,
    required this.onItemSelected,
  });

  Future<void> _showContributionDialog(
      BuildContext context, Map<String, dynamic> item) async {
    final allowContribution = await SettingsService().getContributionPreference();

    if (!allowContribution) {
      onItemSelected(item);
      return;
    }

    final wantToContribute = await showDialog<bool>(
      context: context,
      barrierDismissible: false,
      builder: (BuildContext dialogContext) {
        return AlertDialog(
          title: const Text('Contribute to Dataset?'),
          content: const Text(
              'Would you like to upload this image to help improve our AI?'),
          actions: <Widget>[
            TextButton(
              child: const Text('No'),
              onPressed: () => Navigator.of(dialogContext).pop(false),
            ),
            ElevatedButton(
              child: const Text('Yes, Upload'),
              onPressed: () => Navigator.of(dialogContext).pop(true),
            ),
          ],
        );
      },
    );

    if (wantToContribute == true) {
      // Navigate to the labeling page instead of direct upload
      Navigator.of(context).push(MaterialPageRoute(
        builder: (context) => ContributionLabelingPage(
          imageFile: imageFile,
          selectedItem: item,
        ),
      ));
    } else {
      // If they don't want to contribute, just proceed with the selected item.
      onItemSelected(item);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Item Not Recognized'),
        leading: IconButton(
          icon: const Icon(Icons.close),
          onPressed: () => Navigator.of(context).pop(),
        ),
      ),
      body: Column(
        children: [
          Image.file(imageFile, height: 200, width: double.infinity, fit: BoxFit.cover),
          const Padding(
            padding: EdgeInsets.all(8.0),
            child: Text(
              'We couldn\'t recognize the item. Please select it from the list below.',
              textAlign: TextAlign.center,
              style: TextStyle(fontWeight: FontWeight.bold),
            ),
          ),
          Expanded(
            child: ItemSelectorPage(
              aiFeatureEnabled: false,
              onItemSelected: (item) => _showContributionDialog(context, item),
            ),
          ),
        ],
      ),
    );
  }
}