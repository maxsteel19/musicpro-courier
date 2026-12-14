from datetime import timedelta

from django.test import override_settings
from rest_framework_simplejwt.tokens import AccessToken

from courier.models import BloqueoAcceso, RegistroAuditoria

from .base import PruebaAPI


class LoginJWTTests(PruebaAPI):
    def test_login_valido_entrega_tokens_y_usuario(self):
        datos = self.token()
        self.assertIn('access', datos)
        self.assertIn('refresh', datos)
        self.assertEqual(datos['usuario']['username'], 'operador')
        self.assertEqual(datos['usuario']['rol'], 'operador')
        self.assertTrue(RegistroAuditoria.objects.filter(accion='login', username='operador').exists())

    def test_rol_de_administrador_y_sistema_externo(self):
        self.assertEqual(self.token(self.admin)['usuario']['rol'], 'administrador')
        self.assertEqual(self.token(self.sistema_tarjeta)['usuario']['rol'], 'sistema_externo')

    def test_credenciales_incorrectas_responden_401(self):
        respuesta = self.api.post('/api/v0/auth/login/', {'username': 'operador', 'password': 'mala'}, format='json')
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta.json()['codigo'], 'credenciales_invalidas')
        self.assertNotIn('access', respuesta.json())

    def test_faltan_campos_responde_400(self):
        respuesta = self.api.post('/api/v0/auth/login/', {'username': 'operador'}, format='json')
        self.assertEqual(respuesta.status_code, 400)
        self.assertIn('password', respuesta.json()['errores'])

    @override_settings(LOGIN_MAX_INTENTOS=3)
    def test_bloqueo_tras_intentos_fallidos(self):
        for _ in range(3):
            self.api.post('/api/v0/auth/login/', {'username': 'operador', 'password': 'mala'}, format='json')
        self.assertTrue(BloqueoAcceso.objects.get(username='operador').esta_bloqueado)
        # Ni siquiera la clave correcta entra mientras dure el bloqueo.
        respuesta = self.api.post('/api/v0/auth/login/', {'username': 'operador', 'password': 'ClaveSegura-2026!'},
                                  format='json')
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta.json()['codigo'], 'cuenta_bloqueada')

    def test_usuario_inactivo_no_obtiene_token(self):
        self.operador.is_active = False
        self.operador.save()
        respuesta = self.api.post('/api/v0/auth/login/', {'username': 'operador', 'password': 'ClaveSegura-2026!'},
                                  format='json')
        self.assertEqual(respuesta.status_code, 401)

    def test_me_devuelve_usuario_del_token(self):
        self.autenticar()
        respuesta = self.api.get('/api/v0/auth/me/')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json()['username'], 'operador')

    def test_sin_token_responde_401(self):
        respuesta = self.api.get('/api/v0/envios/')
        self.assertEqual(respuesta.status_code, 401)

    def test_token_expirado_responde_401_token_invalido(self):
        token = AccessToken.for_user(self.operador)
        token.set_exp(lifetime=-timedelta(minutes=1))
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        respuesta = self.api.get('/api/v0/envios/')
        self.assertEqual(respuesta.status_code, 401)
        self.assertEqual(respuesta.json()['codigo'], 'token_invalido')

    def test_token_alterado_responde_401(self):
        self.api.credentials(HTTP_AUTHORIZATION='Bearer abc.def.ghi')
        self.assertEqual(self.api.get('/api/v0/envios/').status_code, 401)

    def test_refresh_entrega_nuevo_access_y_rota(self):
        datos = self.token()
        respuesta = self.api.post('/api/v0/auth/refresh/', {'refresh': datos['refresh']}, format='json')
        self.assertEqual(respuesta.status_code, 200)
        self.assertIn('access', respuesta.json())
        # El refresh anterior quedó en la lista negra.
        repetido = self.api.post('/api/v0/auth/refresh/', {'refresh': datos['refresh']}, format='json')
        self.assertEqual(repetido.status_code, 401)

    def test_logout_invalida_refresh(self):
        datos = self.autenticar()
        respuesta = self.api.post('/api/v0/auth/logout/', {'refresh': datos['refresh']}, format='json')
        self.assertEqual(respuesta.status_code, 204)
        self.assertEqual(self.api.post('/api/v0/auth/refresh/', {'refresh': datos['refresh']}, format='json')
                         .status_code, 401)
        self.assertEqual(self.api.post('/api/v0/auth/logout/', {}, format='json').status_code, 400)
