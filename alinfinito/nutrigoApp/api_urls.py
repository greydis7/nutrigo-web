from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .api_views import ProductoViewSet, ClienteViewSet, SolicitudViewSet, OfflineSyncView

router = DefaultRouter()
router.register(r'productos', ProductoViewSet, basename='api_producto')
router.register(r'clientes', ClienteViewSet, basename='api_cliente')
router.register(r'solicitudes', SolicitudViewSet, basename='api_solicitud')

urlpatterns = [
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('sync/', OfflineSyncView.as_view(), name='api_sync_offline'),
    path('', include(router.urls)),
]