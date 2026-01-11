import 'dart:io';
import 'dart:ui' as ui;
import 'package:collection/collection.dart';
import 'package:flutter/material.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:flutter_application_1/item_selector_page.dart';

typedef BoundingBox = ({Rect rect, int itemId, String itemName, UniqueKey id, Color color});

enum _InteractionMode {
  none,
  drawing,
  dragging,
  resizing,
}

enum _ResizeHandle {
  none,
  topLeft,
  topRight,
  bottomLeft,
  bottomRight,
}

class LabelingWidget extends StatefulWidget {
  final File imageFile;
  final VoidCallback onRetake;
  final Future<void> Function(List<Map<String, dynamic>> labels) onUpload;
  final Map<String, dynamic>? initialItem;
  final List<Map<String, dynamic>>? initialItems;
  final ValueChanged<List<Map<String, dynamic>>>? onItemsChanged;
  final ({int id, String name, Color color})? initialSelectedItem;
  final ValueChanged<({int id, String name, Color color})?>? onSelectedItemChanged;
  const LabelingWidget({
    super.key,
    required this.imageFile,
    required this.onRetake,
    required this.onUpload,
    this.initialItem,
    this.initialItems,
    this.onItemsChanged,
    this.initialSelectedItem,
    this.onSelectedItemChanged,
  });

  @override
  State<LabelingWidget> createState() => _LabelingWidgetState();
}

class _LabelingWidgetState extends State<LabelingWidget> {
  // Data state
  List<Map<String, dynamic>> _items = []; // Stores available labels
  List<BoundingBox> _boundingBoxes = []; // Stores all drawn bounding boxes
  ({int id, String name, Color color})? _selectedItem; // The currently selected label for drawing
  BoundingBox? _selectedBoxForEditing; // The bounding box currently being dragged/resized
  Rect? _lastInteractedRect; // Stores the rect of the last created/modified box

  // Drawing state
  Rect? _currentDrawingRect;
  Offset? _startPan;

  // Interaction state
  _InteractionMode _interactionMode = _InteractionMode.none;
  Offset? _initialInteractionPoint; // Point where drag/resize started
  _ResizeHandle _activeResizeHandle = _ResizeHandle.none;
  Rect? _initialRectForEditing; // Initial rect of the box being edited

  // UI and gesture state
  final TransformationController _transformationController =
      TransformationController();
  ui.Image? _decodedImage;
  bool _isLoading = true;

  @override
  void initState() {
    super.initState();
    _initializeWidgetState();
  }

  Future<void> _initializeWidgetState() async {
    try {
      if (widget.initialItems != null) {
        _items = List<Map<String, dynamic>>.from(widget.initialItems!);
        _selectedItem = widget.initialSelectedItem;
      }

      final decodedImage =
          await decodeImageFromList(await widget.imageFile.readAsBytes());

      if (widget.initialItem != null) {
        final randomColor =
            Colors.primaries[_items.length % Colors.primaries.length];
        final itemWithColor = {
          ...widget.initialItem!,
          'color': randomColor.value,
        };
        if (!_items.any((item) => item['id'] == itemWithColor['id'])) {
          _items.add(itemWithColor);
          _selectedItem = (
            id: itemWithColor['id'],
            name: itemWithColor['name'],
            color: randomColor
          );
          widget.onSelectedItemChanged?.call(_selectedItem);
        }
      }

      if (mounted) {
        setState(() {
          _decodedImage = decodedImage;
          _isLoading = false;
        });
      }
    } catch (e) {
      debugPrint("Error decoding image: $e");
      if (mounted) {
        setState(() {
          _isLoading = false;
        });
      }
    }
  }
  

  @override
  void dispose() {
    _transformationController.dispose();
    super.dispose();
  }

  Offset _toImageCoordinates(Offset localPosition) {
    return _transformationController.toScene(localPosition);
  }

