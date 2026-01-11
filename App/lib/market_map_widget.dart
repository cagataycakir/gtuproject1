import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:geocoding/geocoding.dart';
import 'package:geolocator/geolocator.dart';
import 'package:latlong2/latlong.dart';

class MarketMapWidget extends StatefulWidget {
  final Function(Map<String, dynamic>) onMarketTap;

  const MarketMapWidget({super.key, required this.onMarketTap});

  @override
  State<MarketMapWidget> createState() => _MarketMapWidgetState();
}

class _MarketMapWidgetState extends State<MarketMapWidget> {
  final MapController _mapController = MapController();
  final List<Marker> _markers = [];
  bool _isLoading = true;
  String? _error;
  Position? _currentPosition;

  @override
  void initState() {
    super.initState();
    _getCurrentLocationAndFetchMarkets();
  }

  @override
  void dispose() {
    _mapController.dispose();
    super.dispose();
  }

  Future<void> _getCurrentLocationAndFetchMarkets() async {
    setState(() {
      _isLoading = true;
      _error = null;
    });

    try {
      bool serviceEnabled = await Geolocator.isLocationServiceEnabled();
      if (!serviceEnabled) throw Exception('Location services are disabled.');

      LocationPermission permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
        if (permission == LocationPermission.denied) {
          throw Exception('Location permissions are denied.');
        }
      }

      if (permission == LocationPermission.deniedForever) {
        throw Exception('Location permissions are permanently denied.');
      }

      final position = await Geolocator.getCurrentPosition();
      setState(() {
        _currentPosition = position;
      });

      if (mounted) {
        _mapController.move(LatLng(position.latitude, position.longitude), 19.0);
        await _fetchMarkets(position.latitude, position.longitude);
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    } finally {
      if (mounted) setState(() => _isLoading = false);
    }
  }

  Future<void> _fetchMarkets(double lat, double lon) async {
    try {
      final response = await makeApiCall('markets/?lat=$lat&lon=$lon');
      if (mounted && response is Map<String, dynamic> && response.containsKey('results')) {
        final List newMarkets = response['results'] as List;
        if (newMarkets.isNotEmpty) {
          await _geocodeAndCreateMarkers(newMarkets.cast<Map<String, dynamic>>());
        }
      }
    } catch (e) {
      if (mounted) setState(() => _error = e.toString());
    }
  }

  Future<void> _geocodeAndCreateMarkers(List<Map<String, dynamic>> markets) async {
    for (var market in markets) {
      double? lat = double.tryParse(market['latitude']?.toString() ?? '');
      double? lon = double.tryParse(market['longitude']?.toString() ?? '');

      if (lat != null && lon != null) {
        _addMarker(LatLng(lat, lon), market);
      } else if (market['address'] != null) {
        try {
          List<Location> locations = await locationFromAddress(market['address']);
          if (locations.isNotEmpty) {
            _addMarker(LatLng(locations.first.latitude, locations.first.longitude), market);
          }
        } catch (e) {
          // Geocoding failed, skip marker
        }
      }
    }
    if (mounted) setState(() {});
  }

  void _addMarker(LatLng point, Map<String, dynamic> market) {
    _markers.add(
      Marker(
        point: point,
        child: GestureDetector(
          onTap: () => widget.onMarketTap(market),
          child: const Icon(Icons.location_pin, color: Colors.red, size: 30.0),
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        FlutterMap(
          mapController: _mapController,
          options: MapOptions(
            initialCenter: _currentPosition != null
                ? LatLng(_currentPosition!.latitude, _currentPosition!.longitude)
                : const LatLng(41.0082, 28.9784), // Fallback
            initialZoom: 16,
            interactionOptions: const InteractionOptions(
              flags: InteractiveFlag.all & ~InteractiveFlag.rotate,
            ),
          ),
          children: [
            TileLayer(
              urlTemplate: 'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
              userAgentPackageName: 'com.example.flutter_application_1',
            ),
            MarkerLayer(markers: [
              if (_currentPosition != null)
                Marker(
                  point: LatLng(_currentPosition!.latitude, _currentPosition!.longitude),
                  child: const Icon(Icons.my_location, color: Colors.blue, size: 30.0),
                ),
              ..._markers,
            ]),
          ],
        ),
        if (_isLoading) const Center(child: CircularProgressIndicator()),
        if (_error != null)
          Positioned(
            top: 0, left: 0, right: 0,
            child: Material(
              color: Colors.red.withValues(alpha: 0.8),
              child: Padding(padding: const EdgeInsets.all(8.0), child: Text(_error!, style: const TextStyle(color: Colors.white), textAlign: TextAlign.center)),
            ),
          ),
      ],
    );
  }
}