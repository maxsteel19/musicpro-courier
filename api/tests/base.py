"""Utilidades comunes para las pruebas de la API."""
from django.conf import settings
from django.contrib.auth.models import Group
from django.core.cache import cache
from rest_framework.test import APIClient

from courier.tests.base import CLAVE, PruebaBase, Usuario


class PruebaAPI(PruebaBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        grupo, _ = Group.objects.get_or_create(name=settings.GRUPO_SISTEMAS_EXTERNOS)
        cls.sistema_externo = Usuario.objects.create_user('sistema_externo', 'api@sistema-externo.cl', CLAVE)
        cls.sistema_externo.groups.add(grupo)

    def setUp(self):
        cache.clear()  # reinicia el límite de intentos de login entre pruebas
        self.api = APIClient()

    def token(self, usuario=None, clave=CLAVE):
        usuario = usuario or self.operador
        respuesta = self.api.post('/api/v0/auth/login/', {'username': usuario.username, 'password': clave},
                                  format='json')
        self.assertEqual(respuesta.status_code, 200, respuesta.content)
        return respuesta.json()

    def autenticar(self, usuario=None):
        datos = self.token(usuario)
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {datos["access"]}')
        return datos
