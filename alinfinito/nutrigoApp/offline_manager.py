import json
import os
import copy
from django.conf import settings
from django.db import connection

RUTA_JSON = os.path.join(settings.BASE_DIR, 'db_offline.json')

ESTRUCTURA_INICIAL = {
    "productos": [
        {
            "id": 1,
            "nombre": "Protein Gold Standard",
            "categoria": "Proteínas",
            "descripcion": "Mezcla premium para recuperación muscular y energía sostenida.",
            "precio": 89990,
            "imagen": "producto1.png"
        },
        {
            "id": 2,
            "nombre": "Creatina Micronized",
            "categoria": "Suplementos",
            "descripcion": "Mejora fuerza y potencia explosiva en tus entrenamientos.",
            "precio": 30990,
            "imagen": "producto2.jpg"
        },
        {
            "id": 3,
            "nombre": "Optimum Pro Gainer",
            "categoria": "Proteínas",
            "descripcion": "Mezcla óptima de proteínas y carbohidratos para masa muscular.",
            "precio": 84990,
            "imagen": "producto3.webp"
        },
        {
            "id": 4,
            "nombre": "Pro ZMA Sportlab",
            "categoria": "Vitaminas",
            "descripcion": "Combinación de Zinc y Magnesio para favorecer el descanso nocturno.",
            "precio": 65990,
            "imagen": "producto4.webp"
        },
        {
            "id": 5,
            "nombre": "Omega 3 Ultra Puro",
            "categoria": "Suplementos",
            "descripcion": "Ácidos grasos esenciales para salud cardiovascular y cerebral.",
            "precio": 19990,
            "imagen": "omega3.webp"
        }
    ],
    "pendientes_sincronizacion": {
        "productos_nuevos": [],
        "pedidos_nuevos": [],
        "contactos_nuevos": []
    }
}

def obtener_datos_json():
    if not os.path.exists(RUTA_JSON):
        guardar_datos_json(ESTRUCTURA_INICIAL)
        return copy.deepcopy(ESTRUCTURA_INICIAL)
    try:
        with open(RUTA_JSON, 'r', encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return copy.deepcopy(ESTRUCTURA_INICIAL)

def guardar_datos_json(datos):
    with open(RUTA_JSON, 'w', encoding='utf-8') as f:
        json.dump(datos, f, ensure_ascii=False, indent=4)

def bd_disponible():
    try:
        connection.ensure_connection()
        return connection.is_usable()
    except Exception:
        return False

def sincronizar_con_mariadb():
    """Si MariaDB revivió, pasa todo lo guardado en JSON hacia MySQL."""
    if not bd_disponible():
        return False

    from nutrigoApp.models import Producto, Solicitud, Contacto, Cliente
    from django.contrib.auth.models import User

    datos = obtener_datos_json()
    cola = datos.get("pendientes_sincronizacion", {})
    cambios_realizados = False

    # 1. Sincronizar productos creados offline
    for prod in list(cola.get("productos_nuevos", [])):
        try:
            Producto.objects.create(
                nombre=prod['nombre'],
                categoria=prod['categoria'],
                descripcion=prod['descripcion'],
                precio=prod['precio'],
                imagen=prod.get('imagen', '')
            )
            cola["productos_nuevos"].remove(prod)
            cambios_realizados = True
        except Exception:
            pass

        # 1b. Aplicar ediciones de productos hechas offline
    for ed in list(cola.get("productos_editados", [])):
        try:
            campos = {k: ed[k] for k in ('nombre', 'categoria', 'descripcion', 'precio')}
            if ed.get('imagen'):
                campos['imagen'] = ed['imagen']
            Producto.objects.filter(id=ed['id']).update(**campos)
            cola["productos_editados"].remove(ed)
            cambios_realizados = True
        except Exception as e:
            print(f"[SYNC] No se pudo editar el producto: {type(e).__name__}: {e}")

    # 1c. Aplicar eliminaciones de productos hechas offline
    for el in list(cola.get("productos_eliminados", [])):
        try:
            Producto.objects.filter(id=el['id']).delete()
            cola["productos_eliminados"].remove(el)
            cambios_realizados = True
        except Exception as e:
            print(f"[SYNC] No se pudo eliminar el producto: {type(e).__name__}: {e}")

    # 2. Sincronizar pedidos creados offline
    for ped in list(cola.get("pedidos_nuevos", [])):
        try:
            # Reutiliza al cliente si ya existe por RUN o por correo (el correo es único)
            cliente_obj = (
                Cliente.objects.filter(run_cliente=ped['run_cliente']).first()
                or Cliente.objects.filter(correo=ped['correo']).first()
            )
            if cliente_obj is None:
                cliente_obj = Cliente.objects.create(
                    run_cliente=ped['run_cliente'],
                    nombre_cliente=ped['nombre_cliente'],
                    apellido=ped['apellido'],
                    correo=ped['correo'],
                    telefono=ped['telefono'],
                )
            user_obj = User.objects.filter(username=ped.get('usuario', '')).first()
            p_obj = Producto.objects.filter(id=ped.get('producto_id')).first()

            Solicitud.objects.create(
                usuario=user_obj,
                cliente=cliente_obj,
                producto=p_obj,
                detalle=ped['detalle']
            )
            cola["pedidos_nuevos"].remove(ped)
            cambios_realizados = True
        except Exception as e:
            print(f"[SYNC] No se pudo cargar el pedido: {type(e).__name__}: {e}")

    # 3. Sincronizar contactos creados offline
    for c in list(cola.get("contactos_nuevos", [])):
        try:
            Contacto.objects.create(
                nombre=c['nombre'],
                correo=c['correo'],
                asunto=c.get('asunto', 'Consulta Offline'),
                mensaje=c['mensaje']
            )
            cola["contactos_nuevos"].remove(c)
            cambios_realizados = True
        except Exception:
            pass

    if cambios_realizados:
        guardar_datos_json(datos)
        return True
    return False

def hay_pendientes():
    cola = obtener_datos_json().get("pendientes_sincronizacion", {})
    return any(cola.get(k) for k in ("productos_nuevos", "productos_editados", "productos_eliminados",
                                      "pedidos_nuevos", "contactos_nuevos"))


def encolar(tipo, registro):
    """Guarda un registro en el JSON local mientras la BD está caída."""
    datos = obtener_datos_json()
    cola = datos.setdefault("pendientes_sincronizacion", {})
    cola.setdefault(tipo, []).append(registro)
    guardar_datos_json(datos)