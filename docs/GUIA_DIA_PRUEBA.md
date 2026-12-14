# Guía para el día de la prueba (PC de la universidad)

Objetivo: levantar Music Pro Courier en un PC del laboratorio, en la **misma red local** que el compañero de Tarjeta, y demostrar las dos etapas de la defensa.

## 0. Llevar preparado (no está en GitHub)

- La contraseña de su usuario administrador (o crear uno nuevo en el paso 3).
- El usuario y la clave de servicio que el compañero creó **para Courier** en BeatPay (`TARJETA_API_USUARIO` / `TARJETA_API_CLAVE`).
- Este repositorio actualizado en GitHub (`main`).

## 1. Revisar lo instalado en el PC

Abra una terminal (`cmd` o PowerShell):

```bash
python --version
```
```bash
node --version
```
```bash
git --version
```

Se necesita Python 3.12 o superior, Node 20 o superior y Git.

- Si **falta Python** y no tiene permisos de administrador: en el instalador de python.org desmarque "Use admin privileges" y marque "Add python.exe to PATH". Así se instala solo para su usuario.
- Si **falta Node**: descargue el `.zip` de nodejs.org, descomprímalo y use `npm` desde esa carpeta.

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

## 3. Base de datos y usuarios

Elija la base de datos en el archivo `.env`:
- Si el PC tiene **MySQL** (WampServer o XAMPP), deje `DB_ENGINE=mysql` y complete `DB_PASSWORD`.
- Si **no hay MySQL**, use `DB_ENGINE=sqlite`. No necesita instalar nada.

```bash
python manage.py migrate
```
```bash
python manage.py seed_courier
```
```bash
python manage.py createsuperuser
```
```bash
python manage.py crear_usuario_integracion tarjeta_beatpay
```

El último comando imprime la contraseña del usuario de servicio. Entréguesela al compañero por un canal privado (WhatsApp o en persona), nunca en GitHub.

## 4. Conectar los dos equipos por la red

1. Busque su IP con `ipconfig`: es la "Dirección IPv4" del adaptador Ethernet o Wi-Fi, por ejemplo `10.38.0.120`.
2. Complete el `.env`:
   ```
   DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,10.38.0.120
   TARJETA_API_URL=http://<IP del compañero>:8000
   TARJETA_API_USUARIO=<usuario que le dio el compañero>
   TARJETA_API_CLAVE=<clave que le dio el compañero>
   ```
3. Levante Django escuchando en la red:
   ```bash
   python manage.py runserver 0.0.0.0:8000
   ```
   Si Windows pregunta por el firewall, permita el acceso en **redes privadas**. Si el PC no lo permite, pida ayuda al encargado del laboratorio.
4. **Pruebe la conexión en ambos sentidos:**
   - El compañero abre `http://<su IP>:8000/api/v1/cobros-pendientes/` en su navegador. Debe ver un JSON con "Las credenciales de autenticación no se proveyeron" (error 401). Eso significa que sí llega a su servidor.
   - Usted abre `http://127.0.0.1:8000/integracion/tarjeta/` en el panel. Debe ver la cuenta y el saldo de Courier en BeatPay.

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

**Etapa 2. `/api/v1/` con el compañero**
1. **Proveedor:** el compañero consulta sus `cobros-pendientes`, registra un pago en `pagos-servicio` y consulta el `seguimiento`. En el panel, "Integración Tarjeta" muestra el pago recibido.
2. **Cliente:** en "Integración Tarjeta" se ven su cuenta y su saldo (dos GET a BeatPay). Haga un pago (POST `transferencias`) y muestre que el saldo bajó.
3. Para mostrar cada llamada por separado, use `docs/pruebas_api.http` con EchoAPI o REST Client.

## Problemas comunes

| Síntoma | Causa probable | Solución |
|---|---|---|
| El compañero recibe `400 Bad Request` (HTML) | Su IP no está en `DJANGO_ALLOWED_HOSTS` | Agregar la IP en el `.env` y reiniciar Django |
| El compañero no recibe respuesta | Firewall o Django escuchando solo en `127.0.0.1` | Usar `runserver 0.0.0.0:8000` y permitir Python en el firewall |
| "No se pudo conectar con Tarjeta en http://…" | IP o puerto equivocados, o su servidor apagado | Revisar `TARJETA_API_URL`; él también debe usar `0.0.0.0` |
| "Tarjeta rechazó las credenciales de integración" | Usuario o clave de servicio incorrectos | Revisar `TARJETA_API_USUARIO` y `TARJETA_API_CLAVE` |
| "Tarjeta tuvo un error interno (HTTP 500)" | Error en el servidor del compañero (por ejemplo, su auditoría) | Ver `docs/CONTRATO_INTEGRACION_TARJETA.md` |
| Ninguno de los dos llega al otro aunque todo está bien | La red Wi-Fi aísla a los equipos | Usar la red cableada del laboratorio |
