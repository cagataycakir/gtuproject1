import 'package:flutter/material.dart';
import 'package:flutter_application_1/item_selector_page.dart';
import 'package:flutter_colorpicker/flutter_colorpicker.dart';
import 'package:flutter_application_1/price_graph_widget.dart';
import 'package:flutter_application_1/market_map_widget.dart';

class GraphGeneratorPage extends StatefulWidget {
  const GraphGeneratorPage({super.key});

  @override
  State<GraphGeneratorPage> createState() => _GraphGeneratorPageState();
}

class _GraphGeneratorPageState extends State<GraphGeneratorPage>
    with AutomaticKeepAliveClientMixin<GraphGeneratorPage> {
  final List<Map<String, dynamic>> _items = [];
  final List<Map<String, dynamic>> _vendors = [];
  final List<String> _availableLineTypes = ['solid', 'dashed', 'dotted'];
  final List<Color> _availableColors = [
    Colors.blue,
    Colors.red,
    Colors.green,
    Colors.orange,
    Colors.purple,
    Colors.pink,
    Colors.teal,
    Colors.indigo,
    Colors.brown,
  ];

  Future<void> _addItem() async {
    // Navigate to the ItemListPage and wait for a result.
    final selectedItem = await Navigator.push<Map<String, dynamic>>(
      context,
      MaterialPageRoute(
        builder: (context) => Scaffold(
          appBar: AppBar(title: const Text('Select an Item')),
          body: const ItemSelectorPage(aiFeatureEnabled: true),
        ),
      ),
    );

    if (selectedItem != null) {
      setState(() {
        // Prevent adding duplicate items
        if (!_items.any((item) => item['id'] == selectedItem['id'])) {
          final newItem = Map<String, dynamic>.from(selectedItem);
          newItem['color'] = _availableColors[_items.length % _availableColors.length];
          _items.add(newItem);
        }
      });
    }
  }

  Future<void> _addVendor() async {
    final selectedMarket = await Navigator.push<Map<String, dynamic>>(
      context,
      MaterialPageRoute(
        builder: (context) => Scaffold(
          appBar: AppBar(title: const Text('Select a Vendor')),
          body: MarketMapWidget(onMarketTap: (market) {
            Navigator.of(context).pop(market);
          }),
        ),
      ),
    );

    if (selectedMarket != null) {
      setState(() {
        // Prevent adding duplicate vendors
        if (!_vendors.any((vendor) => vendor['id'] == selectedMarket['id'])) {
          final newVendor = Map<String, dynamic>.from(selectedMarket);
          newVendor['lineType'] = _availableLineTypes[_vendors.length % _availableLineTypes.length];
          _vendors.add(newVendor);
        }
      });
    }
  }

  void _changeItemColor(int itemIndex) {
    Color pickerColor = _items[itemIndex]['color'] ?? Colors.blue;
    showDialog(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Pick a color'),
        content: SingleChildScrollView(
          child: ColorPicker(
            pickerColor: pickerColor,
            onColorChanged: (color) => pickerColor = color,
          ),
        ),
        actions: <Widget>[
          ElevatedButton(
            child: const Text('Got it'),
            onPressed: () {
              setState(() => _items[itemIndex]['color'] = pickerColor);
              Navigator.of(context).pop();
            },
          ),
        ],
      ),
    );
  }
  void _removeItem(int itemIndex) {
    setState(() {
      _items.removeAt(itemIndex);
    });
  }

  void _changeVendorLineType(int vendorIndex) {
    final currentType = _vendors[vendorIndex]['lineType'] ?? 'solid';
    final currentIdx = _availableLineTypes.indexOf(currentType);
    final nextIdx = (currentIdx + 1) % _availableLineTypes.length;
    setState(() {
      _vendors[vendorIndex]['lineType'] = _availableLineTypes[nextIdx];
    });
  }

  void _removeVendor(int vendorIndex) {
    setState(() {
      _vendors.removeAt(vendorIndex);
    });
  }

  @override
  bool get wantKeepAlive => true;

  @override
  Widget build(BuildContext context) {
    super.build(context); // Needed for AutomaticKeepAliveClientMixin
    return Scaffold(
      body: SingleChildScrollView(
        padding: const EdgeInsets.all(8.0),
        child: Column(
          children: [
            ExpansionTile(
              title: const Text('Items', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 18)),
              initiallyExpanded: true,
              childrenPadding: const EdgeInsets.symmetric(horizontal: 16.0),
              trailing: IconButton(
                icon: const Icon(Icons.add_circle),
                onPressed: _addItem,
                tooltip: 'Add Item',
              ),
              children: _items.map((item) {
                final index = _items.indexOf(item);
                return ListTile(
                  leading: GestureDetector(
                    onTap: () => _changeItemColor(index),
                    child: CircleAvatar(
                      backgroundColor: item['color'] as Color? ?? Colors.grey,
                      radius: 15,
                    ),
                  ),
                  title: Text(item['name'] ?? 'Unnamed Item'),
                  trailing: IconButton(
                    icon: const Icon(Icons.remove_circle_outline),
                    color: Colors.red,
                    onPressed: () => _removeItem(index),
                  ),
                );
              }).toList(),
            ),
            const SizedBox(height: 10),
            ExpansionTile(
              title: const Text('Vendors', style: TextStyle(fontWeight: FontWeight.bold, fontSize: 18)),
              initiallyExpanded: true,
              childrenPadding: const EdgeInsets.symmetric(horizontal: 16.0),
              trailing: IconButton(
                icon: const Icon(Icons.add_circle),
                onPressed: _addVendor,
                tooltip: 'Add Vendor',
              ),
              children: _vendors.map((vendor) {
                final index = _vendors.indexOf(vendor);
                return ListTile(
                  title: Row(
                    children: [
                      Expanded(child: Text(vendor['location_name'] ?? 'Unknown Vendor')),
                      if (vendor['distance'] != null)
                        Text(
                          '(${vendor['distance'].toStringAsFixed(2)} km)',
                          style: const TextStyle(color: Colors.grey, fontSize: 14),
                        ),
                      const SizedBox(width: 8),
                      GestureDetector(
                        onTap: () => _changeVendorLineType(index),
                        child: Container(
                          padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 4),
                          decoration: BoxDecoration(
                            border: Border.all(color: Colors.grey),
                            borderRadius: BorderRadius.circular(8),
                          ),
                          child: Text(
                            vendor['lineType'] ?? 'solid',
                            style: const TextStyle(fontSize: 12, fontStyle: FontStyle.italic),
                          ),
                        ),
                      ),
                    ],
                  ),
                  trailing: IconButton(
                    icon: const Icon(Icons.remove_circle_outline),
                    color: Colors.red,
                    onPressed: () => _removeVendor(index),
                  ),
                );
              }).toList(),
            ),
            const SizedBox(height: 20),
            PriceGraphWidget(
              items: _items,
              vendors: _vendors,
            ),
          ],
        ),
      ),
    );
  }
}