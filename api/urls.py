"""Rutas de la API REST.

- ``/api/v0/``: API interna (frontend React de Music Pro Courier).
- ``/api/v1/``: API de integración con otros sistemas (servicios publicados).
"""
from django.urls import include, path

urlpatterns = [
    path('v0/', include('api.v0.urls')),
    path('v1/', include('api.v1.urls')),
]
