# core/admin.py
import re
from django.contrib import admin
from import_export.admin import ImportExportModelAdmin
from import_export import resources, fields, widgets
from .models import Category, MarketChain, Item, Market, Price, TrainingImage
# --- TrainingImage Admin ---
@admin.register(TrainingImage)
class TrainingImageAdmin(admin.ModelAdmin):
    list_display = ('image', 'uploaded_at')
    list_filter = ('uploaded_at',)
    search_fields = ('image',)

# --- Category Admin ---
class CategoryResource(resources.ModelResource):
    class Meta:
        model = Category
        fields = ('id', 'name',)

@admin.register(Category)
class CategoryAdmin(ImportExportModelAdmin):
    resource_classes = [CategoryResource]
    list_display = ('name',)
    search_fields = ('name',)

# --- MarketChain Admin ---
class MarketChainResource(resources.ModelResource):
    class Meta:
        model = MarketChain
        fields = ('id', 'name',)

@admin.register(MarketChain)
class MarketChainAdmin(ImportExportModelAdmin):
    resource_classes = [MarketChainResource]
    list_display = ('name',)
    search_fields = ('name',)

# --- Market Admin ---
class MarketResource(resources.ModelResource):
    yemeksHTTP = fields.Field( column_name='DetailP-href', attribute='yemeksHTTP', )
    location_name = fields.Field( column_name='VendorName', attribute='location_name', )
    address = fields.Field( column_name='Address', attribute='address', )
    latitude = fields.Field(column_name='Latitude', attribute='latitude')
    longitude = fields.Field(column_name='Longitude', attribute='longitude')

    def before_import_row(self, row, **kwargs):
        chain_name = row.get('chain')
        if chain_name:
            MarketChain.objects.get_or_create(name=chain_name.strip())

    class Meta:
        model = Market
        # The fields list now uses our explicit 'chain' field.
        fields = ('id', 'chain', 'location_name', 'address', 'yemeksHTTP', 'latitude', 'longitude')
        import_id_fields = ('yemeksHTTP',)
        skip_unchanged = True

@admin.register(Market)
class MarketAdmin(ImportExportModelAdmin):
    resource_classes = [MarketResource]
    list_display = ('location_name', 'chain', 'address', 'yemeksHTTP', 'latitude', 'longitude',)
    list_filter = ('chain',)
    search_fields = ('location_name', 'chain__name', 'address')

    @admin.action(description='Mark selected markets as Independent')
    def make_independent(self, request, queryset):
        """Sets the chain to None for the selected markets."""
        queryset.update(chain=None)

    def get_actions(self, request):
        """Dynamically adds an action for each market chain."""
        actions = super().get_actions(request)
        actions['make_independent'] = (
            self.make_independent,
            'make_independent',
            "Mark selected markets as Independent",
        )

        for chain in MarketChain.objects.all():
            action_name = f'assign_to_{chain.pk}'
            description = f'Assign selected to chain: {chain.name}'
            actions[action_name] = (self.create_assign_action(chain), action_name, description)
        return actions

    def create_assign_action(self, chain):
        """Factory to create a dynamic action function."""
        def assign_action(modeladmin, request, queryset):
            queryset.update(chain=chain)
        return assign_action

# --- Item Admin ---
class ItemResource(resources.ModelResource):
    description = fields.Field(column_name='Description', attribute='name',)
    image_file = fields.Field(column_name='Image', attribute='image')
    category = fields.Field(attribute='category', widget=widgets.ForeignKeyWidget(Category, 'pk'))

    class Meta:
        model = Item
        fields = ('id', 'description', 'category', 'image_file')
        import_id_fields = ('description',)
        skip_unchanged = True

    def before_import_row(self, row, **kwargs):
        category_name = row.get('Category')
        subcategory_name = row.get('Subcategory')

        if category_name and subcategory_name:
            parent_category, _ = Category.objects.get_or_create( name=category_name, parent=None )
            subcategory, _ = Category.objects.get_or_create( name=subcategory_name, parent=parent_category )
            row['category'] = subcategory.id
        else:
            row['category'] = None

@admin.register(Item)
class ItemAdmin(ImportExportModelAdmin):
    resource_classes = [ItemResource]
    list_display = ('name', 'category',)
    list_filter = ('category',)
    search_fields = ('name', 'category__name')

# --- Price Admin ---
class CurrencyDecimalWidget(widgets.DecimalWidget):
    def clean(self, value, row=None, *args, **kwargs):
        if value is None or value == '':
            return None
        
        # Use a regular expression to remove anything that is NOT a digit,
        # a decimal point, or a minus sign.
        # Examples: "25.50 TL" -> "25.50", "€15,75" -> "15,75"
        cleaned_value = re.sub(r'[^\d.,-]', '', str(value.replace('.', '')))
        
        # The default widget expects a '.' as a decimal separator, 
        # so we replace ',' with '.' for European-style numbers.
        cleaned_value = cleaned_value.replace(',', '.')

        return super().clean(cleaned_value, row, *args, **kwargs)

class PriceResource(resources.ModelResource):
    item = fields.Field(column_name='Description',attribute='item',widget=widgets.ForeignKeyWidget(Item, 'name'))
    market = fields.Field( column_name='web-scraper-start-url', attribute='market', widget=widgets.ForeignKeyWidget(Market, 'yemeksHTTP'), )
    value = fields.Field( column_name='Current_Price', attribute='value', widget=CurrencyDecimalWidget() )
    timestamp = fields.Field(column_name='Date', attribute='timestamp', widget=widgets.DateWidget(format='%Y-%m-%d'))

    class Meta:
        model = Price
        fields = ('id', 'item', 'market', 'value', 'timestamp')
        skip_unchanged = True
        import_id_fields = ('item', 'market', 'timestamp')

    def before_import(self, dataset, *args, **kwargs):
        self.seen_items = set()

    def skip_row(self, instance, original, row, import_validation_errors=None):
        item_name = row.get('Description') 
        market_url = row.get('web-scraper-start-url')
        raw_price = row.get('Current_Price')

        # Use the field's widget to clean the price.
        try:
            cleaned_price = self.fields['value'].widget.clean(raw_price)
        except (ValueError, TypeError):
            cleaned_price = None

        # Skip row if essential data is missing
        if not all([item_name, market_url, cleaned_price]):
            return True

        # Skip row if it's a duplicate within this import file
        unique_key = (item_name, market_url)
        if unique_key in self.seen_items:
            return True
        self.seen_items.add(unique_key)

        return super().skip_row(instance, original, row, import_validation_errors)
    
@admin.register(Price)
class PriceAdmin(ImportExportModelAdmin):
    resource_classes = [PriceResource]
    
    list_display = ('item', 'market', 'value', 'timestamp')
    list_filter = ('timestamp', 'market', 'market__chain', 'item__category')
    search_fields = ('item__name', 'market__location_name')
    date_hierarchy = 'timestamp'