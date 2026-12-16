"""Serializadores de la API de integración /api/v1/ (rol Proveedor)."""
from rest_framework import serializers

from courier.models import Envio, PagoServicio


class CobroPendienteSerializer(serializers.ModelSerializer):
    """Un envío entregado que todavía no ha sido pagado."""

    envio_id = serializers.IntegerField(source='id')
    origen = serializers.CharField(source='sucursal_origen.nombre')
    destino = serializers.CharField(source='sucursal_destino.nombre')
    descripcion = serializers.CharField(source='paquete.descripcion')
    monto = serializers.IntegerField(source='costo')
    moneda = serializers.SerializerMethodField()

    class Meta:
        model = Envio
        fields = ['envio_id', 'numero_envio', 'descripcion', 'origen', 'destino', 'prioridad',
                  'fecha_entrega_real', 'monto', 'moneda']

    def get_moneda(self, envio):
        return 'CLP'


class PagoServicioEntradaSerializer(serializers.Serializer):
    """JSON que envía un sistema externo para informar el pago de un envío."""

    envio_id = serializers.IntegerField(required=False, min_value=1)
    numero_envio = serializers.CharField(required=False, max_length=50)
    monto = serializers.IntegerField(min_value=1)
    id_transferencia = serializers.CharField(max_length=60)
    cuenta_origen = serializers.CharField(required=False, allow_blank=True, max_length=40)

    def validate_id_transferencia(self, valor):
        valor = str(valor).strip()
        if PagoServicio.objects.filter(id_transferencia=valor).exists():
            raise serializers.ValidationError('Esta transferencia ya fue registrada como pago.')
        return valor

    def validate(self, datos):
        if not datos.get('envio_id') and not datos.get('numero_envio'):
            raise serializers.ValidationError({'envio_id': 'Indique envio_id o numero_envio.'})
        return datos


class PagoServicioSerializer(serializers.ModelSerializer):
    pago_id = serializers.IntegerField(source='id')
    envio_id = serializers.IntegerField(source='envio.id')
    numero_envio = serializers.CharField(source='envio.numero_envio')
    estado_pago = serializers.SerializerMethodField()

    class Meta:
        model = PagoServicio
        fields = ['pago_id', 'envio_id', 'numero_envio', 'monto', 'id_transferencia', 'cuenta_origen',
                  'estado_pago', 'fecha']

    def get_estado_pago(self, pago):
        return 'pagado'
