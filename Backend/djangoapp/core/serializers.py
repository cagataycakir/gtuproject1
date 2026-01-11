from rest_framework import serializers
from .models import Category, MarketChain, Item, Market, Price, TrainingImage

# Serializer for ItemImage model (CV training images)
class TrainingImageSerializer(serializers.ModelSerializer):
    labels = serializers.JSONField(write_only=True)

    class Meta:
        model = TrainingImage
        #fields = ['id', 'image', 'uploaded_at', 'labels']
        fields = ['image', 'labels']

    def create(self, validated_data):
        """
        Store 'labels' on the serializer instance and remove from validated_data
        before creating the TrainingImage instance.
        """
        self.labels = validated_data.pop('labels', None)  # Store for view access
        return TrainingImage.objects.create(**validated_data)

class MarketChainSerializer(serializers.ModelSerializer):
    """Serializer for MarketChain model."""
    class Meta:
        model = MarketChain
        fields = ['id', 'name']

class MarketSerializer(serializers.ModelSerializer):
    """Serializer for Market model."""
    # To display the chain name in read-only views
    chain_name = serializers.CharField(source='chain.name', read_only=True)

    class Meta:
        model = Market
        fields = ['id', 'chain', 'chain_name', 'location_name', 'address', 'yemeksHTTP', 'latitude', 'longitude']


class RecursiveField(serializers.Serializer):
    """
    A field that recursively serializes its parent's data.
    Used for nested categories.
    """
    def to_representation(self, value):
        serializer = self.parent.parent.__class__(value, context=self.context)
        return serializer.data


class CategorySerializer(serializers.ModelSerializer):
    """Serializer for Category model with nested subcategories."""
    subcategories = RecursiveField(many=True, read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'parent', 'subcategories']

class AbsoluteImageField(serializers.ImageField):
    """
    A custom image field that returns an absolute URL.
    """
    def to_representation(self, value):
        if not value:
            return None
        
        request = self.context.get('request')
        if request is not None:
            return request.build_absolute_uri(value.url)
        return value.url

from urllib.parse import urlparse, urlunparse
class ItemSerializer(serializers.ModelSerializer):
    """Serializer for Item model."""
    image = serializers.SerializerMethodField()

    class Meta:
        model = Item
        fields = ['id', 'name', 'category', 'image']

    def get_image(self, obj):
        img = obj.image
        if not img:
            return None

        img = str(img)

        # Parse and rebuild the URL without query parameters
        parsed = urlparse(img)
        cleaned = urlunparse((parsed.scheme, parsed.netloc, parsed.path, '', '', ''))
        return cleaned

class PriceSerializer(serializers.ModelSerializer):
    """Serializer for Price model."""
    class Meta:
        model = Price
        fields = ['id', 'item', 'market', 'value', 'timestamp']