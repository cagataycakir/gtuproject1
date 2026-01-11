import 'package:flutter/material.dart';
import 'package:fl_chart/fl_chart.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:intl/intl.dart';
import 'package:flutter/foundation.dart';

class PriceGraphWidget extends StatefulWidget {
  final List<Map<String, dynamic>> items;
  final List<Map<String, dynamic>> vendors;

  const PriceGraphWidget({
    super.key,
    required this.items,
    required this.vendors,
  });

  @override
  State<PriceGraphWidget> createState() => _PriceGraphWidgetState();
}

class _PriceGraphWidgetState extends State<PriceGraphWidget> {
  bool _isLoading = false;
  String? _error;
  Map<String, List<dynamic>> _priceData = {};

  @override
  void initState() {
    super.initState();
    _fetchPriceData();
  }

  @override
  void didUpdateWidget(covariant PriceGraphWidget oldWidget) {
    super.didUpdateWidget(oldWidget);
    _fetchPriceData();
  }

  Future<void> _fetchPriceData() async {
    if (widget.items.isEmpty || widget.vendors.isEmpty) {
      if (mounted) {
        setState(() {
          _priceData = {};
        });
      }
      return;
    }

    if (mounted) {
      setState(() {
        _isLoading = true;
        _error = null;
      });
    }

    try {
      final itemIds = widget.items.map((e) => e['id']).join(',');
      final vendorIds = widget.vendors.map((e) => e['id']).join(',');
      final response = await makeApiCall('prices/history/?item=$itemIds&market=$vendorIds');
      if (mounted) {
        if (response is Map<String, dynamic> && response.containsKey('results')) {
          setState(() {
            _priceData = {'data': List<dynamic>.from(response['results'] ?? [])};
            _isLoading = false;
          });
        } else if (response is List) {
          setState(() {
            _priceData = {'data': List<dynamic>.from(response)};
            _isLoading = false;
          });
        } else {
          setState(() {
            _error = 'Unexpected API response format';
            _isLoading = false;
          });
        }
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _isLoading = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (widget.items.isEmpty || widget.vendors.isEmpty) {
      return const Center(child: Text('Please select at least one item and one vendor.'));
    }

    if (_isLoading) {
      return const Center(child: CircularProgressIndicator());
    }

    if (_error != null) {
      return Center(child: Text('Error: $_error'));
    }

    if (_priceData.isEmpty) {
      return const Center(child: Text('No price data available for the selection.'));
    }

    final List<LineChartBarData> lineBarsData = [];
    final List<FlSpot> allSpots = [];

    for (var item in widget.items) {
      final itemId = item['id'];
      final itemColor = item['color'] as Color? ?? Colors.blue;

      for (var vendor in widget.vendors) {
        final vendorId = vendor['id'];
        final lineType = vendor['lineType'] ?? 'solid';
        List<int>? dashArray;
        if (lineType == 'dashed') {
          dashArray = [8, 8];
        } else if (lineType == 'dotted') {
          dashArray = [2, 6];
        }
        final dataPoints = _priceData['data']!;
        final spots = dataPoints
          .where((point) => point != null && point['item'] == itemId && point['market'] == vendorId && point['timestamp'] != null && point['value'] != null)
            .map((point) {
              try {
                final dateStr = point['timestamp']?.toString();
                final priceVal = point['value'];
                if (dateStr == null || priceVal == null) {
                  throw Exception('Null timestamp or value');
                }
                final date = DateTime.parse(dateStr);
                final price = double.parse(priceVal.toString());
                return FlSpot(date.millisecondsSinceEpoch.toDouble(), price);
              } catch (e) {
                debugPrint('[PriceGraphWidget] Skipping invalid data point: $point, error: $e');
                return null;
              }
            })
            .where((spot) => spot != null)
            .cast<FlSpot>()
            .toList();

        debugPrint('Sample data: ${_priceData['data']?.take(3).toList()}');
        if (spots.isEmpty) continue;
        spots.sort((a, b) => a.x.compareTo(b.x));
        allSpots.addAll(spots);

        lineBarsData.add(
          LineChartBarData(
            spots: spots,
            isCurved: false,
            color: itemColor,
            barWidth: 3,
            isStrokeCapRound: true,
            dotData: const FlDotData(show: false),
            dashArray: dashArray,
          ),
        );
      }
    }
    allSpots.sort((a, b) => a.x.compareTo(b.x));

    return SizedBox(
      height: 300,
      child: LineChart(
        LineChartData(
          lineBarsData: lineBarsData,
          titlesData: FlTitlesData(
            bottomTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 60,
                interval: _getInterval(allSpots),
                getTitlesWidget: (value, meta) {
                  final date = DateTime.fromMillisecondsSinceEpoch(value.toInt());
                  return SideTitleWidget(
                    axisSide: meta.axisSide,
                    space: 8.0,
                    child: Text(
                      DateFormat.Md().format(date),
                      style: const TextStyle(fontSize: 10),
                    ),
                  );
                },
              ),
            ),
            rightTitles: AxisTitles(
              sideTitles: SideTitles(
                showTitles: true,
                reservedSize: 40,
                getTitlesWidget: (value, meta) {
                  return SideTitleWidget(
                    axisSide: meta.axisSide,
                    space: 4.0,
                    child: Text(value.toStringAsFixed(2),
                        style: const TextStyle(fontSize: 10)),
                  );
                },
              ),
            ),
            topTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
            leftTitles: const AxisTitles(sideTitles: SideTitles(showTitles: false)),
          ),
        ),
      ),
    );
  }

  double _getInterval(List<FlSpot> spots) {
    if (spots.length < 2) {
      return 86400000; // One day in milliseconds
    }
    final minX = spots.first.x;
    final maxX = spots.last.x;
    final range = maxX - minX;
    if (range == 0) {
      return 86400000; // If there's no range, default to one day to avoid division by zero.
    }
    // Aim for about 4 labels
    final interval = (range / 3).ceilToDouble();
    return interval > 0 ? interval : 86400000;
  }
}