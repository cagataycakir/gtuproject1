from rest_framework import viewsets
from rest_framework import filters
import json
from rest_framework.decorators import action
from rest_framework.response import Response 
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework import status, views
from django.db.models import F, ExpressionWrapper, FloatField
from django.conf import settings
from .models import Category, MarketChain, Item, Market, Price, TrainingImage
from .serializers import (
    CategorySerializer,
    MarketChainSerializer,
    ItemSerializer,
    MarketSerializer,
    PriceSerializer,
    TrainingImageSerializer,
)
from PIL import Image
import io
import os

# --- AI Model Loading ---

def load_model_and_classes():
    """Loads the PyTorch model and class labels."""
    # Construct paths relative to the Django project's base directory
    # Old Object Detection Model
    # model_path = os.path.join(settings.BASE_DIR, 'media\\cv_training_images\\runs\\detect\\test_small\\weights', 'best.pt')
    #model_path = os.path.join(settings.BASE_DIR, 'media\\cv_training_images\\runs\\classify\\non_isolated\\weights', 'best.pt')
    model_path = os.path.join(settings.BASE_DIR, 'media\\cv_training_images\\runs\\classify\\reduced7\\weights', 'best.pt')

    print(f"Attempting to load model from: {model_path}")

    if not os.path.exists(model_path):
        print(f"Error: Model file not found at {model_path}")
        return None, None

    try:
        from ultralytics import YOLO
        # Use the ultralytics library to load the model
        model = YOLO(model_path)
        print("Model loaded successfully.")
        # The class labels are stored inside the model object
        class_labels = list(model.names.values())
        try:
            # Resolve item IDs to names from the database
            ids = [int(label) for label in class_labels if str(label).isdigit()]
            items = Item.objects.filter(pk__in=ids).values('pk', 'name')
            id_to_name = {item['pk']: item['name'] for item in items}
            class_names = [id_to_name.get(int(label), label) if str(label).isdigit() else label for label in class_labels]
            sorted_names = sorted([str(n) for n in class_names])
            print(f"{len(class_labels)} Model classes:\n" + "\n".join(sorted_names))
            class_labels = sorted_names
        except Exception:
            print(f"{len(class_labels)} Model classes: {class_labels}")
        return model, class_labels
    except Exception as e:
        print(f"Error loading model or classes: {e}")
        return None, None

model, class_labels = load_model_and_classes()


