"""Pantalla "Integración Tarjeta" del panel (solo administradores).

Muestra el flujo de integración en ambos sentidos con BeatPay Virtual:

- **Courier como Cliente**: consulta la cuenta y el saldo de Music Pro Courier
  en Tarjeta y permite pagar a otra cuenta (por ejemplo, a un transportista
  externo por un viaje) con ``POST /api/v1/transferencias/`` del compañero.
- **Courier como Proveedor**: lista los cobros pendientes que Tarjeta consulta
  y los pagos que Tarjeta registró con ``POST /api/v1/pagos-servicio/``.

La pantalla "Integración MICRO-STORE" (API del profesor) está al final del archivo.
"""
import json
import socket
from urllib.parse import urlencode

from django import forms
from django.conf import settings
from django.contrib import messages
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone

from api.clientes.microstore import MAX_CANTIDAD, ClienteMicroStore, ErrorMicroStore, codigo_de_pedido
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


def ips_locales():
    """IPs de este equipo en la red (la que corresponda se entrega al compañero).

    Se piden al sistema operativo las direcciones IPv4 asociadas al nombre del
    equipo y se descartan las de loopback (127.x). En Windows suelen aparecer
    también adaptadores virtuales; la correcta es la de la red compartida
    (confírmela con ``ipconfig``).
    """
    try:
        direcciones = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)
    except OSError:
        return []
    return sorted({info[4][0] for info in direcciones if not info[4][0].startswith('127.')})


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
        'ips_locales': ips_locales(),
        'puerto': request.get_port(),
    })

# ---------------------------------------------------------------------------
# Integración con MICRO-STORE (API del profesor, sin credenciales)
# ---------------------------------------------------------------------------
SESION_PEDIDOS_MICROSTORE = 'microstore_pedidos'


def _tabular(datos):
    """Separa un JSON en campos simples y listas de objetos, para mostrarlo como tablas."""
    campos, listas = [], []
    if not isinstance(datos, dict):
        return campos, listas
    for clave, valor in datos.items():
        if isinstance(valor, list) and valor and all(isinstance(v, dict) for v in valor):
            columnas = list(dict.fromkeys(k for fila in valor for k in fila))
            filas = [[fila.get(c, '') for c in columnas] for fila in valor]
            listas.append({'nombre': clave, 'columnas': columnas, 'filas': filas})
        elif isinstance(valor, (dict, list)):
            campos.append((clave, json.dumps(valor, ensure_ascii=False)))
        else:
            campos.append((clave, valor))
    return campos, listas


def _items_del_formulario(post):
    """Lee los campos ``cantidad_<id>`` del formulario y devuelve [(id, cantidad)]."""
    items = []
    for clave, valor in post.items():
        if not clave.startswith('cantidad_') or not valor.strip():
            continue
        try:
            producto_id, cantidad = int(clave.removeprefix('cantidad_')), int(valor)
        except ValueError:
            raise ErrorMicroStore('Las cantidades deben ser números enteros.', 400)
        if cantidad < 0 or cantidad > MAX_CANTIDAD:
            raise ErrorMicroStore(f'Cada cantidad debe estar entre 1 y {MAX_CANTIDAD}.', 400)
        if cantidad:
            items.append((producto_id, cantidad))
    if not items:
        raise ErrorMicroStore('Indique la cantidad de al menos un producto.', 400)
    return items


@administrador_requerido
def integracion_microstore(request):
    cliente = ClienteMicroStore()
    url_pantalla = reverse('courier:integracion_microstore')

    if request.method == 'POST':
        try:
            items = _items_del_formulario(request.POST)
            pedido = cliente.crear_pedido(items)
        except ErrorMicroStore as error:
            messages.error(request, f'El pedido no se creó: {error.mensaje}')
            return redirect(url_pantalla)

        codigo = codigo_de_pedido(pedido)
        unidades = sum(cantidad for _, cantidad in items)
        historial = request.session.get(SESION_PEDIDOS_MICROSTORE, [])
        historial.insert(0, {'fecha': timezone.localtime().strftime('%d/%m/%Y %H:%M'), 'codigo': codigo,
                             'productos': len(items), 'unidades': unidades, 'respuesta': pedido})
        request.session[SESION_PEDIDOS_MICROSTORE] = historial[:10]
        registrar(request, 'crear', modelo='Pedido MICRO-STORE', objeto_id=codigo[:40],
                  descripcion=f'Pedido en MICRO-STORE con {len(items)} producto(s) y {unidades} unidad(es). '
                              f'Código: {codigo or "sin código"}.'[:300])
        if codigo:
            messages.success(request, f'Pedido creado en MICRO-STORE. Código de seguimiento: {codigo}.')
            return redirect(f'{url_pantalla}?{urlencode({"codigo": codigo})}')
        messages.success(request, 'Pedido creado en MICRO-STORE (la respuesta no trae código de seguimiento).')
        return redirect(url_pantalla)

    productos = error_productos = None
    if cliente.configurado:
        try:
            productos = cliente.productos()
        except ErrorMicroStore as error:
            error_productos = error.mensaje

    codigo = request.GET.get('codigo', '').strip()
    seguimiento = error_seguimiento = None
    campos_seguimiento, listas_seguimiento = [], []
    if codigo and cliente.configurado:
        try:
            seguimiento = cliente.seguimiento(codigo)
            campos_seguimiento, listas_seguimiento = _tabular(seguimiento)
        except ErrorMicroStore as error:
            error_seguimiento = error.mensaje

    return render(request, 'courier/integracion/microstore.html', {
        'titulo': 'Integración con MICRO-STORE (API del profesor)',
        'configurado': cliente.configurado,
        'url_microstore': settings.MICROSTORE_API_URL,
        'productos': productos,
        'error_productos': error_productos,
        'max_cantidad': MAX_CANTIDAD,
        'codigo': codigo,
        'seguimiento': seguimiento,
        'seguimiento_json': json.dumps(seguimiento, ensure_ascii=False, indent=2) if seguimiento else '',
        'campos_seguimiento': campos_seguimiento,
        'listas_seguimiento': listas_seguimiento,
        'error_seguimiento': error_seguimiento,
        'pedidos': request.session.get(SESION_PEDIDOS_MICROSTORE, []),
    })
