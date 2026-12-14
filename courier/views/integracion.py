"""Pantalla "Integración Tarjeta" del panel (solo administradores).

Muestra el flujo de integración en ambos sentidos con BeatPay Virtual:

- **Courier como Cliente**: consulta la cuenta y el saldo de Music Pro Courier
  en Tarjeta y permite pagar a otra cuenta (por ejemplo, a un transportista
  externo por un viaje) con ``POST /api/v1/transferencias/`` del compañero.
- **Courier como Proveedor**: lista los cobros pendientes que Tarjeta consulta
  y los pagos que Tarjeta registró con ``POST /api/v1/pagos-servicio/``.
"""
import socket

from django import forms
from django.conf import settings
from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import redirect, render

from api.clientes.pagos import pagar_con_tarjeta
from api.clientes.tarjeta import ClienteTarjeta, ErrorTarjeta

from ..auditoria import registrar
from ..decorators import administrador_requerido
from ..entradas import EstiloBootstrapMixin
from ..models import Envio, PagoServicio, TransferenciaTarjeta, Viaje


class FormularioPagoTarjeta(EstiloBootstrapMixin, forms.Form):
    viaje = forms.ModelChoiceField(
        queryset=Viaje.objects.none(), required=False, label='Viaje asociado', empty_label='Sin viaje asociado',
        help_text='Opcional: viaje que se está pagando (por ejemplo, a un transportista externo).',
    )
    cuenta_destino = forms.IntegerField(label='Cuenta de destino en BeatPay', min_value=1,
                                        help_text='Número de cuenta que recibe el pago.')
    monto = forms.IntegerField(label='Monto (CLP)', min_value=1, max_value=10_000_000)
    descripcion = forms.CharField(label='Descripción', max_length=200)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['viaje'].queryset = Viaje.objects.select_related('vehiculo', 'conductor').filter(
            estado__in=['en_curso', 'finalizado']).order_by('-fecha_salida')


def ip_local():
    """IP de este equipo en la red local (la que se le entrega al compañero).

    Conectar un socket UDP no envía paquetes: solo pide al sistema qué
    interfaz usaría para salir a la red.
    """
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('10.255.255.255', 1))
            return s.getsockname()[0]
    except OSError:
        return '127.0.0.1'


@administrador_requerido
def integracion_tarjeta(request):
    cliente = ClienteTarjeta()

    if request.method == 'POST':
        formulario = FormularioPagoTarjeta(request.POST)
        if formulario.is_valid():
            datos = formulario.cleaned_data
            registro = pagar_con_tarjeta(
                usuario=request.user, cuenta_destino=datos['cuenta_destino'], monto=datos['monto'],
                descripcion=datos['descripcion'], viaje=datos['viaje'], cliente=cliente,
            )
            registrar(request, 'crear', objeto=registro,
                      descripcion=f'Pago ${registro.monto} a la cuenta {registro.cuenta_destino} en Tarjeta: '
                                  f'{registro.get_estado_display()}.')
            if registro.estado == 'completada':
                messages.success(request, f'Pago realizado en BeatPay. ID de transferencia: {registro.id_transferencia}.')
            else:
                messages.error(request, f'El pago no se realizó: {registro.mensaje}')
            return redirect('courier:integracion_tarjeta')
    else:
        formulario = FormularioPagoTarjeta()

    cuenta = saldo = error_tarjeta = None
    if cliente.configurado:
        try:
            cuenta = cliente.cuenta_propia()
            saldo = cliente.saldo()
        except ErrorTarjeta as error:
            error_tarjeta = error.mensaje

    pendientes = Envio.objects.filter(estado='entregado', pago__isnull=True, costo__gt=0)
    return render(request, 'courier/integracion/tarjeta.html', {
        'titulo': 'Integración con Tarjeta (BeatPay Virtual)',
        'form': formulario,
        'configurado': cliente.configurado,
        'url_tarjeta': settings.TARJETA_API_URL,
        'usuario_tarjeta': settings.TARJETA_API_USUARIO,
        'cuenta': cuenta,
        'saldo': saldo,
        'error_tarjeta': error_tarjeta,
        'transferencias': TransferenciaTarjeta.objects.select_related('viaje', 'creado_por')[:15],
        'pagos_recibidos': PagoServicio.objects.select_related('envio', 'registrado_por')[:15],
        'cobros_pendientes': pendientes.count(),
        'total_pendiente': pendientes.aggregate(total=Sum('costo'))['total'] or 0,
        'ip_local': ip_local(),
        'puerto': request.get_port(),
    })
