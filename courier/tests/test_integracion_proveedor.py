"""Pruebas de la pantalla "API publicada (v1)": Music Pro Courier como Proveedor."""
from unittest import mock

from django.urls import reverse
from django.utils import timezone

from courier.models import Envio, PagoServicio
from courier.views.integracion import ips_locales

from .base import PruebaBase


class IntegracionProveedorTests(PruebaBase):
    def setUp(self):
        self.url = reverse('courier:integracion_proveedor')

    def test_solo_administradores(self):
        self.iniciar_sesion(self.operador)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_muestra_servicios_cobros_y_pagos(self):
        Envio.objects.filter(pk=self.envio.pk).update(estado='entregado', costo=12000,
                                                      fecha_entrega_real=timezone.now())
        self.iniciar_sesion(self.admin)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, '/api/v1/cobros-pendientes/')
        self.assertContains(respuesta, '$12.000')
        self.assertEqual(respuesta.context['cobros_pendientes'], 1)

        PagoServicio.objects.create(envio=self.envio, monto=12000, id_transferencia='TX-45', registrado_por=self.admin)
        respuesta = self.client.get(self.url)
        self.assertContains(respuesta, 'TX-45')
        self.assertEqual(respuesta.context['cobros_pendientes'], 0)


class IpsLocalesTests(PruebaBase):
    def test_descarta_loopback_y_repetidas(self):
        respuesta_so = [(2, 1, 6, '', ('192.168.1.20', 0)), (2, 2, 17, '', ('192.168.1.20', 0)),
                        (2, 1, 6, '', ('127.0.1.1', 0)), (2, 1, 6, '', ('10.38.0.120', 0))]
        with mock.patch('courier.views.integracion.socket.getaddrinfo', return_value=respuesta_so):
            self.assertEqual(ips_locales(), ['10.38.0.120', '192.168.1.20'])
        with mock.patch('courier.views.integracion.socket.getaddrinfo', side_effect=OSError):
            self.assertEqual(ips_locales(), [])
