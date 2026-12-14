"""Rutas de la API interna /api/v0/ (la consume la app React de Music Pro Courier)."""
from django.urls import path
from rest_framework.routers import DefaultRouter
from rest_framework_simplejwt.views import TokenRefreshView

from ..autenticacion import LoginView, LogoutView, UsuarioActualView
from .views import CatalogosView, EnvioViewSet

router = DefaultRouter(trailing_slash=True)
router.include_root_view = False
router.register('envios', EnvioViewSet, basename='v0-envios')

urlpatterns = [
    path('auth/login/', LoginView.as_view(), name='v0-login'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='v0-refresh'),
    path('auth/logout/', LogoutView.as_view(), name='v0-logout'),
    path('auth/me/', UsuarioActualView.as_view(), name='v0-me'),
    path('catalogos/', CatalogosView.as_view(), name='v0-catalogos'),
] + router.urls
