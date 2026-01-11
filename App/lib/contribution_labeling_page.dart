import 'dart:io';
import 'package:flutter/material.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:flutter_application_1/labeling_widget.dart';

class ContributionLabelingPage extends StatefulWidget {
  final File imageFile;
  final Map<String, dynamic> selectedItem;

  const ContributionLabelingPage({
    super.key,
    required this.imageFile,
    required this.selectedItem,
  });

  @override
  State<ContributionLabelingPage> createState() => _ContributionLabelingPageState();
}

class _ContributionLabelingPageState extends State<ContributionLabelingPage> {
  Future<void> _uploadImage(List<Map<String, dynamic>> labels) async {
    try {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Uploading image...')),
      );

      await uploadImageWithLabels('trainingimages/', widget.imageFile, labels);

      if (mounted) {
        ScaffoldMessenger.of(context).removeCurrentSnackBar();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text('Thank you for your contribution!'),
              backgroundColor: Colors.green),
        );
        // Pop twice to go back to the page before UnrecognizedItemPage
        Navigator.of(context)
          ..pop()
          ..pop();
      }
    } catch (e) {
      debugPrint("Failed to upload image: $e");
      if (mounted) {
        ScaffoldMessenger.of(context).removeCurrentSnackBar();
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text('Upload failed: $e'), backgroundColor: Colors.red),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return LabelingWidget(
      imageFile: widget.imageFile,
      onRetake: () => Navigator.of(context).pop(),
      onUpload: _uploadImage,
      initialItem: widget.selectedItem,
    );
  }
}