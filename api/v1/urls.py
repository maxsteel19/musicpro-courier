"""Rutas de la API de integración /api/v1/ (Music Pro Courier como Proveedor)."""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from ..autenticacion import LoginView
from .views import CobrosPendientesView, PagosServicioView, SeguimientoEnvioView, TarifasView

urlpatterns = [
    # El sistema externo obtiene su JWT con el usuario de servicio que le entregamos.
    path('auth/token/', LoginView.as_view(), name='v1-token'),
    path('auth/refresh/', TokenRefreshView.as_view(), name='v1-refresh'),

    path('cobros-pendientes/', CobrosPendientesView.as_view(), name='v1-cobros-pendientes'),
    path('pagos-servicio/', PagosServicioView.as_view(), name='v1-pagos-servicio'),
    path('envios/<int:pk>/seguimiento/', SeguimientoEnvioView.as_view(), name='v1-seguimiento'),
    path('tarifas/', TarifasView.as_view(), name='v1-tarifas'),
]
