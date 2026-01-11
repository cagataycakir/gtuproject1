import 'dart:io';
import 'package:camera/camera.dart';
import 'package:flutter/material.dart';
import 'package:flutter_application_1/api_service.dart';
import 'package:flutter_application_1/labeling_widget.dart';

class ContributorPage extends StatefulWidget {
  const ContributorPage({super.key});

  @override
  State<ContributorPage> createState() => _ContributorPageState();
}
class _ContributorPageState extends State<ContributorPage> with WidgetsBindingObserver {
  CameraController? _cameraController;
  Future<void>? _initializeControllerFuture;
  File? _imageFile;
  List<Map<String, dynamic>> _items = [];
  ({int id, String name, Color color})? _selectedItem;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    // Initialize camera only if the widget is already mounted and visible
    if (WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed) {
      _initializeCamera();
    }
  }

  Future<void> _initializeCamera() async {
    // If the controller is already being initialized, don't do it again.
    if (_initializeControllerFuture != null) return;

    final cameras = await availableCameras();
    if (cameras.isEmpty) {
      debugPrint("No cameras available");
      return;
    }
    final firstCamera = cameras.first;
    _cameraController = CameraController(firstCamera, ResolutionPreset.high);
    _initializeControllerFuture = _cameraController!.initialize();
    if (mounted) {
      setState(() {});
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _cameraController?.dispose();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    super.didChangeAppLifecycleState(state);
    // App state changed before camera initialized.
    if (_cameraController == null || !_cameraController!.value.isInitialized) {
      if (state == AppLifecycleState.resumed) {
        _initializeCamera();
      }
    }
  }

  Future<void> _takePicture() async {
    try {
      await _initializeControllerFuture;
      if (!_cameraController!.value.isInitialized) return;

      final image = await _cameraController!.takePicture();

      setState(() {
        _imageFile = File(image.path);
      });
    } catch (e) {
      debugPrint("Error taking picture: $e");
    }
  }

  Future<void> _uploadImage(List<Map<String, dynamic>> labels) async {
    if (_imageFile == null) {
      ScaffoldMessenger.of(context).showSnackBar(const SnackBar(
        content: Text('Please take a picture first.'),
        backgroundColor: Colors.red,
      ));
      return;
    }

    try {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Uploading image...')),
      );

      await uploadImageWithLabels('trainingimages/', _imageFile!, labels);

      if (mounted) {
        ScaffoldMessenger.of(context).removeCurrentSnackBar();
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(
              content: Text('Upload successful!'),
              backgroundColor: Colors.green),
        );
        _resetToCamera();
      }
    } catch (e) {
      debugPrint("Failed to upload image: $e");
      if (mounted) {
        ScaffoldMessenger.of(context).removeCurrentSnackBar();
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(
              content: Text('Upload failed: $e'), backgroundColor: Colors.red),
        );
      }
    }
  }

  void _resetToCamera() {
    setState(() {
      _imageFile = null;
    });
  }

  @override
  Widget build(BuildContext context) {
    // State 1: Show camera preview if no image has been taken
    if (_imageFile == null) {
      return Scaffold(
        body: FutureBuilder<void>(
          future: _initializeControllerFuture,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.done &&
                _cameraController != null &&
                _cameraController!.value.isInitialized) {
              // Get screen size to calculate the scale needed.
              final size = MediaQuery.of(context).size;
              // Calculate the scale to cover the screen.
              var scale = size.aspectRatio * _cameraController!.value.aspectRatio;

              // to prevent scaling down, we want to fill the screen
              if (scale < 1) scale = 1 / scale;

              return Center(
                child: Transform.scale(
                    scale: scale, child: CameraPreview(_cameraController!)),
              );
            } else {
              return const Center(child: CircularProgressIndicator());
            }
          },
        ),
        floatingActionButton: FloatingActionButton(
          onPressed: _takePicture,
          child: const Icon(Icons.camera_alt),
        ),
        floatingActionButtonLocation: FloatingActionButtonLocation.centerFloat,
      );
    }

    // State 2: Show the taken image in a viewfinder
    return LabelingWidget(
      imageFile: _imageFile!,
      onRetake: _resetToCamera,
      onUpload: _uploadImage,
      initialItems: _items,
      initialSelectedItem: _selectedItem,
      onItemsChanged: (updatedItems) {
        setState(() {
          _items = updatedItems;
        });
      },
      onSelectedItemChanged: (selectedItem) {
        setState(() {
          _selectedItem = selectedItem;
        });
      },
    );
  }
}