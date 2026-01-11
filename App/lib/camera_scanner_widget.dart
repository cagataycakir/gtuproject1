import 'dart:io';
import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:flutter_application_1/unrecognized_item_page.dart';

class CameraScannerWidget extends StatefulWidget {
  final Function(Map<String, dynamic>) onItemSelected;

  const CameraScannerWidget({super.key, required this.onItemSelected});

  @override
  State<CameraScannerWidget> createState() => _CameraScannerWidgetState();
}

class _CameraScannerWidgetState extends State<CameraScannerWidget> {
  CameraController? _controller;
  List<CameraDescription>? _cameras;
  bool _isInitializing = true;
  bool _isProcessing = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _initializeCamera();
  }

  Future<void> _initializeCamera() async {
    try {
      _cameras = await availableCameras();
      if (_cameras == null || _cameras!.isEmpty) {
        setState(() {
          _error = "No cameras found.";
          _isInitializing = false;
        });
        return;
      }
      _controller = CameraController(_cameras![0], ResolutionPreset.high);
      await _controller!.initialize();
    } catch (e) {
      setState(() {
        _error = "Failed to initialize camera: ${e.toString()}";
      });
    } finally {
      if (mounted) {
        setState(() {
          _isInitializing = false;
        });
      }
    }
  }

  @override
  void dispose() {
    _controller?.dispose();
    super.dispose();
  }

  Future<void> _takePictureAndScan() async {
    if (_controller == null || !_controller!.value.isInitialized || _isProcessing) {
      return;
    }

    setState(() => _isProcessing = true);

    try {
      final image = await _controller!.takePicture();
      final imageFile = File(image.path);
      final result = await uploadImageAndScan('ai', imageFile);

      if (result != null && result['id'] != null) {
        debugPrint('--- Item Detected ---');
        debugPrint('ID: ${result['id']}');
        await _showConfirmationDialog(result, imageFile);
      } else {
        if (mounted) {
          // Navigate to a page where the user can manually select the item
          Navigator.of(context).push(
            MaterialPageRoute(
              builder: (context) => UnrecognizedItemPage(
                imageFile: imageFile,
                onItemSelected: (selectedItem) {
                  Navigator.of(context).pop(); // Pop the UnrecognizedItemPage
                  widget.onItemSelected(selectedItem);
                },
              ),
            ),
          );
        }
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Failed to scan item: $e')),
        );
      }
    } finally {
      if (mounted) {
        setState(() => _isProcessing = false);
      }
    }
  }

  Future<void> _showConfirmationDialog(Map<String, dynamic> item, File imageFile) async {
    return showDialog<void>(
      context: context,
      barrierDismissible: false, // user must tap button!
      builder: (BuildContext dialogContext) {
        return AlertDialog(
          title: const Text('Item Detected'),
          content: Text('Is this a "${item['name']}"?'),
          actions: <Widget>[
            TextButton(
              child: const Text('No'),
              onPressed: () {
                Navigator.of(dialogContext).pop(); // Close the dialog
                // Navigate to manual selection page
                Navigator.of(context).push(
                  MaterialPageRoute(
                    builder: (context) => UnrecognizedItemPage(
                      imageFile: imageFile,
                      onItemSelected: (selectedItem) {
                        Navigator.of(context).pop(); // Pop the UnrecognizedItemPage
                        widget.onItemSelected(selectedItem);
                      },
                    ),
                  ),
                );
              },
            ),
            TextButton(
              child: const Text('Yes'),
              onPressed: () {
                Navigator.of(dialogContext).pop(); // Close the dialog
                widget.onItemSelected(item);
              },
            ),
          ],
        );
      },
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_isInitializing) {
      return const Center(child: CircularProgressIndicator());
    }
    if (_error != null) {
      return Center(child: Text(_error!));
    }
    return LayoutBuilder(
      builder: (BuildContext context, BoxConstraints constraints) {
        final mediaSize = Size(constraints.maxWidth, constraints.maxHeight);
        final previewAspectRatio = _controller!.value.aspectRatio;

        // Calculate the scale to cover the widget's area, "BoxFit.cover" style
        final scale = mediaSize.aspectRatio > previewAspectRatio
            ? mediaSize.aspectRatio / previewAspectRatio : 1.0;
    
        return Stack(
          alignment: Alignment.center,
          children: [
            ClipRect(
              clipper: _MediaSizeClipper(mediaSize),
              child: Transform.scale(
                scale: scale,
                alignment: Alignment.center, // Changed to center
                child: CameraPreview(_controller!),
              ),
            ),
            if (_isProcessing) const CircularProgressIndicator(),
            Positioned(
              bottom: 30,
              child: FloatingActionButton(
                onPressed: _takePictureAndScan,
                child: const Icon(Icons.camera_alt),
              ),
            ),
          ],
        );
      },
    );
  }
}

class _MediaSizeClipper extends CustomClipper<Rect> {
  final Size mediaSize;

  const _MediaSizeClipper(this.mediaSize);

  @override
  Rect getClip(Size size) {
    return Rect.fromLTWH(0, 0, mediaSize.width, mediaSize.height);
  }

  @override
  bool shouldReclip(CustomClipper<Rect> oldClipper) {
    return true;
  }
}