  // Handles the start of a pan gesture for drawing, dragging, or resizing
  void _onPanStart(DragStartDetails details) {
    _initialInteractionPoint = _toImageCoordinates(details.localPosition);
    if (_interactionMode == _InteractionMode.drawing) {
      // If we are already in drawing mode (from a double tap),
      // just set the initial point for the drag.
      _startPan = _toImageCoordinates(details.localPosition);
      _currentDrawingRect = Rect.fromPoints(_startPan!, _startPan!);
      return;
    }

    final imageCoordinates = _initialInteractionPoint!;

    // Check if tapping on an existing box or its resize handle
    for (final box in _boundingBoxes.reversed) {
      final scale = _transformationController.value.getMaxScaleOnAxis();
      // Iterate in reverse to select top-most box if overlapping
      const double handleScreenSize = 48.0; // Increased handle size for easier interaction
      final double handleImageSize = handleScreenSize / scale;

      final handles = {
        _ResizeHandle.topLeft: Rect.fromCenter(center: box.rect.topLeft, width: handleImageSize, height: handleImageSize),
        _ResizeHandle.topRight: Rect.fromCenter(center: box.rect.topRight, width: handleImageSize, height: handleImageSize),
        _ResizeHandle.bottomLeft: Rect.fromCenter(center: box.rect.bottomLeft, width: handleImageSize, height: handleImageSize),
        _ResizeHandle.bottomRight: Rect.fromCenter(center: box.rect.bottomRight, width: handleImageSize, height: handleImageSize),
      };

      for (final entry in handles.entries) {
        if (entry.value.contains(imageCoordinates)) {
          setState(() {
            _selectedBoxForEditing = box;
            _interactionMode = _InteractionMode.resizing;
            _activeResizeHandle = entry.key;
            _initialInteractionPoint = imageCoordinates;
            _initialRectForEditing = box.rect;
            _lastInteractedRect = box.rect;
          });
          return;
        }
      }

      if (box.rect.contains(imageCoordinates)) {
        setState(() {
          _selectedBoxForEditing = box;
          _interactionMode = _InteractionMode.dragging;
          _initialInteractionPoint = imageCoordinates;
          _initialRectForEditing = box.rect;
          _lastInteractedRect = box.rect; // Update last interacted rect
        });
        return;
      }
    }

    // If no box was selected, clear any previous selection
    setState(() {
      _selectedBoxForEditing = null;
      _interactionMode = _InteractionMode.none; // Reset interaction mode
      _lastInteractedRect = null; // Clear last interacted rect if no box is selected
    });
  }

  Rect _clampRect(Rect rect, Rect bounds) {
    double left = rect.left.clamp(bounds.left, bounds.right);
    double top = rect.top.clamp(bounds.top, bounds.bottom);
    double right = rect.right.clamp(bounds.left, bounds.right);
    double bottom = rect.bottom.clamp(bounds.top, bounds.bottom);

    // Ensure left < right and top < bottom after clamping
    if (left > right) left = right;
    if (top > bottom) top = bottom;

    return Rect.fromLTRB(left, top, right, bottom);
  }

  // Handles updates during a pan gesture
  void _onPanUpdate(DragUpdateDetails details) {
    if (_initialInteractionPoint == null) {
      return; // Should not happen, but as a safeguard.
    }

    final currentImageCoordinates = _toImageCoordinates(details.localPosition);
    if (_decodedImage == null) return;
    final imageBounds = Rect.fromLTWH(0, 0, _decodedImage!.width.toDouble(),
        _decodedImage!.height.toDouble());

    final delta = currentImageCoordinates - _initialInteractionPoint!;

    if (_interactionMode == _InteractionMode.drawing) {
      if (_startPan != null) {
        setState(() {
          _currentDrawingRect = Rect.fromPoints(_startPan!, currentImageCoordinates);
        });
      }
    } else if (_interactionMode == _InteractionMode.dragging && _selectedBoxForEditing != null) {
      setState(() {
        final translatedRect = _initialRectForEditing!.translate(delta.dx, delta.dy);
        final newRect = _clampRect(translatedRect, imageBounds);
        _boundingBoxes = _boundingBoxes.map((box) {
          if (box.id == _selectedBoxForEditing!.id) {
            return (rect: newRect, itemId: box.itemId, itemName: box.itemName, id: box.id, color: box.color);
          }
          return box;
        }).toList();
        _selectedBoxForEditing = _boundingBoxes.firstWhere((box) => box.id == _selectedBoxForEditing!.id);
      });
    } else if (_interactionMode == _InteractionMode.resizing && _selectedBoxForEditing != null) {
      setState(() {
        double left = _initialRectForEditing!.left;
        double top = _initialRectForEditing!.top;
        double right = _initialRectForEditing!.right;
        double bottom = _initialRectForEditing!.bottom;

        switch (_activeResizeHandle) {
          case _ResizeHandle.topLeft:
            left += delta.dx;
            top += delta.dy;
            break;
          case _ResizeHandle.topRight:
            right += delta.dx;
            top += delta.dy;
            break;
          case _ResizeHandle.bottomLeft:
            left += delta.dx;
            bottom += delta.dy;
            break;
          case _ResizeHandle.bottomRight:
            right += delta.dx;
            bottom += delta.dy;
            break;
          case _ResizeHandle.none:
            break;
        }

        final newRect = _clampRect(Rect.fromLTRB(left, top, right, bottom), imageBounds);

        _boundingBoxes = _boundingBoxes.map((box) {
          if (box.id == _selectedBoxForEditing!.id) {
            return (rect: newRect, itemId: box.itemId, itemName: box.itemName, id: box.id, color: box.color);
          }
          return box;
        }).toList();
        _selectedBoxForEditing = _boundingBoxes.firstWhere((box) => box.id == _selectedBoxForEditing!.id);
      });
    }
  }

