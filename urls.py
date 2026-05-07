from django.urls import path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.routers import DefaultRouter

from rmis.api import views

router = DefaultRouter()
router.register(r"contracts", views.ContractViewSet)
"..."

urlpatterns = [
    "...",
    path("idenfy/webhook/", views.IdenfyWebhookView.as_view(), name="api_idenfy_webhook"),
    "...",
] + router.urls
