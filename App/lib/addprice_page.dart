import 'package:flutter/material.dart';

class AddPricePage extends StatelessWidget {
  final Map<String, dynamic> item;

  const AddPricePage({super.key, required this.item});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text("Interactive Mode")),
      body: Center(
        child: Text(
          "Adding price for: ${item['name'] ?? 'Unknown Item'}",
        ),
      ),
    );
  }
}