  // Handles the end of a pan gesture
  void _onPanEnd(DragEndDetails details) {
    if (_interactionMode == _InteractionMode.drawing) {
      if (_startPan != null && _currentDrawingRect != null && _selectedItem != null) {
        // To prevent tiny accidental boxes, check absolute width/height
        if (_currentDrawingRect!.width.abs() > 5 && _currentDrawingRect!.height.abs() > 5) {
          final normalizedRect = Rect.fromLTRB(
            _currentDrawingRect!.left < _currentDrawingRect!.right ? _currentDrawingRect!.left : _currentDrawingRect!.right,
            _currentDrawingRect!.top < _currentDrawingRect!.bottom ? _currentDrawingRect!.top : _currentDrawingRect!.bottom,
            _currentDrawingRect!.left < _currentDrawingRect!.right ? _currentDrawingRect!.right : _currentDrawingRect!.left,
            _currentDrawingRect!.top < _currentDrawingRect!.bottom ? _currentDrawingRect!.bottom : _currentDrawingRect!.top,
          );
          _boundingBoxes.add((
              rect: normalizedRect,
              itemId: _selectedItem!.id,
              itemName: _selectedItem!.name,
              id: UniqueKey(),
              color: _selectedItem!.color,
          ));
          _lastInteractedRect = normalizedRect;
        }
      }
    } else if (_interactionMode == _InteractionMode.dragging || _interactionMode == _InteractionMode.resizing) {
      if (_selectedBoxForEditing != null) {
        _lastInteractedRect = _selectedBoxForEditing!.rect;
      }
    }

    setState(() {
      _currentDrawingRect = null;
      _startPan = null;
      // Keep _selectedBoxForEditing to know which box was last interacted with
      _interactionMode = _InteractionMode.none; // Reset interaction mode
      _activeResizeHandle = _ResizeHandle.none;
      _initialInteractionPoint = null;
      _initialRectForEditing = null;
    });
  }

