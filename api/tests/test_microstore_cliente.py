"""Pruebas del cliente que consume la API /api/v1/ de MICRO-STORE (profesor).

No se llama al servidor real: se reemplaza la sesión de ``requests`` por una
falsa que devuelve las respuestas observadas en la API del profesor.
"""
from unittest import mock

import requests
from django.test import SimpleTestCase, override_settings

from api.clientes.microstore import ClienteMicroStore, ErrorMicroStore, codigo_de_pedido

URL = 'http://10.38.1.41:5001'
CONFIG = dict(MICROSTORE_API_URL=URL, MICROSTORE_API_TIMEOUT=5)
CODIGO = '3f2a1c9e-0000-4000-8000-000000000001'


def respuesta(estado, datos=None, no_json=False):
    r = mock.Mock(status_code=estado)
    if no_json:
        r.json.side_effect = ValueError('no es json')
    else:
        r.json.return_value = datos
    return r


class SesionFalsa:
    def __init__(self, rutas):
        self.rutas = rutas  # {(metodo, ruta): respuesta o excepción}
        self.llamadas = []

    def request(self, metodo, url, **kwargs):
        ruta = url.replace(URL, '')
        self.llamadas.append((metodo, ruta, kwargs))
        salida = self.rutas[(metodo, ruta)]
        if isinstance(salida, Exception):
            raise salida
        return salida


PRODUCTOS = ('GET', '/api/v1/products/')
PEDIDOS = ('POST', '/api/v1/orders/')
SEGUIMIENTO = ('GET', f'/api/v1/orders/{CODIGO}/')


@override_settings(**CONFIG)
class ClienteMicroStoreTests(SimpleTestCase):
    def cliente(self, rutas):
        self.sesion = SesionFalsa(rutas)
        return ClienteMicroStore(sesion=self.sesion)

    def test_productos_sin_credenciales_y_precio_entero(self):
        cliente = self.cliente({PRODUCTOS: respuesta(200, [
            {'id': 30, 'sku': 'MS-030', 'name': 'Amazfit Reloj Bip 5', 'price': '40000', 'stock': 71}])})
        productos = cliente.productos()
        self.assertEqual(productos[0]['price'], 40000)
        _, _, kwargs = self.sesion.llamadas[0]
        self.assertNotIn('Authorization', kwargs['headers'])
        self.assertEqual(kwargs['headers']['Accept'], 'application/json')
        self.assertEqual(kwargs['timeout'], 5)

    def test_productos_paginados(self):
        cliente = self.cliente({PRODUCTOS: respuesta(200, {'count': 1, 'results': [{'id': 1, 'price': '10'}]})})
        self.assertEqual(cliente.productos()[0]['id'], 1)

    def test_crear_pedido_envia_items(self):
        cliente = self.cliente({PEDIDOS: respuesta(201, {'tracking_code': CODIGO, 'status': 'pending'})})
        pedido = cliente.crear_pedido([(1, 2), (30, 1)])
        self.assertEqual(codigo_de_pedido(pedido), CODIGO)
        _, _, kwargs = self.sesion.llamadas[0]
        self.assertEqual(kwargs['json'], {'items': [{'product_id': 1, 'quantity': 2},
                                                    {'product_id': 30, 'quantity': 1}]})

    def test_crear_pedido_valida_antes_de_llamar(self):
        cliente = self.cliente({})
        with self.assertRaises(ErrorMicroStore):
            cliente.crear_pedido([])
        with self.assertRaises(ErrorMicroStore):
            cliente.crear_pedido([(1, 0)])
        with self.assertRaises(ErrorMicroStore):
            cliente.crear_pedido([(1, 1001)])
        self.assertEqual(self.sesion.llamadas, [])

    def test_rechazo_muestra_detail(self):
        cliente = self.cliente({PEDIDOS: respuesta(400, {'detail': 'Product 999999 was not found.'})})
        with self.assertRaises(ErrorMicroStore) as ctx:
            cliente.crear_pedido([(999999, 1)])
        self.assertEqual(ctx.exception.estado_http, 400)
        self.assertIn('Product 999999 was not found.', ctx.exception.mensaje)

    def test_seguimiento(self):
        cliente = self.cliente({SEGUIMIENTO: respuesta(200, {'tracking_code': CODIGO, 'status': 'shipped'})})
        self.assertEqual(cliente.seguimiento(CODIGO)['status'], 'shipped')

    def test_seguimiento_no_encontrado(self):
        cliente = self.cliente({SEGUIMIENTO: respuesta(404, {'detail': 'Tracking code not found.'})})
        with self.assertRaises(ErrorMicroStore) as ctx:
            cliente.seguimiento(CODIGO)
        self.assertEqual(ctx.exception.estado_http, 404)
        self.assertIn('Tracking code not found.', ctx.exception.mensaje)

    def test_servidor_apagado(self):
        cliente = self.cliente({PRODUCTOS: requests.ConnectionError()})
        with self.assertRaises(ErrorMicroStore) as ctx:
            cliente.productos()
        self.assertIn('No se pudo conectar con MICRO-STORE', ctx.exception.mensaje)

    def test_error_interno_y_no_json(self):
        with self.assertRaises(ErrorMicroStore):
            self.cliente({PRODUCTOS: respuesta(500, no_json=True)}).productos()
        with self.assertRaises(ErrorMicroStore):
            self.cliente({PRODUCTOS: respuesta(200, no_json=True)}).productos()

    @override_settings(MICROSTORE_API_URL='')
    def test_sin_configurar_no_llama(self):
        cliente = self.cliente({})
        self.assertFalse(cliente.configurado)
        with self.assertRaises(ErrorMicroStore) as ctx:
            cliente.productos()
        self.assertEqual(ctx.exception.estado_http, 503)
        self.assertEqual(self.sesion.llamadas, [])

    def test_codigo_de_pedido_en_distintas_claves(self):
        self.assertEqual(codigo_de_pedido({'code': 'A'}), 'A')
        self.assertEqual(codigo_de_pedido({'order': {'tracking_code': 'B'}}), 'B')
        self.assertEqual(codigo_de_pedido({'id': 5}), '')
        self.assertEqual(codigo_de_pedido({'id': CODIGO}), CODIGO)
        self.assertEqual(codigo_de_pedido(None), '')
