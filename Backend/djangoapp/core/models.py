from django.db import models
from django.utils.text import slugify
import os
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
class Category(models.Model):
    name = models.CharField(max_length=100, help_text="Name of the category")
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='subcategories',
        help_text="Parent category (leave blank if this is a top-level category)"
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['name', 'parent'],
                name='unique_category_per_parent'
            )
        ]

    def __str__(self):
        return f"{self.parent.name} > {self.name}" if self.parent else self.name

class MarketChain(models.Model):
    """Represents the market's brand, e.g., 'Carrefour', 'Bim', or 'Independent'."""
    name = models.CharField(max_length=100, unique=True, help_text="Name of the market chain")

    def __str__(self):
        return self.name

class Item(models.Model):
    """Represents a unique product."""
    name = models.CharField(max_length=200, unique=True, help_text="Full name of the item, e.g., 'VendorName Full-Fat Milk 1L'")
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, blank=True, related_name="items")
    image = models.URLField(blank=True, null=True)

    def __str__(self):
        return self.name

def get_training_image_path(instance, filename):
    """Generates a unique filename using a timestamp for the uploaded image."""
    now = timezone.now()
    date_folder = now.strftime('%Y-%m-%d')
    timestamp = now.strftime('%H-%M-%S-%f')
    # Get the file extension from the original filename
    ext = os.path.splitext(filename)[1]
    new_filename = f"{timestamp}{ext}"
    return os.path.join('cv_training_images', date_folder, 'images', new_filename)

# Stores multiple images per item for computer vision training
class TrainingImage(models.Model):
    image = models.ImageField(upload_to=get_training_image_path)
    uploaded_at = models.DateTimeField(auto_now_add=True)
    # Add more fields if needed (e.g., label, notes)

    def __str__(self):
        return f"Image uploaded at {self.uploaded_at}"

class Market(models.Model):
    """Represents a specific physical store location."""
    chain = models.ForeignKey(MarketChain, on_delete=models.SET_NULL, related_name="markets", null=True, blank=True)
    location_name = models.CharField(max_length=200, help_text="e.g., 'Be?ikta? Branch'")
    address = models.TextField(blank=True)
    yemeksHTTP = models.URLField(blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=10, decimal_places=6, null=True, blank=True)

    def __str__(self):
        chain_name = self.chain.name if self.chain else "Independent"
        return f"{chain_name} - {self.location_name}"

class Price(models.Model):
    """Links an Item to a Market at a specific point in time with a price."""
    item = models.ForeignKey(Item, on_delete=models.CASCADE, related_name="prices")
    market = models.ForeignKey(Market, on_delete=models.CASCADE, related_name="prices")
    value = models.DecimalField(max_digits=10, decimal_places=2, help_text="Price of the item")
    from django.utils import timezone
    timestamp = models.DateField(default=timezone.now, help_text="The day when the price was recorded")

    class Meta:
        # Ensures that you don't have duplicate price entries for the same item/market at the exact same time
        unique_together = ('item', 'market', 'timestamp')
        ordering = ['-timestamp']

    def __str__(self):
        return f"{self.item} at {self.market}: {self.value}"