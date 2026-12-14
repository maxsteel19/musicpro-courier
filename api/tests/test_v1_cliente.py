"""Pruebas del cliente que consume la API /api/v1/ de Tarjeta.

No se llama al servidor real del compañero: se reemplaza la sesión de
``requests`` por una falsa que devuelve las respuestas documentadas por
BeatPay Virtual (docs/API_INTEGRACION_V1.md de su repositorio).
"""
from unittest import mock

import requests
from django.core.cache import cache
from django.test import override_settings

from api.clientes.pagos import pagar_con_tarjeta
from api.clientes.tarjeta import ClienteTarjeta, ErrorTarjeta
from courier.models import RegistroAuditoria, TransferenciaTarjeta

from .base import PruebaAPI

CONFIG = dict(TARJETA_API_URL='http://10.38.0.115:8000', TARJETA_API_USUARIO='musicpro_courier',
              TARJETA_API_CLAVE='clave-servicio', TARJETA_API_TIMEOUT=5)


def respuesta(estado, datos=None, texto=None):
    r = mock.Mock(status_code=estado)
    if texto is not None:
        r.json.side_effect = ValueError('no es json')
    else:
        r.json.return_value = datos
    return r


class SesionFalsa:
    """Imita ``requests.Session``: responde según método y ruta, y guarda las llamadas."""

    def __init__(self, rutas):
        self.rutas = rutas  # {(metodo, ruta): [respuesta, ...] o excepción}
        self.llamadas = []

    def request(self, metodo, url, **kwargs):
        ruta = url.replace(CONFIG['TARJETA_API_URL'], '')
        self.llamadas.append((metodo, ruta, kwargs))
        salida = self.rutas[(metodo, ruta)]
        if isinstance(salida, Exception):
            raise salida
        return salida.pop(0) if isinstance(salida, list) else salida


LOGIN = ('POST', '/api/v0/auth/login/')
CUENTA = ('GET', '/api/v1/cuentas/propia/')
SALDO = ('GET', '/api/v1/cuentas/propia/saldo/')
TRANSFERIR = ('POST', '/api/v1/transferencias/')


def rutas_ok(saldo=50000):
    return {
        LOGIN: respuesta(200, {'access': 'tok-1', 'refresh': 'ref-1'}),
        CUENTA: respuesta(200, {'id': 3, 'titular': 'Music Pro Courier', 'estado': 'Activa'}),
        SALDO: respuesta(200, {'id': 3, 'saldo_disponible': saldo, 'moneda': 'CLP', 'estado': 'Activa'}),
        TRANSFERIR: respuesta(201, {'id': 10, 'estado': 'Completado', 'monto': 10000}),
    }


