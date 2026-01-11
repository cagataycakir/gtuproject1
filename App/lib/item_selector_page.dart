import 'package:flutter/material.dart';
import 'package:flutter_application_1/api_service.dart';
import 'dart:async';
import 'package:flutter_application_1/camera_scanner_widget.dart';

class ItemSelectorPage extends StatefulWidget {
  final Function(Map<String, dynamic>)? onItemSelected;
  final bool aiFeatureEnabled;

  const ItemSelectorPage({super.key, this.onItemSelected, this.aiFeatureEnabled = false});

  @override
  State<ItemSelectorPage> createState() => _ItemSelectorPageState();
}

class _ItemSelectorPageState extends State<ItemSelectorPage> {
  final ScrollController _scrollController = ScrollController();
  final TextEditingController _searchController = TextEditingController();
  final List<dynamic> _items = [];
  int _currentPage = 1;
  bool _isLoading = false;
  bool _hasMore = true;
  String _searchQuery = '';
  Timer? _debounce;
  String? _error;
  late Future<bool> _aiAvailableFuture;

  @override
  void initState() {
    super.initState();
    if (widget.aiFeatureEnabled) {
      _aiAvailableFuture = _checkAiAvailability();
    } else {
      _aiAvailableFuture = Future.value(false);
    }
    _fetchItems();
    _scrollController.addListener(() {
      if (_scrollController.position.pixels == _scrollController.position.maxScrollExtent) {
        _fetchItems();
      }
    });
    _searchController.addListener(() {
      if (_debounce?.isActive ?? false) _debounce!.cancel();
      _debounce = Timer(const Duration(milliseconds: 500), () {
        if (_searchQuery != _searchController.text) {
          _searchQuery = _searchController.text;
          _resetAndFetch();
        }
      });
    });
  }

  @override
  void dispose() {
    _scrollController.dispose();
    _searchController.dispose();
    _debounce?.cancel();
    super.dispose();
  }

  Future<bool> _checkAiAvailability() async {
    try {
      await makeApiCall('ai');
      return true;
    } catch (e) {
      return false;
    }
  }

  Future<void> _fetchItems() async {
    if (_isLoading || !_hasMore) return;
    setState(() {
      _isLoading = true;
      _error = null;
    });
    try {
      final encodedSearchQuery = Uri.encodeComponent(_searchQuery);
      final response = await makeApiCall('items/?page=$_currentPage&search=$encodedSearchQuery');
      setState(() {
        if (response is Map<String, dynamic> && response.containsKey('results')) {
          final List newItems = response['results'] as List;
          if (newItems.isNotEmpty) {
            _items.addAll(newItems);
            _currentPage++;
          }
          _hasMore = response['next'] != null;
        } else {
          _hasMore = false;
        }
        _isLoading = false;
      });
    } catch (e) {
      setState(() {
        _isLoading = false;
        _error = e.toString();
      });
    }
  }

  void _resetAndFetch() {
    setState(() {
      _items.clear();
      _currentPage = 1;
      _hasMore = true;
      _isLoading = false;
    });
    _fetchItems();
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<bool>(
      future: _aiAvailableFuture,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        } else if (snapshot.hasData && snapshot.data == true) {
          return SizedBox.expand( // Ensure the camera widget fills the available space
            child: CameraScannerWidget(onItemSelected: (item) {
              if (widget.onItemSelected != null) {
                widget.onItemSelected!(item);
              } else {
                // This case is for when the page is pushed directly, like in GraphGeneratorPage
                // It will pop with the selected item.
                Navigator.of(context).pop(item);
              }
            }),
          );
        } else {
          return Column(
            children: [
              if (widget.aiFeatureEnabled)
                Container(
                  width: double.infinity,
                  color: Colors.orange.shade100,
                  padding: const EdgeInsets.all(8.0),
                  child: const Text('AI service not available. Please search for the item manually.',
                      textAlign: TextAlign.center),
                ),
              Padding(
                padding: const EdgeInsets.all(8.0),
                child: TextField(
                  controller: _searchController,
                  decoration: const InputDecoration(
                    labelText: 'Search Items',
                    suffixIcon: Icon(Icons.search),
                    border: OutlineInputBorder(),
                  ),
                ),
              ),
              if (_error != null) Center(child: Text('Error: $_error')),
              if (_items.isEmpty && _isLoading) const Expanded(child: Center(child: CircularProgressIndicator())),
              if (_items.isEmpty && !_isLoading && _error == null) const Expanded(child: Center(child: Text('No items found.'))),
              Expanded(
                child: ListView.builder(
                  controller: _scrollController,
                  itemCount: _items.length + (_isLoading ? 1 : 0),
                  itemBuilder: (context, index) {
                    if (index == _items.length) {
                      return const Center(child: CircularProgressIndicator());
                    }
                    final item = _items[index] as Map<String, dynamic>;
                    return ListTile(
                      title: Text(item['name'] ?? 'Unknown Item'),
                      onTap: () {
                        if (widget.onItemSelected != null) {
                          widget.onItemSelected!(item);
                        } else {
                          Navigator.of(context).pop(item);
                        }
                      },
                    );
                  },
                ),
              ),
            ],
          );
        }
      },
    );
  }
}