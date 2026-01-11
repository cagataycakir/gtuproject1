import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:intl/intl.dart';

class PriceEntryWidget extends StatefulWidget {
  final Map<String, dynamic> market;
  final Map<String, dynamic> item;
  final VoidCallback onBack;
  final VoidCallback onPriceSaved;

  const PriceEntryWidget({
    super.key,
    required this.market,
    required this.item,
    required this.onBack,
    required this.onPriceSaved,
  });

  @override
  State<PriceEntryWidget> createState() => _PriceEntryWidgetState();
}

class _PriceEntryWidgetState extends State<PriceEntryWidget> {
  final _priceController = TextEditingController();
  bool _isLoading = true;
  String? _error;
  String? _overwriteMessage;
  bool _isSaving = false;
  int? _existingPriceId;

  @override
  void initState() {
    super.initState();
    _fetchLastPrice();
  }

  Future<void> _fetchLastPrice() async {
    setState(() {
      _isLoading = true;
      _error = null;
      _overwriteMessage = null;
      _existingPriceId = null;
    });

    try {
      final response = await makeApiCall('prices/latest/?item=${widget.item['id']}&market=${widget.market['id']}');
      if (mounted && response is Map<String, dynamic>) {
        final lastPrice = response['value']?.toString();
        if (lastPrice != null) {
          _priceController.text = lastPrice;
          final today = DateFormat('yyyy-MM-dd').format(DateTime.now());
          if (response['timestamp'] != null && response['timestamp'].startsWith(today)) {
            _existingPriceId = response['id'];
            _overwriteMessage = 'An entry for today already exists. Saving will overwrite it.';
          }
        }
      }
    } catch (e) {
      // It's okay if it fails, means no previous price exists.
    } finally {
      if (mounted) {
        setState(() {
          _isLoading = false;
        });
      }
    }
  }

  Future<void> _savePrice() async {
    if (_priceController.text.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Please enter a price.')),
      );
      return;
    }

    setState(() => _isSaving = true);

    final priceValue = double.tryParse(_priceController.text);
    if (priceValue == null) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Invalid price format.')),
        );
        setState(() => _isSaving = false);
      }
      return;
    }

    try {
      final endpoint = _existingPriceId != null ? 'prices/$_existingPriceId/' : 'prices/';
      final method = _existingPriceId != null ? 'PUT' : 'POST';

      await makeApiCall(
        endpoint,
        method: method,
        body: {
          'item': widget.item['id'],
          'market': widget.market['id'],
          'value': priceValue,
          'timestamp': DateFormat('yyyy-MM-dd').format(DateTime.now()),
        },
      );
      widget.onPriceSaved();
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to save price: $e')),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isSaving = false);
      }
    }
  }

  @override
void dispose() {
    _priceController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text(widget.item['name'] ?? 'Enter Price'),
        leading: IconButton(icon: const Icon(Icons.arrow_back), onPressed: widget.onBack),
      ),
      body: _isLoading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(16.0),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  if (widget.item['image'] != null &&
                      (widget.item['image'] as String).isNotEmpty) ...[
                    ClipRRect(
                      borderRadius: BorderRadius.circular(8.0),
                      child: Image.network(
                        widget.item['image'],
                        height: 200,
                        fit: BoxFit.cover,
                        loadingBuilder: (context, child, loadingProgress) {
                          if (loadingProgress == null) return child;
                          return const Center(heightFactor: 2, child: CircularProgressIndicator());
                        },
                        errorBuilder: (context, error, stackTrace) =>
                            const Icon(Icons.broken_image, size: 150, color: Colors.grey),
                      ),
                    ),
                    const SizedBox(height: 20),
                  ],
                  Text('Entering price for "${widget.item['name']}" at "${widget.market['location_name']}".', style: Theme.of(context).textTheme.titleMedium),
                  const SizedBox(height: 20),
                  if (_overwriteMessage != null) ...[
                    Container(
                      padding: const EdgeInsets.all(12),
                      color: Colors.orange.shade100,
                      child: Text(_overwriteMessage!, textAlign: TextAlign.center),
                    ),
                    const SizedBox(height: 20),
                  ],
                  TextField(
                    controller: _priceController,
                    decoration: const InputDecoration(labelText: 'Price', border: OutlineInputBorder(), prefixIcon: Icon(Icons.attach_money)),
                    keyboardType: const TextInputType.numberWithOptions(decimal: true),
                    inputFormatters: [FilteringTextInputFormatter.allow(RegExp(r'^\d+\.?\d{0,2}'))],
                  ),
                  const SizedBox(height: 20),
                  ElevatedButton.icon(
                    onPressed: _isSaving ? null : _savePrice,
                    icon: _isSaving ? const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)) : const Icon(Icons.save),
                    label: Text(_isSaving ? 'Saving...' : 'Save'),
                  ),
                  if (_error != null) ...[const SizedBox(height: 10), Text(_error!, style: const TextStyle(color: Colors.red))],
                ],
              ),
            ),
    );
  }
}