from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

# Create a router and register our viewsets with it.
router = DefaultRouter()
router.register(r'categories', views.CategoryViewSet, basename='category')
router.register(r'marketchains', views.MarketChainViewSet)
router.register(r'items', views.ItemViewSet)
router.register(r'markets', views.MarketViewSet)
router.register(r'prices', views.PriceViewSet)
router.register(r'trainingimages', views.TrainingImageViewSet)

# The API URLs are now determined automatically by the router.
urlpatterns = [
    path('', include(router.urls)),
]


# Conditionally add the AI API view only if the model has loaded successfully.
if views.AiApiView.model_loaded:
    urlpatterns.append(path('ai', views.AiApiView.as_view(), name='ai'))
else:
    print("AI model failed to load. The /api/ai endpoint is disabled.")