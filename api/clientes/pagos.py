"""Caso de uso: Music Pro Courier paga desde su cuenta en BeatPay Virtual.

Usa los tres servicios consumidos de Tarjeta en un flujo real:

1. Consulta la **cuenta propia** para saber el número de cuenta de origen.
2. Consulta el **saldo** y no envía la transferencia si no alcanza.
3. Registra la **transferencia** y guarda el resultado en la base de datos
   (``TransferenciaTarjeta``), también cuando falla, para dejar trazabilidad.
"""
import secrets

from django.utils import timezone

from courier.models import TransferenciaTarjeta

from .tarjeta import ClienteTarjeta, ErrorTarjeta


def nuevo_identificador():
    return f'MPC-{timezone.localtime():%Y%m%d%H%M%S}-{secrets.token_hex(3).upper()}'


def pagar_con_tarjeta(*, usuario, cuenta_destino, monto, descripcion, viaje=None, cliente=None):
    cliente = cliente or ClienteTarjeta()
    registro = TransferenciaTarjeta(
        viaje=viaje, cuenta_destino=str(cuenta_destino), monto=monto, descripcion=descripcion,
        identificador_externo=nuevo_identificador(), creado_por=usuario,
    )
    try:
        cuenta = cliente.cuenta_propia()
        registro.cuenta_origen = str(cuenta['id'])
        saldo = cliente.saldo()['saldo_disponible']
        registro.saldo_antes = saldo
        if saldo < monto:
            registro.estado = 'rechazada'
            registro.mensaje = f'Saldo insuficiente en BeatPay: disponible ${saldo:,} y se requieren ${monto:,}.' \
                .replace(',', '.')
        else:
            respuesta = cliente.transferir(
                cuenta_origen=cuenta['id'], cuenta_destino=cuenta_destino, monto=monto,
                descripcion=descripcion, identificador_externo=registro.identificador_externo,
            )
            registro.id_transferencia = str(respuesta['id'])
            registro.estado = 'completada'
            registro.mensaje = f'Tarjeta informó estado "{respuesta.get("estado", "Completado")}".'
    except ErrorTarjeta as error:
        registro.estado = 'rechazada' if error.es_rechazo else 'error'
        registro.mensaje = error.mensaje[:255]
    registro.save()
    return registro
