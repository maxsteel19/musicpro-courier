"""Serializadores de la API interna /api/v0/.

Convierten los envíos a JSON y validan los datos que llegan desde la app
React con las mismas reglas del formulario web (``courier.entradas.DatosEnvio``).
"""
from django.utils import timezone
from rest_framework import serializers

from courier.models import Envio, Paquete, Sucursal, Viaje


class EnvioSerializer(serializers.ModelSerializer):
    # Campos de solo lectura para mostrar nombres en la interfaz sin otra consulta.
    sucursal_origen_nombre = serializers.CharField(source='sucursal_origen.nombre', read_only=True)
    sucursal_destino_nombre = serializers.CharField(source='sucursal_destino.nombre', read_only=True)
    paquete_codigo = serializers.CharField(source='paquete.codigo', read_only=True)
    paquete_descripcion = serializers.CharField(source='paquete.descripcion', read_only=True)
    viaje_codigo = serializers.CharField(source='viaje.codigo', read_only=True, default=None)
    estado_display = serializers.CharField(source='get_estado_display', read_only=True)
    prioridad_display = serializers.CharField(source='get_prioridad_display', read_only=True)
    pagado = serializers.BooleanField(read_only=True)
    creado_por = serializers.CharField(source='creado_por.username', read_only=True, default=None)
    costo = serializers.IntegerField(required=False, min_value=0,
                                     help_text='Opcional: si se omite o es 0 se calcula con la tarifa.')

    class Meta:
        model = Envio
        fields = [
            'id', 'numero_envio',
            'sucursal_origen', 'sucursal_origen_nombre', 'sucursal_destino', 'sucursal_destino_nombre',
            'paquete', 'paquete_codigo', 'paquete_descripcion', 'viaje', 'viaje_codigo',
            'estado', 'estado_display', 'prioridad', 'prioridad_display', 'progreso',
            'fecha_despacho', 'fecha_entrega_estimada', 'fecha_entrega_real', 'observaciones',
            'costo', 'pagado', 'creado_por',
        ]
        read_only_fields = ['id']

    def validate_numero_envio(self, valor):
        valor = valor.strip().upper()
        if not valor:
            raise serializers.ValidationError('Ingrese el número de envío.')
        return valor

    def validate_sucursal_origen(self, sucursal):
        return self._sucursal_activa(sucursal, 'sucursal_origen_id')

    def validate_sucursal_destino(self, sucursal):
        return self._sucursal_activa(sucursal, 'sucursal_destino_id')

    def _sucursal_activa(self, sucursal, campo):
        actual = getattr(self.instance, campo, None)
        if not sucursal.activa and sucursal.pk != actual:
            raise serializers.ValidationError('La sucursal está inactiva.')
        return sucursal

    def validate_viaje(self, viaje):
        if viaje and viaje.estado not in ('programado', 'en_curso') and viaje.pk != getattr(self.instance, 'viaje_id', None):
            raise serializers.ValidationError('Solo se puede asignar un viaje programado o en curso.')
        return viaje

    def validate(self, datos):
        def valor(campo):
            if campo in datos:
                return datos[campo]
            return getattr(self.instance, campo, None)

        errores = {}
        origen, destino = valor('sucursal_origen'), valor('sucursal_destino')
        if origen and destino and origen == destino:
            errores['sucursal_destino'] = 'El destino debe ser distinto del origen.'
        despacho = valor('fecha_despacho')
        estimada, real = valor('fecha_entrega_estimada'), valor('fecha_entrega_real')
        if despacho and estimada and estimada < despacho:
            errores['fecha_entrega_estimada'] = 'La entrega estimada no puede ser anterior al despacho.'
        if despacho and real and real < despacho:
            errores['fecha_entrega_real'] = 'La entrega real no puede ser anterior al despacho.'
        if self.instance is not None and self.instance.pagado and 'costo' in datos \
                and datos['costo'] != self.instance.costo:
            errores['costo'] = 'El envío ya fue pagado: su costo no se puede modificar.'
        if errores:
            raise serializers.ValidationError(errores)

        if valor('estado') == 'entregado':
            datos['progreso'] = 100
            if not real:
                datos['fecha_entrega_real'] = timezone.now()
        return datos


class SucursalCatalogoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sucursal
        fields = ['id', 'nombre', 'ciudad', 'activa']


class PaqueteCatalogoSerializer(serializers.ModelSerializer):
    class Meta:
        model = Paquete
        fields = ['id', 'codigo', 'descripcion', 'peso']


class ViajeCatalogoSerializer(serializers.ModelSerializer):
    codigo = serializers.CharField(read_only=True)

    class Meta:
        model = Viaje
        fields = ['id', 'codigo', 'origen', 'destino', 'estado']
