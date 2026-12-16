from io import StringIO

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.utils import timezone

from courier.models import Envio, PagoServicio, RegistroAuditoria

from .base import PruebaAPI


class ProveedorV1Tests(PruebaAPI):
    def setUp(self):
        super().setUp()
        Envio.objects.filter(pk=self.envio.pk).update(estado='entregado', costo=12000,
                                                      fecha_entrega_real=timezone.now())
        self.envio.refresh_from_db()
        datos = self.api.post('/api/v1/auth/token/', {'username': 'sistema_externo',
                                                       'password': 'ClaveSegura-2026!'}, format='json').json()
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {datos["access"]}')

    # --- Seguridad --------------------------------------------------------
    def test_sin_token_401(self):
        self.api.credentials()
        for url in ('/api/v1/cobros-pendientes/', f'/api/v1/envios/{self.envio.pk}/seguimiento/',
                    '/api/v1/tarifas/?peso=1'):
            self.assertEqual(self.api.get(url).status_code, 401, url)
        self.assertEqual(self.api.post('/api/v1/pagos-servicio/', {}, format='json').status_code, 401)

    def test_operador_interno_no_usa_api_de_integracion_403(self):
        self.autenticar(self.operador)
        respuesta = self.api.get('/api/v1/cobros-pendientes/')
        self.assertEqual(respuesta.status_code, 403)
        self.assertEqual(respuesta.json()['codigo'], 'sin_permiso')

    # --- GET cobros pendientes -------------------------------------------
    def test_cobros_pendientes_lista_entregados_sin_pago(self):
        respuesta = self.api.get('/api/v1/cobros-pendientes/')
        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['cantidad'], 1)
        self.assertEqual(cuerpo['total'], 12000)
        self.assertEqual(cuerpo['cobros'][0]['numero_envio'], 'ENV-T-1')
        self.assertEqual(cuerpo['cobros'][0]['moneda'], 'CLP')

    def test_cobros_pendientes_filtro_desde(self):
        self.assertEqual(self.api.get('/api/v1/cobros-pendientes/?desde=2999-01-01').json()['cantidad'], 0)
        self.assertEqual(self.api.get('/api/v1/cobros-pendientes/?desde=ayer').status_code, 400)

    # --- POST pagos de servicio ------------------------------------------
    def test_registrar_pago(self):
        respuesta = self.api.post('/api/v1/pagos-servicio/', {
            'envio_id': self.envio.pk, 'monto': 12000, 'id_transferencia': '45', 'cuenta_origen': '3',
        }, format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['estado_pago'], 'pagado')
        self.assertEqual(cuerpo['numero_envio'], 'ENV-T-1')
        pago = PagoServicio.objects.get(pk=cuerpo['pago_id'])
        self.assertEqual(pago.registrado_por, self.sistema_externo)
        self.assertTrue(RegistroAuditoria.objects.filter(modelo='Pago de servicio').exists())
        # Ya no aparece como cobro pendiente.
        self.assertEqual(self.api.get('/api/v1/cobros-pendientes/').json()['cantidad'], 0)

    def test_pago_por_numero_de_envio(self):
        respuesta = self.api.post('/api/v1/pagos-servicio/', {
            'numero_envio': 'env-t-1', 'monto': 12000, 'id_transferencia': 'TX-9'}, format='json')
        self.assertEqual(respuesta.status_code, 201)

    def test_pago_duplicado_409(self):
        datos = {'envio_id': self.envio.pk, 'monto': 12000, 'id_transferencia': '45'}
        self.api.post('/api/v1/pagos-servicio/', datos, format='json')
        respuesta = self.api.post('/api/v1/pagos-servicio/', dict(datos, id_transferencia='46'), format='json')
        self.assertEqual(respuesta.status_code, 409)
        self.assertEqual(respuesta.json()['codigo'], 'ya_pagado')
        repetida = self.api.post('/api/v1/pagos-servicio/', datos, format='json')
        self.assertEqual(repetida.status_code, 400)
        self.assertIn('id_transferencia', repetida.json())

    def test_pago_con_monto_distinto_400(self):
        respuesta = self.api.post('/api/v1/pagos-servicio/', {
            'envio_id': self.envio.pk, 'monto': 100, 'id_transferencia': '45'}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('monto', respuesta.json())

    def test_pago_de_envio_no_entregado_409(self):
        Envio.objects.filter(pk=self.envio.pk).update(estado='en_ruta')
        respuesta = self.api.post('/api/v1/pagos-servicio/', {
            'envio_id': self.envio.pk, 'monto': 12000, 'id_transferencia': '45'}, format='json')
        self.assertEqual(respuesta.status_code, 409)

    def test_pago_de_envio_inexistente_404_y_campos_faltantes_400(self):
        respuesta = self.api.post('/api/v1/pagos-servicio/', {
            'envio_id': 9999, 'monto': 1, 'id_transferencia': '45'}, format='json')
        self.assertEqual(respuesta.status_code, 404)
        respuesta = self.api.post('/api/v1/pagos-servicio/', {'monto': -5}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertEqual(set(respuesta.json()), {'monto', 'id_transferencia'})

    def test_json_mal_formado_400(self):
        respuesta = self.api.generic('POST', '/api/v1/pagos-servicio/', '{malo', content_type='application/json')
        self.assertEqual(respuesta.status_code, 400)

    # --- GET seguimiento --------------------------------------------------
    def test_seguimiento(self):
        respuesta = self.api.get(f'/api/v1/envios/{self.envio.pk}/seguimiento/')
        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['estado'], 'entregado')
        self.assertEqual(cuerpo['viaje']['vehiculo'], 'BCDF-12')
        self.assertEqual(cuerpo['viaje']['conductor'], 'Ana Rojas')
        self.assertEqual(cuerpo['incidencias'][0]['descripcion'], 'Atraso')
        self.assertFalse(cuerpo['pagado'])
        self.assertEqual(self.api.get('/api/v1/envios/9999/seguimiento/').status_code, 404)

    # --- GET tarifas ------------------------------------------------------
    def test_tarifas(self):
        cuerpo = self.api.get('/api/v1/tarifas/?peso=5&prioridad=urgente').json()
        self.assertEqual(cuerpo['total'], 12740)  # (4990 + 3500) * 1.5 = 12735 → 12740
        self.assertEqual(self.api.get('/api/v1/tarifas/?peso=-1&prioridad=x').status_code, 400)


class ComandoUsuarioIntegracionTests(PruebaAPI):
    def test_crea_usuario_en_grupo_externo(self):
        salida = StringIO()
        call_command('crear_usuario_integracion', 'otro_sistema', stdout=salida)
        usuario = get_user_model().objects.get(username='otro_sistema')
        self.assertTrue(usuario.groups.filter(name=settings.GRUPO_SISTEMAS_EXTERNOS).exists())
        self.assertFalse(usuario.is_staff)
        self.assertIn('Contraseña:', salida.getvalue())


class UsuarioServicioSinPanelWebTests(PruebaAPI):
    def test_usuario_de_servicio_no_entra_al_panel(self):
        self.client.force_login(self.sistema_externo)
        respuesta = self.client.get('/panel/')
        self.assertRedirects(respuesta, '/cuentas/login/', fetch_redirect_response=False)
        self.assertNotIn('_auth_user_id', self.client.session)