class AiApiView(views.APIView):
    """
    API endpoint for AI-based item classification.
    - GET: Returns a simple 'ok' status for health checks.
    - POST: Accepts an image and returns a prediction based on the classifier model.
    """
    parser_classes = (MultiPartParser, FormParser)
    model_loaded = model is not None

    def get(self, request, *args, **kwargs):
        """Returns a simple 'ok' response."""
        return Response("ok", status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        """
        Accepts an image and returns a prediction.
        Expects multipart form data with an 'image' key.
        """
        if 'image' not in request.data:
            return Response(
                {'error': 'No image provided. Please upload an image with the key "image".'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if model is None:
            return Response(
                {'error': 'AI model is not configured or failed to load.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        try:
            # Read and process the image
            image_file = request.data['image']
            image = Image.open(io.BytesIO(image_file.read()))

            # Get model predictions
            results = model(image, verbose=False)

            # Process results from the ultralytics YOLO classifier
            if not results or not results[0].probs:
                return Response(None, status=status.HTTP_200_OK)
                #return Response({'detail': 'No classification results found.'}, status=status.HTTP_404_NOT_FOUND)

            # Print top results
            probs = results[0].probs.data
            top5_indices = results[0].probs.top5
            
            top_ids = [model.names[int(idx)] for idx in top5_indices]
            valid_ids = [int(tid) for tid in top_ids if str(tid).isdigit()]
            item_names = {item['pk']: item['name'] for item in Item.objects.filter(pk__in=valid_ids).values('pk', 'name')}

            print("Top 5 Predictions:")
            for idx in top5_indices:
                conf = float(probs[int(idx)])
                tid = model.names[int(idx)]
                name = item_names.get(int(tid), f"ID {tid}") if str(tid).isdigit() else str(tid)
                print(f"{name}: {conf:.4f}")

            # Calculate entropy to check prediction confidence
            entropy = -(probs * (probs + 1e-9).log()).sum().item()
            print(f"Prediction Entropy: {entropy:.4f}")

            if entropy > 4.3:
                print("Prediction uncertain. Please try a clearer image.")
                return Response(None, status=status.HTTP_200_OK)

            # Get the top prediction
            top1_index = results[0].probs.top1
            predicted_item_id = model.names[top1_index]

            # Fetch the item from the database using the ID
            item = Item.objects.get(pk=int(predicted_item_id))
            
            serializer = ItemSerializer(item, context={'request': request})
            return Response(serializer.data, status=status.HTTP_200_OK)

        except ValueError:
            return Response(
                {'error': f'Model returned a non-integer item ID: "{predicted_item_id}".'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        except Item.DoesNotExist:
            return Response(
                {'error': f'Predicted item ID "{predicted_item_id}" not found in the database.'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response({'error': f'An error occurred during prediction: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


class ObjectDetectionAiApiView(views.APIView):
    """
    Legacy API endpoint for AI-based template recognition (Object Detection).
    - GET: Returns a simple 'ok' status for health checks.
    - POST: Accepts an image and returns a mock prediction.
    """
    parser_classes = (MultiPartParser, FormParser)
    model_loaded = model is not None

    def get(self, request, *args, **kwargs):
        """Returns a simple 'ok' response."""
        return Response("ok", status=status.HTTP_200_OK)

    def post(self, request, *args, **kwargs):
        """
        Accepts an image for template recognition and returns a prediction.
        Expects multipart form data with an 'image' key.
        """
        if 'image' not in request.data:
            return Response(
                {'error': 'No image provided. Please upload an image with the key "image".'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if model is None or class_labels is None:
            return Response(
                {'error': 'AI model is not configured or failed to load.'},
                status=status.HTTP_503_SERVICE_UNAVAILABLE
            )

        try:
            # Read and process the image
            image_file = request.data['image']
            image = Image.open(io.BytesIO(image_file.read()))

            # Get model predictions
            results = model(image)
            
            # Process results from the ultralytics YOLO model
            if not results or not results[0].boxes:
                return Response(None, status=status.HTTP_200_OK)
                #return Response({'detail': 'No items recognized in the image.'}, status=status.HTTP_404_NOT_FOUND)

            # Find the prediction with the highest confidence
            boxes = results[0].boxes
            if len(boxes) == 0:
                return Response(None, status=status.HTTP_200_OK)
                #return Response({'detail': 'No items recognized in the image.'}, status=status.HTTP_404_NOT_FOUND)

            highest_conf_index = boxes.conf.argmax()
            highest_conf_box = boxes[highest_conf_index]
            
            predicted_class_id = int(highest_conf_box.cls)
            predicted_item_name = model.names[predicted_class_id]
            # Fetch the item from the database
            item = Item.objects.get(name=predicted_item_name) 
 
            # Use the ItemSerializer to create the response 
            # Pass context to build the full image URL
            serializer = ItemSerializer(item, context={'request': request})
            print(serializer.data)
            return Response(serializer.data, status=status.HTTP_200_OK)
        except Item.DoesNotExist:
            return Response(
                {'error': f'Predicted item "{predicted_item_name}" not found in the database.'},
                status=status.HTTP_404_NOT_FOUND
            )
        except Exception as e:
            return Response({'error': f'An error occurred during prediction: {str(e)}'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


# API endpoint for ItemImage (CV training images)
#class TrainingImageViewSet(viewsets.ModelViewSet):
class TrainingImageViewSet(viewsets.mixins.CreateModelMixin, viewsets.GenericViewSet):
    queryset = TrainingImage.objects.all()
    serializer_class = TrainingImageSerializer
    parser_classes = (MultiPartParser, FormParser)

    def create(self, request, *args, **kwargs):
        """
        Expects 'image' and 'labels' (a JSON string of bounding boxes).
        Saves the image and creates a corresponding .json file with the labels.
        """
        image_file = request.data.get('image')
        labels_str = request.data.get('labels')

        if not image_file or not labels_str:
            return Response(
                {'error': 'Both "image" and "labels" fields are required.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # The 'labels' from request.data is a string, it needs to be parsed into a Python object.
            labels_data_parsed = json.loads(labels_str)
        except json.JSONDecodeError:
            return Response(
                {'error': 'The "labels" field must be a valid JSON string.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Create the TrainingImage instance, which saves the image file
        # We pass the parsed labels to the serializer
        serializer = self.get_serializer(data={'image': image_file, 'labels': labels_data_parsed})
        serializer.is_valid(raise_exception=True)
        training_image = serializer.save()
        labels_data = serializer.labels
        print(f"Labels received and parsed: {labels_data}")
        # Get the path where the image was saved
        image_path = training_image.image.path
        
        # Create the corresponding YOLO .txt file path inside a 'labels' folder
        image_dir, image_filename = os.path.split(image_path)
        labels_dir = os.path.abspath(os.path.join(image_dir, '..', 'labels'))
        os.makedirs(labels_dir, exist_ok=True)
        
        label_filename = os.path.splitext(image_filename)[0] + '.txt'
        label_path = os.path.join(labels_dir, label_filename)

        # Get image dimensions for normalization
        try:
            with Image.open(image_path) as img:
                img_width, img_height = img.size
        except IOError:
            return Response({'error': 'Could not read image dimensions.'}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        # Convert and write labels to YOLO format
        # Expects labels_data to be a list of dicts with pixel coordinates:
        # [{'class_id': 0, 'x_min': 100, 'y_min': 120, 'x_max': 200, 'y_max': 220}, ...]
        yolo_lines = []
        with open(label_path, 'w') as f:
            for label in labels_data:
                # Check for 'item_id' from the request, which is used for labeling.
                # Fallback to 'class_id' for flexibility.
                class_id = label.get('item_id')
                x_min = float(label.get('x_min', 0))
                y_min = float(label.get('y_min', 0))
                x_max = float(label.get('x_max', 0))
                y_max = float(label.get('y_max', 0))

                if class_id is not None:
                    # Convert to YOLO format
                    x_center = ((x_min + x_max) / 2) / img_width
                    y_center = ((y_min + y_max) / 2) / img_height
                    width = (x_max - x_min) / img_width
                    height = (y_max - y_min) / img_height
                    
                    line = f"{class_id} {x_center} {y_center} {width} {height}\n"
                    yolo_lines.append(line)
                    f.write(line)
                
                if class_id is not None:
                    try:
                        item = Item.objects.get(pk=class_id)
                        item_name = item.name

                        # Update notes.json with item id and name
                        # notes.json should be in the parent directory of 'images' and 'labels'
                        dataset_dir = os.path.abspath(os.path.join(image_dir, '..'))
                        notes_path = os.path.join(dataset_dir, 'notes.json')

                        notes_data = {"categories": []}
                        
                        if os.path.exists(notes_path):
                            with open(notes_path, 'r') as notes_file:
                                # handle empty file
                                content = notes_file.read()
                                if content:
                                    notes_data = json.loads(content)
                                    if "categories" not in notes_data:
                                        notes_data["categories"] = []
                        
                        # Check if item id already exists
                        category_exists = any(cat.get('id') == class_id for cat in notes_data.get("categories", []))
                        
                        if not category_exists:
                            notes_data["categories"].append({"id": class_id, "name": item_name})
                            # Sort categories by id
                            notes_data["categories"] = sorted(notes_data["categories"], key=lambda x: x.get('id', 0))
                            
                            with open(notes_path, 'w') as notes_file:
                                json.dump(notes_data, notes_file, indent=4)
                                print(f"Updated {notes_path} with new item: id={class_id}, name='{item_name}'")

                    except Item.DoesNotExist:
                        print(f"Warning: Item with id={class_id} not found in database. Cannot update notes.json.")
                    except (IOError, json.JSONDecodeError) as e:
                        # Log this error, but don't fail the entire request
                        print(f"Warning: Could not read or write to notes.json. Error: {e}")

        print(f"Writing to {label_path}:\n{''.join(yolo_lines)}")

        return Response(
            {'status': 'upload successful', 'image_path': training_image.image.name},
            status=status.HTTP_201_CREATED
        )


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint that allows categories to be viewed or edited.
    """
    queryset = Category.objects.filter(parent__isnull=True) # Start with top-level categories
    serializer_class = CategorySerializer


class MarketChainViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint that allows market chains to be viewed or edited.
    """
    queryset = MarketChain.objects.all()
    serializer_class = MarketChainSerializer


class ItemViewSet(viewsets.ReadOnlyModelViewSet):
    """
    API endpoint that allows items to be viewed.
    """
    queryset = Item.objects.all()
    serializer_class = ItemSerializer
    filter_backends = [filters.SearchFilter]
    search_fields = ['name', 'category__name']

    def get_serializer_context(self):
        """
        Extra context provided to the serializer class.
        """
        return {'request': self.request}

    @action(detail=True, methods=['post'])
    def derive(self, request, pk=None):
        """
        Creates a new item by deriving from an existing item.
        Expects a 'name' for the new item in the request body.
        The new item will have the same category as the source item.
        """
        try:
            source_item = self.get_object()
        except Item.DoesNotExist:
            return Response({'error': 'Source item not found.'}, status=status.HTTP_404_NOT_FOUND)

        new_name = request.data.get('name')
        if not new_name:
            return Response({'error': "'name' for the new item is required."}, status=status.HTTP_400_BAD_REQUEST)

        if Item.objects.filter(name=new_name).exists():
            return Response({'error': f"An item with the name '{new_name}' already exists."}, status=status.HTTP_400_BAD_REQUEST)

        new_item = Item.objects.create(
            name=new_name,
            category=source_item.category
        )
        serializer = self.get_serializer(new_item)
        return Response(serializer.data, status=status.HTTP_201_CREATED)


class MarketViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Market.objects.all()
    serializer_class = MarketSerializer
    
    def get_queryset(self):
        """
        Optionally filters the queryset to return markets nearest to a
        given latitude and longitude, ordered by distance.
        e.g., /api/markets/?lat=41.04&lon=29.00
        """
        queryset = super().get_queryset()
        lat = self.request.query_params.get('lat')
        lon = self.request.query_params.get('lon')

        if lat and lon:
            try:
                lat = float(lat)
                lon = float(lon)
                # Annotate the queryset with the distance calculation.
                # This uses the Pythagorean theorem for a flat-earth approximation,
                # which is efficient and sufficient for ordering by distance.
                queryset = queryset.annotate(
                    distance=ExpressionWrapper(
                        (F('latitude') - lat)**2 + (F('longitude') - lon)**2,
                        output_field=FloatField()
                    )
                ).order_by('distance')
            except (ValueError, TypeError):
                # Silently ignore invalid lat/lon values
                pass
        
        return queryset

class PriceViewSet(viewsets.ModelViewSet):
    queryset = Price.objects.all()
    serializer_class = PriceSerializer

    @action(detail=False, methods=['get'], url_path='latest')
    def latest_price(self, request):
        """
        Returns the latest price for a given item and market.
        Query params: item (id), market (id). Both are required.
        e.g., /api/prices/latest/?item=1&market=1
        """
        item_param = request.query_params.get('item')
        market_param = request.query_params.get('market')

        if not item_param or not market_param:
            return Response({'detail': 'Both item and market parameters are required.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            latest_price = Price.objects.filter(
                item_id=int(item_param),
                market_id=int(market_param)
            ).latest('timestamp')
            serializer = self.get_serializer(latest_price)
            return Response(serializer.data)
        except (ValueError, TypeError):
            return Response({'detail': 'Item and market parameters must be integers.'}, status=status.HTTP_400_BAD_REQUEST)
        except Price.DoesNotExist:
            return Response({'detail': 'No price found for the given item and market.'}, status=status.HTTP_404_NOT_FOUND)


    @action(detail=False, methods=['get'], url_path='history')
    def price_history(self, request):
        """
        Returns price history for one or more items and/or one or more markets.
        Query params: item (comma-separated ids, optional), market (comma-separated ids, optional)
        If neither is provided, returns all prices.
        """
        item_param = request.query_params.get('item')
        market_param = request.query_params.get('market')
        prices = Price.objects.all()
        try:
            if item_param:
                item_ids = [int(i) for i in item_param.split(',') if i.strip()]
                prices = prices.filter(item_id__in=item_ids)
            if market_param:
                market_ids = [int(m) for m in market_param.split(',') if m.strip()]
                prices = prices.filter(market_id__in=market_ids)
        except ValueError:
            return Response({'detail': 'item and market parameters must be comma-separated integers.'}, status=status.HTTP_400_BAD_REQUEST)
        # Filtering badly scraped prices for now
        prices = prices.filter(timestamp__gte="2025-10-12")
        
        prices = prices.order_by('item_id', 'market_id', 'timestamp')
        page = self.paginate_queryset(prices)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(prices, many=True)
        return Response(serializer.data)