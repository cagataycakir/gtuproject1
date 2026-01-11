import 'package:flutter/material.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:flutter_application_1/addprice_page.dart';
import 'dart:async';

class ItemListPage extends StatefulWidget {
  const ItemListPage({super.key});

  @override
  State<ItemListPage> createState() => _ItemListPageState();
}

class _ItemListPageState extends State<ItemListPage> {
  final ScrollController _scrollController = ScrollController();
  final TextEditingController _searchController = TextEditingController();

  final List<dynamic> _items = [];
  int _currentPage = 1;
  bool _isLoading = false;
  bool _hasMore = true;
  String _searchQuery = '';
  Timer? _debounce;
  String? _error;

  @override
  void initState() {
    super.initState();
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
        // Handle paginated response from Django REST Framework
        if (response is Map<String, dynamic> && response.containsKey('results')) {
          final List newItems = response['results'] as List;
          if (newItems.isNotEmpty) {
            _items.addAll(newItems);
            _currentPage++;
          }
          // Check if there's a next page to determine if there's more data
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
    return Column(
      children: [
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
                onTap: () => Navigator.push(
                  context,
                  MaterialPageRoute(
                    // Pass the selected item to the AddPricePage
                    builder: (context) => AddPricePage(item: item),
                  ),
                ),
              );
            },
          ),
        ),
      ],
    );
  }
}