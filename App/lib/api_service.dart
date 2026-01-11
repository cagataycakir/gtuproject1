import 'package:http/http.dart' as http;
import 'dart:convert';
import 'dart:io';
import 'package:flutter/material.dart';

/// The base URL for the API.
const String _baseUrl = 'http://192.168.0.4:8000/api';

/// Makes an API call to the specified [endpoint].
///
/// [method] can be 'GET', 'POST', etc.
/// [body] is the request body for methods like 'POST'.
/// Throws an [Exception] if the request fails.
/// Returns the decoded JSON response as a `dynamic` type.
Future<dynamic> makeApiCall(
  String endpoint, {
  String method = 'GET',
  Map<String, dynamic>? body,
}) async {
  final Uri url = Uri.parse('$_baseUrl/$endpoint');
  http.Response response;

  try {
    final headers = {'Content-Type': 'application/json; charset=UTF-8'};
    const timeout = Duration(seconds: 10);
    final encodedBody = body != null ? jsonEncode(body) : null;

    switch (method.toUpperCase()) {
      case 'POST':
        response = await http.post(url, headers: headers, body: encodedBody).timeout(timeout);
        break;
      case 'PUT':
        response = await http.put(url, headers: headers, body: encodedBody).timeout(timeout);
        break;
      case 'GET':
      default:
        response = await http.get(url).timeout(timeout);
        break;
    }

    if (response.statusCode >= 200 && response.statusCode < 300) {
      // If the server returns a successful response, parse the JSON if present.
      if (response.body.isNotEmpty) {
        return jsonDecode(utf8.decode(response.bodyBytes));
      }
      return null; // Return null for success responses with no body (e.g., 204 No Content)
    } else {
      // If the server did not return a successful response, throw an exception.
      throw Exception('Failed API call to $endpoint. Status: ${response.statusCode}, Body: ${response.body}');
    }
  } catch (e) {
    // Catch any other exceptions, like network errors.
    throw Exception('Failed to connect to the API at $endpoint: $e');
  }
}

/// Uploads an image to the specified [endpoint] for scanning.
Future<dynamic> uploadImageAndScan(String endpoint, File? imageFile) async {
  final Uri url = Uri.parse('$_baseUrl/$endpoint');
  debugPrint('Attempting to send request to: $url');
  try {
    http.Response response;

    if (imageFile != null) {
      final request = http.MultipartRequest('POST', url);
      request.files.add(
        await http.MultipartFile.fromPath(
          'image', // This 'image' field name should match your backend API
          imageFile.path,
        ),
      );

      final streamedResponse = await request.send().timeout(const Duration(seconds: 10));
      response = await http.Response.fromStream(streamedResponse).timeout(const Duration(seconds: 10));
    } else {
      // For debugging: send a POST request with an empty body if no file is provided.
      final headers = {'Content-Type': 'application/json; charset=UTF-8'};
      response = await http.post(url, headers: headers, body: jsonEncode({})).timeout(const Duration(seconds: 10));
    }

    if (response.statusCode >= 200 && response.statusCode < 300) {
      if (response.body.isNotEmpty) {
        return jsonDecode(utf8.decode(response.bodyBytes));
      }
      return null;
    } else {
      throw Exception(
          'Failed API call to $endpoint. Status: ${response.statusCode}, Body: ${response.body}');
    }
  } catch (e) {
    debugPrint('Error in uploadImageAndScan: $e');
    throw Exception('Failed to connect to the API at $endpoint: $e');
  }
}

/// Uploads an image and associated labels for dataset contribution.
Future<dynamic> uploadImageWithLabels(
    String endpoint, File imageFile, List<Map<String, dynamic>> labels) async {
  final Uri url = Uri.parse('$_baseUrl/$endpoint');
  debugPrint('Attempting to send request to: $url');
  try {
    final request = http.MultipartRequest('POST', url);

    // Add the image file
    request.files.add(
      await http.MultipartFile.fromPath(
        'image', // field name for the image
        imageFile.path,
      ),
    );

    // Add the labels as a JSON string
    request.fields['labels'] = jsonEncode(labels);

    final streamedResponse = await request.send().timeout(const Duration(seconds: 30));
    final response = await http.Response.fromStream(streamedResponse).timeout(const Duration(seconds: 30));

    if (response.statusCode >= 200 && response.statusCode < 300) {
      return response.body.isNotEmpty ? jsonDecode(utf8.decode(response.bodyBytes)) : null;
    } else {
      throw Exception('Failed API call to $endpoint. Status: ${response.statusCode}, Body: ${response.body}');
    }
  } catch (e) {
    debugPrint('Error in uploadImageWithLabels: $e');
    throw Exception('Failed to connect to the API at $endpoint: $e');
  }
}