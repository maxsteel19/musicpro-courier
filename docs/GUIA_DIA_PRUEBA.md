# Guía para el día de la prueba (PC de la universidad)

Objetivo: levantar Music Pro Courier en un PC del laboratorio, en la **misma red local** que el servidor **MICRO-STORE del profesor** (`http://10.38.1.41:5001`), y demostrar las dos etapas de la defensa.

## 0. Llevar preparado (no está en GitHub)

- Una contraseña para el usuario administrador, que se crea en el paso 3. Debe tener letras, números y un símbolo, por ejemplo `Admin-2026!x`.
- La IP y el puerto del servidor del profesor, si cambian respecto de `10.38.1.41:5001`.
- Este repositorio actualizado en GitHub (`main`).

## 1. Revisar lo instalado en el PC

Abra una terminal (`cmd`):

```bash
python --version
```
```bash
node --version
```
```bash
git --version
```

Se necesita **Python 3.12 o superior**, Node 20 o superior y Git. Con Python 3.10 o 3.11, `pip` instala Django 5.2 y el servidor falla al arrancar con un error de `django.utils.csp`.

- Si **falta Python** y no tiene permisos de administrador: en el instalador de python.org desmarque "Use admin privileges" y marque "Add python.exe to PATH". Así se instala solo para su usuario.
- Si **falta Node**: descargue el `.zip` de nodejs.org, descomprímalo y use `npm` desde esa carpeta.
- Si **falta Git**: en GitHub pulse **Code → Download ZIP** y descomprímalo.

## 2. Descargar e instalar el proyecto

```bash
git clone https://github.com/maxsteel19/musicpro-courier.git
```
```bash
cd musicpro-courier
```
```bash
python -m venv venv
```
```bash
venv\Scripts\activate
```
```bash
pip install -r requirements.txt
```
```bash
copy .env.example .env
```

Si usa PowerShell y aparece "la ejecución de scripts está deshabilitada", ejecute antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` y active el entorno con `venv\Scripts\Activate.ps1`.

## 3. Base de datos y usuarios

En el archivo `.env`, se recomienda `DB_ENGINE=sqlite` en el laboratorio: no necesita instalar nada. Use MySQL solo si el PC tiene MySQL 8.4 o superior, porque Django 6 no funciona con versiones anteriores.

```bash
python manage.py migrate
```
```bash
python manage.py seed_courier
```
```bash
python manage.py createsuperuser
```

Si el profesor u otro sistema va a consumir sus servicios `/api/v1/`, cree su usuario de servicio:

```bash
python manage.py crear_usuario_integracion sistema_externo
```

El comando imprime la contraseña: entréguela por un canal privado, nunca en GitHub.

## 4. Conectar con el servidor del profesor

1. Busque su IP con `ipconfig`: es la "Dirección IPv4" del adaptador Ethernet o Wi-Fi, por ejemplo `10.38.0.120`.
2. Complete el `.env`:
   ```
   DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,10.38.0.120
   MICROSTORE_API_URL=http://10.38.1.41:5001
   MICROSTORE_API_TIMEOUT=5
   ```
3. Levante Django escuchando en la red:
   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```
   Si Windows pregunta por el firewall, permita el acceso en **redes privadas**. Si el PC no lo permite, pida ayuda al encargado del laboratorio.
4. Abra `http://127.0.0.1:8000/cuentas/login/`, entre con su administrador y acepte el acuerdo de uso de datos.
5. **Pruebe la conexión:**
   - **Usted llega al profesor:** en el menú **Integración → MICRO-STORE (profesor)** deben aparecer los productos de MICRO-STORE.
   - **Otros llegan a usted:** desde otro equipo, `http://<su IP>:8000/api/v1/cobros-pendientes/` debe responder un JSON con "Las credenciales de autenticación no se proveyeron" (error 401). Eso significa que sí llegan a su servidor. **Integración → API publicada (v1)** muestra la dirección que debe entregar.

## 5. Levantar la app React

En otra terminal:

```bash
cd frontend
```
```bash
npm install
```
```bash
npm run dev
```

Abra `http://localhost:5173`. Los tokens JWT se guardan **solo en memoria**: si recarga la página con F5, tiene que iniciar sesión de nuevo. Eso es intencional y más seguro.

## 6. Orden sugerido para la defensa

**Etapa 1. React + `/api/v0/`**
1. Iniciar sesión con una clave incorrecta (401) y luego con la correcta.
2. Mostrar el listado, aplicar un filtro y abrir el detalle de un envío.
3. Crear un envío primero con campos vacíos (400) y después con datos válidos (201).
4. Editarlo (PUT) y marcarlo como entregado (PATCH).
5. Eliminarlo como administrador (204). Explicar que un operador recibe 403.
6. Mostrar el 404 con EchoAPI (`GET /api/v0/envios/999999/` en `docs/pruebas_api.http`). No escriba esa URL en React, porque recargar la página cierra la sesión.

**Etapa 2. `/api/v1/`**
1. **Cliente de MICRO-STORE:** en **Integración → MICRO-STORE (profesor)**:
   - mostrar los productos (`GET /api/v1/products/`);
   - crear un pedido indicando cantidades (`POST /api/v1/orders/`, responde 201 con el código de seguimiento);
   - consultar su seguimiento (`GET /api/v1/orders/<código>/`);
   - mostrar un error controlado: pedido sin cantidades, o código inexistente (404).
2. **Proveedor:** mostrar **Integración → API publicada (v1)** y llamar a los servicios con EchoAPI:
   - obtener el token en `POST /api/v1/auth/token/`;
   - consultar `cobros-pendientes`;
   - registrar un pago en `pagos-servicio`, que aparece en la pantalla;
   - consultar el `seguimiento` del envío.

   Explicar que exigen JWT (401 sin token) y que un usuario interno recibe 403.
3. Para mostrar cada llamada por separado, use `docs/pruebas_api.http` con EchoAPI o REST Client.

## Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| `ImportError: ... django.utils.csp` | Python menor a 3.12 | Instalar Python 3.12+, borrar `venv` y repetir el paso 2 |
| "No se pudo conectar con MICRO-STORE en http://…" | IP o puerto del profesor mal, o su servidor apagado | Revisar `MICROSTORE_API_URL` y reiniciar Django |
| "MICRO-STORE no respondió en 5 segundos" | Red lenta o servidor ocupado | Reintentar; si persiste, subir `MICROSTORE_API_TIMEOUT` |
| "MICRO-STORE: Product … was not found." | El producto no existe en MICRO-STORE | Elegir otro producto de la lista |
| Otro equipo recibe `400 Bad Request` (HTML) | Su IP no está en `DJANGO_ALLOWED_HOSTS` | Agregar la IP en el `.env` y reiniciar Django |
| Otro equipo no recibe respuesta | Firewall, o Django escuchando solo en `127.0.0.1` | Usar `runserver 0.0.0.0:8000` y permitir Python en el firewall |
| No llega al servidor del profesor aunque todo está bien | La red Wi-Fi aísla a los equipos | Usar la red cableada del laboratorio |