@override_settings(**CONFIG)
class ClienteTarjetaTests(PruebaAPI):
    def cliente(self, rutas):
        self.sesion = SesionFalsa(rutas)
        return ClienteTarjeta(sesion=self.sesion)

    def test_envia_jwt_bearer_y_json(self):
        cliente = self.cliente(rutas_ok())
        self.assertEqual(cliente.cuenta_propia()['id'], 3)
        metodo, ruta, kwargs = self.sesion.llamadas[0]
        self.assertEqual((metodo, ruta), LOGIN)
        self.assertEqual(kwargs['json'], {'username': 'musicpro_courier', 'password': 'clave-servicio'})
        self.assertEqual(kwargs['timeout'], 5)
        _, _, kwargs = self.sesion.llamadas[1]
        self.assertEqual(kwargs['headers']['Authorization'], 'Bearer tok-1')
        self.assertEqual(kwargs['headers']['Accept'], 'application/json')

    def test_reutiliza_token_en_cache(self):
        cliente = self.cliente(rutas_ok())
        cliente.cuenta_propia()
        cliente.saldo()
        self.assertEqual([ll[:2] for ll in self.sesion.llamadas], [LOGIN, CUENTA, SALDO])

    def test_token_vencido_se_renueva_y_reintenta(self):
        cache.set('tarjeta_api_access_token', 'viejo')
        rutas = rutas_ok()
        rutas[SALDO] = [respuesta(401, {'detail': 'Token expirado'}),
                        respuesta(200, {'saldo_disponible': '700', 'moneda': 'CLP'})]
        cliente = self.cliente(rutas)
        self.assertEqual(cliente.saldo()['saldo_disponible'], 700)
        self.assertEqual([ll[:2] for ll in self.sesion.llamadas], [SALDO, LOGIN, SALDO])

    def test_credenciales_rechazadas(self):
        cliente = self.cliente({LOGIN: respuesta(400, {'non_field_errors': ['Credenciales inválidas.']})})
        with self.assertRaises(ErrorTarjeta) as error:
            cliente.cuenta_propia()
        self.assertEqual(error.exception.estado_http, 401)

    def test_403_y_404(self):
        rutas = rutas_ok()
        rutas[CUENTA] = respuesta(403, {'detail': 'No autorizado'})
        rutas[SALDO] = respuesta(404, {'detail': 'No se encontró una cuenta asociada a este sistema.'})
        cliente = self.cliente(rutas)
        with self.assertRaises(ErrorTarjeta) as error:
            cliente.cuenta_propia()
        self.assertEqual(error.exception.estado_http, 403)
        with self.assertRaises(ErrorTarjeta) as error:
            cliente.saldo()
        self.assertIn('No se encontró una cuenta', error.exception.mensaje)

    def test_error_500_de_tarjeta_no_expone_detalles(self):
        rutas = rutas_ok()
        rutas[LOGIN] = respuesta(500, texto='<html>Traceback...</html>')
        with self.assertRaises(ErrorTarjeta) as error:
            self.cliente(rutas).cuenta_propia()
        self.assertEqual(error.exception.estado_http, 502)
        self.assertNotIn('Traceback', error.exception.mensaje)

    def test_servidor_apagado_o_lento(self):
        with self.assertRaises(ErrorTarjeta) as error:
            self.cliente({LOGIN: requests.ConnectionError()}).cuenta_propia()
        self.assertEqual(error.exception.estado_http, 502)
        self.assertIn('10.38.0.115', error.exception.mensaje)
        with self.assertRaises(ErrorTarjeta) as error:
            self.cliente({LOGIN: requests.Timeout()}).cuenta_propia()
        self.assertEqual(error.exception.estado_http, 504)

    def test_respuesta_con_formato_inesperado(self):
        rutas = rutas_ok()
        rutas[SALDO] = respuesta(200, {'otro': 1})
        with self.assertRaises(ErrorTarjeta):
            self.cliente(rutas).saldo()

    @override_settings(TARJETA_API_URL='')
    def test_sin_configurar(self):
        cliente = ClienteTarjeta(sesion=SesionFalsa({}))
        self.assertFalse(cliente.configurado)
        with self.assertRaises(ErrorTarjeta) as error:
            cliente.saldo()
        self.assertEqual(error.exception.estado_http, 503)


@override_settings(**CONFIG)
class PagoConTarjetaTests(PruebaAPI):
    def pagar(self, rutas, monto=10000):
        self.sesion = SesionFalsa(rutas)
        return pagar_con_tarjeta(usuario=self.admin, cuenta_destino=7, monto=monto, descripcion='Pago viaje',
                                 viaje=self.viaje, cliente=ClienteTarjeta(sesion=self.sesion))

    def test_pago_exitoso_usa_los_tres_servicios(self):
        registro = self.pagar(rutas_ok())
        self.assertEqual(registro.estado, 'completada')
        self.assertEqual(registro.id_transferencia, '10')
        self.assertEqual(registro.cuenta_origen, '3')
        self.assertEqual(registro.saldo_antes, 50000)
        self.assertEqual([ll[:2] for ll in self.sesion.llamadas], [LOGIN, CUENTA, SALDO, TRANSFERIR])
        cuerpo = self.sesion.llamadas[-1][2]['json']
        self.assertEqual(cuerpo['cuenta_origen'], 3)
        self.assertEqual(cuerpo['cuenta_destino'], 7)
        self.assertEqual(cuerpo['identificador_externo'], registro.identificador_externo)

    def test_saldo_insuficiente_no_transfiere(self):
        registro = self.pagar(rutas_ok(saldo=500))
        self.assertEqual(registro.estado, 'rechazada')
        self.assertIn('Saldo insuficiente', registro.mensaje)
        self.assertNotIn(TRANSFERIR, [ll[:2] for ll in self.sesion.llamadas])

    def test_rechazo_de_tarjeta_queda_registrado(self):
        rutas = rutas_ok()
        rutas[TRANSFERIR] = respuesta(400, {'detail': 'La cuenta de destino no está habilitada.'})
        registro = self.pagar(rutas)
        self.assertEqual(registro.estado, 'rechazada')
        self.assertIn('no está habilitada', registro.mensaje)

    def test_caida_de_tarjeta_queda_como_error(self):
        rutas = rutas_ok()
        rutas[TRANSFERIR] = requests.ConnectionError()
        self.assertEqual(self.pagar(rutas).estado, 'error')
        self.assertEqual(TransferenciaTarjeta.objects.count(), 1)