  void _handleUpload() {
    if (_decodedImage == null) return;

    final labels = _boundingBoxes.map((box) {
      // The InteractiveViewer might not fill the whole screen, and the image inside
      // might be centered. We need to account for the offset of the image itself
      // within the InteractiveViewer's child.
      final Size screenSize = context.size ?? Size.zero;
      final Size imageSize = Size(_decodedImage!.width.toDouble(), _decodedImage!.height.toDouble());
      final FittedSizes fittedSizes = applyBoxFit(BoxFit.contain, imageSize, screenSize);
      final Size renderedImageSize = fittedSizes.destination; // This is the true size of the image on screen

      debugPrint("--- Bounding Box Transformation ---");
      debugPrint("Original Image Size: $imageSize");
      debugPrint("Screen/Widget Size: $screenSize");
      debugPrint("Rendered Image Size: $renderedImageSize");

      // This is the offset of the rendered image within the screen space (letterboxing)
      final double dx = (screenSize.width - renderedImageSize.width) / 2.0;
      final double dy = (screenSize.height - renderedImageSize.height) / 2.0;

      // Scale the box coordinates from the rendered image space to the original image space.
      final double scaleX = imageSize.width / renderedImageSize.width;
      final double scaleY = imageSize.height / renderedImageSize.height;

      debugPrint("Scale factors (scaleX, scaleY): ($scaleX, $scaleY)");
      debugPrint("Box drawn at (in view coordinates): ${box.rect}");

      final normalizedRect = Rect.fromLTRB(
        ((box.rect.left - dx) * scaleX).clamp(0.0, imageSize.width),
        ((box.rect.top - dy) * scaleY).clamp(0.0, imageSize.height),
        ((box.rect.right - dx) * scaleX).clamp(0.0, imageSize.width),
        ((box.rect.bottom - dy) * scaleY).clamp(0.0, imageSize.height),
      );

      debugPrint("Box transformed to (in image coordinates): $normalizedRect");
      debugPrint("------------------------------------");
      return {
        'item_id': box.itemId,
        'x_min': normalizedRect.left.round(),
        'y_min': normalizedRect.top.round(),
        'x_max': normalizedRect.right.round(),
        'y_max': normalizedRect.bottom.round(),
      };
    }).toList();

    if (labels.isEmpty) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('Please add at least one bounding box before uploading.'),
        backgroundColor: Colors.red,
      ));
      return;
    }

    widget.onUpload(labels);
  }

  void _showLabelMenu() {
    showModalBottomSheet(
      context: context,
      builder: (context) {
        return StatefulBuilder(
          builder: (BuildContext context, StateSetter setModalState) {
            return ListView(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(16.0, 16.0, 16.0, 8.0),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Text('Select a Label to Draw',
                          style: Theme.of(context).textTheme.titleLarge),
                      IconButton(
                        icon: const Icon(Icons.add_circle_outline),
                        onPressed: () async {
                          final selectedItem = await Navigator.of(context).push<Map<String, dynamic>>(
                            MaterialPageRoute(
                              builder: (context) => Scaffold(
                                appBar: AppBar(title: const Text('Select an Item')),
                                body: const ItemSelectorPage(),
                              ),
                            ),
                          );

                          if (selectedItem != null) {
                            setModalState(() {
                              // Avoid adding duplicates
                              if (!_items.any((item) => item['id'] == selectedItem['id'])) {
                                // Assign a random color when adding a new item
                                final randomColor = Colors.primaries[
                                    _items.length % Colors.primaries.length]; // Simple color assignment
                                _items.add({
                                  ...selectedItem,
                                  'color': randomColor.value, // Store color as int
                                });
                                widget.onItemsChanged?.call(_items);
                              }
                            });
                          }
                        },
                      ),
                    ],
                  ),
                ),
                ..._items.map((item) {
                  final int itemId = item['id'];
                  final String itemName = item['name'];
                  final Color itemColor = Color(item['color']); // Retrieve color
                  final boxesForThisItem =
                      _boundingBoxes.where((box) => box.itemId == itemId);

                  return ExpansionTile(
                    title: Row(
                      children: [
                        Expanded(child: Text(itemName)),
                        IconButton(
                          icon: const Icon(Icons.delete_forever_outlined),
                          color: Colors.red[400],
                          tooltip: 'Remove this label and all its boxes',
                          onPressed: () {
                            setState(() {
                              _items.removeWhere((i) => i['id'] == itemId);
                              _boundingBoxes.removeWhere((b) => b.itemId == itemId);
                              if (_selectedItem?.id == itemId) {
                                _selectedItem = null;
                                widget.onSelectedItemChanged?.call(null);
                              }
                              widget.onItemsChanged?.call(_items);
                            });
                            setModalState(() {});
                          },
                        ),
                      ],
                    ),
                    leading: Radio<int>(
                      value: itemId,
                      groupValue: _selectedItem?.id,
                      onChanged: (int? value) {
                        setState(() {
                          _selectedItem = (id: value!, name: itemName, color: itemColor); // Store color
                          // When a new label is selected for drawing,
                          // clear the editing selection.
                          _selectedBoxForEditing = null;
                        });
                        widget.onSelectedItemChanged?.call((id: value!, name: itemName, color: itemColor));
                        setModalState(() {});
                        Navigator.pop(context);
                      },
                    ),
                    children: boxesForThisItem.map((box) {
                      return ListTile(
                        tileColor: _selectedBoxForEditing?.id == box.id
                            ? Theme.of(context).highlightColor
                            : null,
                        title: Text('Box #${box.id.hashCode.toRadixString(16).substring(0, 5)}'),
                        trailing: IconButton(
                          icon: const Icon(Icons.delete_outline, color: Colors.red),
                          onPressed: () {
                            setState(() {
                              _boundingBoxes = _boundingBoxes.where((b) => b.id != box.id).toList();
                            });
                            setModalState(() {});
                          },
                        ),
                      );
                    }).toList(),
                  );
                }),
              ],
            );
          },
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_isLoading) {
      return const Scaffold(body: Center(child: CircularProgressIndicator()));
    }

    return Scaffold(
      body: Stack(
        children: [
          // Layer 1: The zoomable/pannable image
          InteractiveViewer(
            transformationController: _transformationController,
            minScale: 0.5,
            maxScale: 4.0,
            child: Center(child: Image.file(widget.imageFile)),
            onInteractionEnd: (details) {
              // This is a good place to rebuild the state if needed,
              // for example to update UI elements based on the current zoom/pan.
              setState(() {});
            },
          ),
          // Layer 2: The gesture detector and painter overlay
          Listener(
            child: GestureDetector(
              onPanStart: _onPanStart,
              onPanUpdate: _onPanUpdate,
              onPanEnd: _onPanEnd,
              onDoubleTapDown: (details) {
                if (_selectedItem == null) {
                  ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
                    content: Text('Please select a label first.'),
                    backgroundColor: Colors.orange,
                  ));
                  return;
                }
                setState(() {
                  _interactionMode = _InteractionMode.drawing;
                  _startPan = _toImageCoordinates(details.localPosition);
                  _currentDrawingRect = Rect.fromPoints(_startPan!, _startPan!);
                });
              },
              child: CustomPaint(
                painter: BoundingBoxPainter(
                  image: _decodedImage,
                  boxes: _boundingBoxes,
                  currentRect: _currentDrawingRect,
                  transform: _transformationController.value,
                  selectedBoxId: _selectedBoxForEditing?.id,
                ),
                child: Container(color: Colors.transparent), // Ensures the painter covers the area
              ),
            ),
          ),
        ],
      ),
      floatingActionButton: Row(
        mainAxisAlignment: MainAxisAlignment.spaceEvenly,
        children: [
          FloatingActionButton(
            onPressed: widget.onRetake,
            heroTag: "retakePhoto",
            child: const Icon(Icons.arrow_back),
          ),
          FloatingActionButton(
            onPressed: _showLabelMenu,
            heroTag: "labelMenu",
            child: const Icon(Icons.label),
          ),
          FloatingActionButton.extended(
            onPressed: _handleUpload,
            heroTag: "uploadImage",
            label: const Text("Upload"),
            icon: const Icon(Icons.cloud_upload),
          ),
        ],
      ),
      floatingActionButtonLocation: FloatingActionButtonLocation.centerFloat,
    );
  }
}

