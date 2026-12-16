"""Pruebas de la pantalla "Integración MICRO-STORE" (sin llamar al servidor real)."""
from unittest import mock

from django.urls import reverse

from api.clientes.microstore import ErrorMicroStore
from courier.models import RegistroAuditoria

from .base import PruebaBase

CODIGO = '3f2a1c9e-0000-4000-8000-000000000001'
PRODUCTOS = [{'id': 1, 'sku': 'MS-001', 'name': 'Samsung Galaxy A55', 'price': 776000, 'stock': 5,
              'category_name': 'Celulares', 'supplier_name': 'Samsung'}]


class IntegracionMicroStoreTests(PruebaBase):
    def setUp(self):
        self.url = reverse('courier:integracion_microstore')
        parche = mock.patch('courier.views.integracion.ClienteMicroStore')
        self.cliente = parche.start().return_value
        self.addCleanup(parche.stop)
        self.cliente.configurado = True
        self.cliente.productos.return_value = PRODUCTOS

    def test_operador_no_puede_entrar(self):
        self.iniciar_sesion(self.operador)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_muestra_productos(self):
        self.iniciar_sesion(self.admin)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'Samsung Galaxy A55')
        self.assertContains(respuesta, 'name="cantidad_1"')

    def test_crear_pedido_redirige_al_seguimiento(self):
        self.iniciar_sesion(self.admin)
        self.cliente.crear_pedido.return_value = {'tracking_code': CODIGO}
        respuesta = self.client.post(self.url, {'cantidad_1': '2', 'cantidad_30': ''})
        self.assertRedirects(respuesta, f'{self.url}?codigo={CODIGO}', fetch_redirect_response=False)
        self.cliente.crear_pedido.assert_called_once_with([(1, 2)])
        self.assertEqual(self.client.session['microstore_pedidos'][0]['codigo'], CODIGO)
        self.assertTrue(RegistroAuditoria.objects.filter(modelo='Pedido MICRO-STORE', objeto_id=CODIGO).exists())

    def test_pedido_sin_cantidades_no_llama_al_servidor(self):
        self.iniciar_sesion(self.admin)
        respuesta = self.client.post(self.url, {'cantidad_1': '0'}, follow=True)
        self.assertContains(respuesta, 'Indique la cantidad de al menos un producto.')
        self.cliente.crear_pedido.assert_not_called()

    def test_rechazo_de_microstore(self):
        self.iniciar_sesion(self.admin)
        self.cliente.crear_pedido.side_effect = ErrorMicroStore('MICRO-STORE: Product 1 out of stock.', 400)
        respuesta = self.client.post(self.url, {'cantidad_1': '9'}, follow=True)
        self.assertContains(respuesta, 'El pedido no se creó: MICRO-STORE: Product 1 out of stock.')

    def test_seguimiento_muestra_campos_e_items(self):
        self.iniciar_sesion(self.admin)
        self.cliente.seguimiento.return_value = {
            'tracking_code': CODIGO, 'status': 'shipped', 'total': 0,
            'items': [{'product_id': 1, 'quantity': 2}]}
        respuesta = self.client.get(self.url, {'codigo': CODIGO})
        self.assertContains(respuesta, 'shipped')
        self.assertContains(respuesta, 'product_id')
        self.cliente.seguimiento.assert_called_once_with(CODIGO)

    def test_servidor_del_profesor_apagado(self):
        self.iniciar_sesion(self.admin)
        self.cliente.productos.side_effect = ErrorMicroStore('No se pudo conectar con MICRO-STORE en http://x.', 502)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'No se pudo conectar con MICRO-STORE')
