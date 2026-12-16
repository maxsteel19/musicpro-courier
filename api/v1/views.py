"""API de integración /api/v1/: servicios que Music Pro Courier publica para
otros sistemas (rol Proveedor), por ejemplo el sistema del profesor u otro proyecto.

Todos exigen JWT Bearer de un usuario del grupo ``sistemas_externos``.
"""
from datetime import datetime

from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from courier import tarifas
from courier.auditoria import registrar
from courier.models import Envio, PagoServicio

from ..permisos import EsSistemaExterno
from .serializers import CobroPendienteSerializer, PagoServicioEntradaSerializer, PagoServicioSerializer

PERMISOS_INTEGRACION = [IsAuthenticated, EsSistemaExterno]


def _fecha(valor):
    """Fecha en formato ISO con la zona horaria de Chile (igual que los serializadores)."""
    return serializers.DateTimeField().to_representation(valor) if valor else None


class CobrosPendientesView(APIView):
    """``GET /api/v1/cobros-pendientes/``

    Envíos **entregados** que aún no tienen pago registrado, con el monto a
    cobrar. Filtro opcional ``?desde=AAAA-MM-DD`` (fecha de entrega).
    """

    permission_classes = PERMISOS_INTEGRACION

    def get(self, request):
        envios = (Envio.objects.select_related('sucursal_origen', 'sucursal_destino', 'paquete')
                  .filter(estado='entregado', pago__isnull=True, costo__gt=0)
                  .order_by('fecha_entrega_real', 'id'))
        desde = request.query_params.get('desde')
        if desde:
            try:
                fecha = datetime.strptime(desde, '%Y-%m-%d')
            except ValueError:
                return Response({'desde': ['Use el formato AAAA-MM-DD.']}, status=status.HTTP_400_BAD_REQUEST)
            envios = envios.filter(fecha_entrega_real__gte=timezone.make_aware(fecha))
        cobros = CobroPendienteSerializer(envios, many=True).data
        return Response({
            'cantidad': len(cobros),
            'total': sum(cobro['monto'] for cobro in cobros),
            'moneda': 'CLP',
            'cobros': cobros,
        })


class PagosServicioView(APIView):
    """``POST /api/v1/pagos-servicio/``

    Un sistema externo informa que pagó un envío. Se valida que el envío exista, esté
    entregado, no tenga un pago previo y que el monto sea exactamente su costo.
    """

    permission_classes = PERMISOS_INTEGRACION

    def post(self, request):
        entrada = PagoServicioEntradaSerializer(data=request.data)
        entrada.is_valid(raise_exception=True)
        datos = entrada.validated_data

        with transaction.atomic():
            consulta = Envio.objects.select_for_update()
            if datos.get('envio_id'):
                envio = get_object_or_404(consulta, pk=datos['envio_id'])
            else:
                envio = get_object_or_404(consulta, numero_envio=datos['numero_envio'].strip().upper())

            if PagoServicio.objects.filter(envio=envio).exists():
                return Response({'detail': f'El envío {envio.numero_envio} ya está pagado.', 'codigo': 'ya_pagado'},
                                status=status.HTTP_409_CONFLICT)
            if envio.estado != 'entregado':
                return Response({'detail': f'El envío {envio.numero_envio} aún no ha sido entregado.',
                                 'codigo': 'envio_no_entregado'}, status=status.HTTP_409_CONFLICT)
            if datos['monto'] != envio.costo:
                return Response({'monto': [f'El monto debe ser exactamente {envio.costo} CLP.']},
                                status=status.HTTP_400_BAD_REQUEST)
            try:
                pago = PagoServicio.objects.create(
                    envio=envio, monto=datos['monto'], id_transferencia=datos['id_transferencia'],
                    cuenta_origen=datos.get('cuenta_origen', ''), registrado_por=request.user,
                )
            except IntegrityError:
                return Response({'id_transferencia': ['Esta transferencia ya fue registrada como pago.']},
                                status=status.HTTP_400_BAD_REQUEST)

        registrar(request, 'crear', objeto=pago,
                  descripcion=f'Pago {pago.id_transferencia} del envío {envio.numero_envio} recibido vía API v1.')
        return Response(PagoServicioSerializer(pago).data, status=status.HTTP_201_CREATED)


class SeguimientoEnvioView(APIView):
    """``GET /api/v1/envios/<id>/seguimiento/``: estado, viaje, incidencias y pago."""

    permission_classes = PERMISOS_INTEGRACION

    def get(self, request, pk):
        envio = get_object_or_404(
            Envio.objects.select_related('sucursal_origen', 'sucursal_destino', 'paquete',
                                         'viaje__vehiculo', 'viaje__conductor', 'pago'),
            pk=pk,
        )
        viaje = envio.viaje
        pago = getattr(envio, 'pago', None)
        return Response({
            'envio_id': envio.id,
            'numero_envio': envio.numero_envio,
            'estado': envio.estado,
            'estado_display': envio.get_estado_display(),
            'progreso': envio.progreso,
            'origen': envio.sucursal_origen.nombre,
            'destino': envio.sucursal_destino.nombre,
            'paquete': envio.paquete.descripcion,
            'fecha_despacho': _fecha(envio.fecha_despacho),
            'fecha_entrega_estimada': _fecha(envio.fecha_entrega_estimada),
            'fecha_entrega_real': _fecha(envio.fecha_entrega_real),
            'viaje': None if viaje is None else {
                'codigo': viaje.codigo,
                'estado': viaje.estado,
                'vehiculo': viaje.vehiculo.patente,
                'conductor': viaje.conductor.nombre,
            },
            'incidencias': [
                {'tipo': i.get_tipo_display(), 'descripcion': i.descripcion, 'resuelta': i.resuelta}
                for i in envio.incidencias.all()
            ],
            'costo': envio.costo,
            'pagado': pago is not None,
            'id_transferencia': pago.id_transferencia if pago else None,
        })


class TarifasView(APIView):
    """``GET /api/v1/tarifas/?peso=5&prioridad=alta``: costo estimado de un envío."""

    permission_classes = PERMISOS_INTEGRACION

    def get(self, request):
        errores = {}
        try:
            peso = float(request.query_params.get('peso', ''))
            if peso <= 0:
                raise ValueError
        except ValueError:
            errores['peso'] = ['Indique el peso en kg (número mayor que 0).']
        prioridad = request.query_params.get('prioridad', 'media')
        if prioridad not in tarifas.RECARGO_PRIORIDAD:
            errores['prioridad'] = [f'Use una de: {", ".join(tarifas.RECARGO_PRIORIDAD)}.']
        if errores:
            return Response(errores, status=status.HTTP_400_BAD_REQUEST)
        return Response({
            'peso_kg': peso,
            'prioridad': prioridad,
            'tarifa_base': tarifas.TARIFA_BASE,
            'valor_por_kg': tarifas.TARIFA_POR_KG,
            'recargo_porcentaje': int(tarifas.RECARGO_PRIORIDAD[prioridad] * 100),
            'total': tarifas.calcular_tarifa(peso, prioridad),
            'moneda': 'CLP',
        })
