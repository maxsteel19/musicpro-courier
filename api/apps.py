from django.apps import AppConfig


class ApiConfig(AppConfig):
    """API RESTful de Music Pro Courier (Evaluación 4).

    - ``/api/v0/``: API interna que consume la app React del propio proyecto.
    - ``/api/v1/``: API de integración con otros sistemas (rol Proveedor) y
      cliente HTTP para consumir el sistema Tarjeta del compañero (rol Cliente).
    """

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'api'
    verbose_name = 'API REST'
