# NutriGo: tienda web de suplementos deportivos

Proyecto académico de Analista Programador (INACAP). Tienda online hecha con **Django** que incluye catálogo, carrito, compra, formulario de contacto, panel de administración y una **API REST con autenticación JWT**.

## Qué incluye
- **Tienda web:** catálogo de productos, carrito, checkout, pedidos, registro e inicio de sesión.
- **API REST** (`/api/`): productos, clientes y solicitudes, protegida con JWT (`/api/token/`).
- **Sincronización offline** (`/api/sync/`): carga masiva de productos desde un archivo `.json`.
- **Modo de respaldo:** si la base de datos no responde, la web sigue mostrando el catálogo desde `db_offline.json` y avisa al usuario.
- **Colección de Postman** con las pruebas de la API (`postman/`).

## Seguridad aplicada
- Autenticación con tokens JWT; sin token la API responde 401.
- La sincronización limita el tamaño a 5 MB, acepta solo archivos `.json` y descarta registros corruptos o inválidos, informando el motivo de cada uno.
- Los nombres de imagen se limpian para evitar rutas como `../../archivo` (*path traversal*).
- La clave secreta y los datos de la base de datos se leen desde variables de entorno (`.env`), nunca desde el código.

## Tecnologías
Python, Django, Django REST Framework, SimpleJWT, MySQL/MariaDB (o SQLite para pruebas), Bootstrap 5, HTML, CSS y Postman.

## Cómo ejecutarlo
```bash
cd alinfinito
python -m venv .venv
.venv\Scripts\activate        # en Windows
pip install -r requirements.txt
copy .env.example .env        # y completar DJANGO_SECRET_KEY
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Con `DB_ENGINE=sqlite` en el `.env` funciona sin instalar MySQL. Para usar MySQL, deja `DB_ENGINE=mysql`, crea la base `nutrigo_db` y completa los datos de conexión. El archivo `nutrigo_db.sql` trae la estructura y los productos de ejemplo (datos ficticios).

Para generar una clave secreta: `python -c "from django.core.management.utils import get_random_secret_key as g; print(g())"`

## Probar la API
1. Importar la carpeta `postman/` en Postman.
2. Pedir un token en `POST /api/token/` con tu usuario y contraseña.
3. Usarlo como *Bearer Token* en el resto de las solicitudes.

## Mi participación
Desarrollé este proyecto de principio a fin:

- Diseñé el modelo de datos (productos, clientes, solicitudes y contacto) y lo implementé con Django sobre MySQL/MariaDB.
- Programé la tienda web: catálogo, carrito, checkout, pedidos, registro e inicio de sesión.
- Construí la API REST con Django REST Framework y autenticación JWT.
- Implementé la sincronización offline: carga masiva desde archivos `.json` con validación de tamaño, formato y registros, e informe de los datos descartados.
- Desarrollé el modo de respaldo, que mantiene el catálogo disponible si la base de datos falla.
- Apliqué medidas de seguridad: control de acceso por token, defensa contra *path traversal* y manejo de secretos con variables de entorno.
- Probé la API con una colección de Postman.
