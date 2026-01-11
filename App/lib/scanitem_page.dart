import 'package:flutter/material.dart';

import 'package:flutter_application_1/item_selector_page.dart';
import 'package:flutter_application_1/price_entry_widget.dart';
import 'package:flutter_application_1/market_map_widget.dart';


class ScanItemPage extends StatefulWidget {
  const ScanItemPage({super.key});

  @override
  State<ScanItemPage> createState() => _ScanItemPageState();
}

class _ScanItemPageState extends State<ScanItemPage>
    with AutomaticKeepAliveClientMixin<ScanItemPage> {
  Map<String, dynamic>? _selectedMarket;
  Map<String, dynamic>? _selectedItem;

  @override
  bool get wantKeepAlive => true;

  void _onVendorSelected(Map<String, dynamic> market) {
    setState(() {
      _selectedMarket = market;
    });
  }

  void _onItemSelected(Map<String, dynamic> item) {
    setState(() {
      _selectedItem = item;
    });
  }

  void _onPriceSaved() {
    setState(() {
      _selectedItem = null;
    });
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Price saved successfully!'), duration: Duration(seconds: 2)),
    );
  }

  @override
  Widget build(BuildContext context) {
    super.build(context);
    if (_selectedMarket == null) {
      return _buildVendorSelectionMap();
    }

    if (_selectedItem != null) {
      return PriceEntryWidget(
        market: _selectedMarket!,
        item: _selectedItem!,
        onBack: () => setState(() => _selectedItem = null),
        onPriceSaved: _onPriceSaved,
      );
    }

    return Scaffold(
      appBar: AppBar(
        title: Text(_selectedMarket?['location_name'] ?? 'Select Item'),
        leading: IconButton(icon: const Icon(Icons.arrow_back), onPressed: () => setState(() => _selectedMarket = null)),
      ),
      body: ItemSelectorPage(onItemSelected: _onItemSelected, aiFeatureEnabled: true),
    );
  }

  Widget _buildVendorSelectionMap() {
    return Scaffold(
      appBar: AppBar(title: const Text("Select a Vendor")),
      body: MarketMapWidget(
        onMarketTap: _onVendorSelected,
      ),
    );
  }
}