@override_settings(**CONFIG)
class PantallaIntegracionTests(PruebaAPI):
    def test_solo_administradores(self):
        self.iniciar_sesion(self.operador)
        self.assertEqual(self.client.get('/integracion/tarjeta/').status_code, 403)

    def test_muestra_cuenta_y_saldo(self):
        self.iniciar_sesion(self.admin)
        with mock.patch('api.clientes.tarjeta.requests.Session', return_value=SesionFalsa(rutas_ok())):
            respuesta_web = self.client.get('/integracion/tarjeta/')
        self.assertEqual(respuesta_web.status_code, 200)
        self.assertContains(respuesta_web, 'Music Pro Courier')
        self.assertContains(respuesta_web, '$50.000')

    def test_muestra_error_si_tarjeta_no_responde(self):
        self.iniciar_sesion(self.admin)
        with mock.patch('api.clientes.tarjeta.requests.Session',
                        return_value=SesionFalsa({LOGIN: requests.ConnectionError()})):
            respuesta_web = self.client.get('/integracion/tarjeta/')
        self.assertContains(respuesta_web, 'No se pudo conectar con Tarjeta')

    def test_pagar_desde_la_pantalla(self):
        self.iniciar_sesion(self.admin)
        with mock.patch('api.clientes.tarjeta.requests.Session', return_value=SesionFalsa(rutas_ok())):
            respuesta_web = self.client.post('/integracion/tarjeta/', {
                'viaje': self.viaje.pk, 'cuenta_destino': 7, 'monto': 10000, 'descripcion': 'Pago viaje'})
        self.assertRedirects(respuesta_web, '/integracion/tarjeta/', fetch_redirect_response=False)
        registro = TransferenciaTarjeta.objects.get()
        self.assertEqual(registro.estado, 'completada')
        self.assertEqual(registro.viaje, self.viaje)
        self.assertTrue(RegistroAuditoria.objects.filter(modelo='Transferencia en Tarjeta').exists())

    def test_formulario_invalido(self):
        self.iniciar_sesion(self.admin)
        respuesta_web = self.client.post('/integracion/tarjeta/', {'cuenta_destino': 0, 'monto': ''})
        self.assertEqual(respuesta_web.status_code, 200)
        self.assertFalse(TransferenciaTarjeta.objects.exists())


class IpsLocalesTests(PruebaAPI):
    def test_descarta_loopback_y_repetidas(self):
        from courier.views.integracion import ips_locales
        respuesta_so = [(2, 1, 6, '', ('192.168.1.20', 0)), (2, 2, 17, '', ('192.168.1.20', 0)),
                        (2, 1, 6, '', ('127.0.1.1', 0)), (2, 1, 6, '', ('10.38.0.120', 0))]
        with mock.patch('courier.views.integracion.socket.getaddrinfo', return_value=respuesta_so):
            self.assertEqual(ips_locales(), ['10.38.0.120', '192.168.1.20'])
        with mock.patch('courier.views.integracion.socket.getaddrinfo', side_effect=OSError):
            self.assertEqual(ips_locales(), [])
