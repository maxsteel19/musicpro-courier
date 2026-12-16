"""Vistas de la API interna /api/v0/ (CRUD de envíos para la app React)."""
from django.db.models import Q
from rest_framework import status, viewsets
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from courier.auditoria import registrar
from courier.models import Envio, Paquete, Sucursal, Viaje

from ..permisos import EsUsuarioInterno, SoloAdministradorElimina
from .serializers import (
    EnvioSerializer, PaqueteCatalogoSerializer, SucursalCatalogoSerializer, ViajeCatalogoSerializer,
)

PERMISOS_INTERNOS = [IsAuthenticated, EsUsuarioInterno]


class PaginacionEnvios(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 100


class EnvioViewSet(viewsets.ModelViewSet):
    """CRUD de envíos.

    - ``GET    /api/v0/envios/``       listar (filtros ``q``, ``estado``, ``prioridad``, ``pagado``)
    - ``GET    /api/v0/envios/<id>/``  consultar
    - ``POST   /api/v0/envios/``       crear (201)
    - ``PUT    /api/v0/envios/<id>/``  actualizar todo
    - ``PATCH  /api/v0/envios/<id>/``  actualizar algunos campos
    - ``DELETE /api/v0/envios/<id>/``  eliminar (204, solo administradores)
    """

    serializer_class = EnvioSerializer
    permission_classes = PERMISOS_INTERNOS + [SoloAdministradorElimina]
    pagination_class = PaginacionEnvios

    def get_queryset(self):
        envios = Envio.objects.select_related(
            'sucursal_origen', 'sucursal_destino', 'paquete', 'viaje', 'creado_por', 'pago',
        ).order_by('-id')
        parametros = self.request.query_params
        q = parametros.get('q', '').strip()
        if q:
            envios = envios.filter(
                Q(numero_envio__icontains=q) | Q(paquete__descripcion__icontains=q)
                | Q(sucursal_destino__nombre__icontains=q) | Q(sucursal_destino__ciudad__icontains=q)
            )
        if parametros.get('estado'):
            envios = envios.filter(estado=parametros['estado'])
        if parametros.get('prioridad'):
            envios = envios.filter(prioridad=parametros['prioridad'])
        pagado = parametros.get('pagado', '').lower()
        if pagado in ('true', 'false'):
            envios = envios.filter(pago__isnull=(pagado == 'false'))
        return envios

    def perform_create(self, serializer):
        envio = serializer.save(creado_por=self.request.user)
        registrar(self.request, 'crear', objeto=envio, descripcion=f'Envío {envio.numero_envio} creado vía API v0.')

    def perform_update(self, serializer):
        envio = serializer.save()
        registrar(self.request, 'editar', objeto=envio,
                  descripcion=f'Envío {envio.numero_envio} modificado vía API v0.')

    def destroy(self, request, *args, **kwargs):
        envio = self.get_object()
        if envio.pagado:
            return Response({'detail': 'El envío ya fue pagado por un sistema externo y no se puede eliminar.',
                             'codigo': 'envio_pagado'}, status=status.HTTP_409_CONFLICT)
        registrar(request, 'eliminar', objeto=envio,
                  descripcion=f'Envío {envio.numero_envio} eliminado vía API v0.')
        envio.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class CatalogosView(APIView):
    """``GET /api/v0/catalogos/``: opciones para los selectores del formulario React."""

    permission_classes = PERMISOS_INTERNOS

    def get(self, request):
        return Response({
            'sucursales': SucursalCatalogoSerializer(Sucursal.objects.order_by('nombre'), many=True).data,
            'paquetes': PaqueteCatalogoSerializer(Paquete.objects.order_by('codigo'), many=True).data,
            'viajes': ViajeCatalogoSerializer(
                Viaje.objects.filter(estado__in=['programado', 'en_curso']).order_by('fecha_salida'), many=True,
            ).data,
            'estados': [{'valor': v, 'texto': t} for v, t in Envio.ESTADO_CHOICES],
            'prioridades': [{'valor': v, 'texto': t} for v, t in Envio.PRIORIDAD_CHOICES],
        })
