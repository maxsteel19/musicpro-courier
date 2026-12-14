from courier.models import Envio, PagoServicio, RegistroAuditoria

from .base import PruebaAPI


class EnviosCRUDTests(PruebaAPI):
    def setUp(self):
        super().setUp()
        self.autenticar()

    def datos_nuevos(self, **extra):
        datos = {'numero_envio': 'env-api-1', 'sucursal_origen': self.santiago.pk,
                 'sucursal_destino': self.valpo.pk, 'paquete': self.paquete.pk, 'prioridad': 'alta'}
        datos.update(extra)
        return datos

    def test_listar_envios(self):
        respuesta = self.api.get('/api/v0/envios/')
        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['count'], 1)
        envio = cuerpo['results'][0]
        self.assertEqual(envio['numero_envio'], 'ENV-T-1')
        self.assertEqual(envio['sucursal_destino_nombre'], 'Sucursal Valparaíso')
        self.assertFalse(envio['pagado'])

    def test_filtros_de_listado(self):
        self.assertEqual(self.api.get('/api/v0/envios/?q=guitarra').json()['count'], 1)
        self.assertEqual(self.api.get('/api/v0/envios/?q=nada').json()['count'], 0)
        self.assertEqual(self.api.get('/api/v0/envios/?estado=entregado').json()['count'], 0)
        self.assertEqual(self.api.get('/api/v0/envios/?pagado=false').json()['count'], 1)

    def test_consultar_envio(self):
        respuesta = self.api.get(f'/api/v0/envios/{self.envio.pk}/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()['viaje_codigo'], self.viaje.codigo)

    def test_envio_inexistente_404(self):
        respuesta = self.api.get('/api/v0/envios/99999/')
        self.assertEqual(respuesta.status_code, 404)
        self.assertEqual(respuesta.json()['codigo'], 'no_encontrado')

    def test_crear_envio_calcula_costo_y_registra_creador(self):
        respuesta = self.api.post('/api/v0/envios/', self.datos_nuevos(), format='json')
        self.assertEqual(respuesta.status_code, 201, respuesta.content)
        cuerpo = respuesta.json()
        self.assertEqual(cuerpo['numero_envio'], 'ENV-API-1')
        envio = Envio.objects.get(pk=cuerpo['id'])
        # 4990 + 5 kg * 700 = 8490, con 20 % por prioridad alta = 10188 → 10190
        self.assertEqual(envio.costo, 10190)
        self.assertEqual(envio.creado_por, self.operador)
        self.assertTrue(RegistroAuditoria.objects.filter(accion='crear', objeto_id=str(envio.pk)).exists())

    def test_crear_con_datos_invalidos_400(self):
        respuesta = self.api.post('/api/v0/envios/', self.datos_nuevos(
            numero_envio='ENV-T-1', sucursal_destino=self.santiago.pk, progreso=150), format='json')
        self.assertEqual(respuesta.status_code, 400)
        errores = respuesta.json()
        self.assertIn('numero_envio', errores)  # duplicado
        self.assertIn('progreso', errores)      # mayor a 100

    def test_destino_igual_al_origen_400(self):
        respuesta = self.api.post('/api/v0/envios/', self.datos_nuevos(sucursal_destino=self.santiago.pk),
                                  format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('sucursal_destino', respuesta.json())

    def test_actualizar_completo_put(self):
        datos = self.datos_nuevos(numero_envio='ENV-T-1', estado='entregado', costo=15000)
        respuesta = self.api.put(f'/api/v0/envios/{self.envio.pk}/', datos, format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        self.envio.refresh_from_db()
        self.assertEqual(self.envio.estado, 'entregado')
        self.assertEqual(self.envio.progreso, 100)
        self.assertIsNotNone(self.envio.fecha_entrega_real)
        self.assertEqual(self.envio.costo, 15000)

    def test_actualizar_parcial_patch(self):
        respuesta = self.api.patch(f'/api/v0/envios/{self.envio.pk}/', {'prioridad': 'urgente'}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()['prioridad_display'], 'Urgente')
        self.assertEqual(Envio.objects.get(pk=self.envio.pk).prioridad, 'urgente')

    def test_operador_no_puede_eliminar_403(self):
        respuesta = self.api.delete(f'/api/v0/envios/{self.envio.pk}/')
        self.assertEqual(respuesta.status_code, 403)
        self.assertTrue(Envio.objects.filter(pk=self.envio.pk).exists())

    def test_administrador_elimina_204(self):
        self.autenticar(self.admin)
        respuesta = self.api.delete(f'/api/v0/envios/{self.envio.pk}/')
        self.assertEqual(respuesta.status_code, 204)
        self.assertFalse(Envio.objects.filter(pk=self.envio.pk).exists())

    def test_envio_pagado_no_se_elimina_ni_cambia_costo(self):
        PagoServicio.objects.create(envio=self.envio, monto=self.envio.costo, id_transferencia='TX-1')
        self.autenticar(self.admin)
        self.assertEqual(self.api.delete(f'/api/v0/envios/{self.envio.pk}/').status_code, 409)
        respuesta = self.api.patch(f'/api/v0/envios/{self.envio.pk}/', {'costo': 1}, format='json')
        self.assertEqual(respuesta.status_code, 400)

    def test_sistema_externo_no_usa_api_interna_403(self):
        self.autenticar(self.sistema_tarjeta)
        self.assertEqual(self.api.get('/api/v0/envios/').status_code, 403)

    def test_catalogos(self):
        respuesta = self.api.get('/api/v0/catalogos/')
        self.assertEqual(respuesta.status_code, 200)
        cuerpo = respuesta.json()
        self.assertEqual(len(cuerpo['sucursales']), 2)
        self.assertEqual([v['id'] for v in cuerpo['viajes']], [self.viaje_programado.pk])
        self.assertIn({'valor': 'entregado', 'texto': 'Entregado'}, cuerpo['estados'])