class BoundingBoxPainter extends CustomPainter {
  final ui.Image? image;
  final List<BoundingBox> boxes;
  final Rect? currentRect;
  final Matrix4 transform;
  final UniqueKey? selectedBoxId; // New field for selected box ID

  BoundingBoxPainter({
    required this.image,
    required this.boxes,
    this.currentRect,
    required this.transform,
    this.selectedBoxId,
  });

  @override
  void paint(Canvas canvas, Size size) {
    if (image == null) return;

    // This is the crucial part: apply the InteractiveViewer's transformation to our canvas
    canvas.transform(transform.storage);

    final scale = transform.getMaxScaleOnAxis();
    final strokeWidth = 2.0 / scale;
    const double handleScreenSize = 24.0; // Size of the resize handle in screen pixels
    final double handleImageSize = handleScreenSize / scale; // Size of the handle in image pixels

    final paint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = strokeWidth;
    
    final fillPaint = Paint()
      ..style = PaintingStyle.fill;

    // Draw saved boxes
    for (final box in boxes) {
      final isSelected = box.id == selectedBoxId;
      paint.color = isSelected ? box.color.withOpacity(0.7) : box.color; // Slightly different color for selected
      canvas.drawRect(box.rect, paint);

      if (isSelected) {
        fillPaint.color = Colors.white.withOpacity(0.8);
        paint.color = Colors.blue; // Handle border color

        final handles = [
          box.rect.topLeft,
          box.rect.topRight,
          box.rect.bottomLeft,
          box.rect.bottomRight,
        ];

        for (final offset in handles) {
          final handleRect = Rect.fromCenter(center: offset, width: handleImageSize, height: handleImageSize);
          canvas.drawRect(handleRect, fillPaint);
          canvas.drawRect(handleRect, paint);
        }
      }
    }

    // Draw the rectangle currently being drawn
    if (currentRect != null) {
      paint.color = Colors.red.withOpacity(0.8);
      canvas.drawRect(currentRect!, paint);
    }
  }
  @override
  bool shouldRepaint(covariant BoundingBoxPainter oldDelegate) {
    return oldDelegate.boxes != boxes || // Check if the list instance has changed
        oldDelegate.currentRect != currentRect ||
        oldDelegate.transform != transform ||
        oldDelegate.image != image ||
        oldDelegate.selectedBoxId != selectedBoxId; // Repaint if selected box changes
  }
}