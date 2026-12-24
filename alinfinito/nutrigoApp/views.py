from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.contrib.auth import login
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib import messages
from django.db.models import Q
from django.db import connection, OperationalError, InterfaceError
from . import offline_manager
from django.core.files.storage import default_storage
import os

from .models import Producto, Solicitud, Contacto, Cliente
from .forms import RegistroUsuarioForm, ContactoForm, ProductoForm, CheckoutClienteForm

# Catálogo fijo de respaldo
PRODUCTOS_ESTATICOS = [
    {
        'id': 1,
        'nombre': 'Protein Gold Standard',
        'categoria': 'Proteínas',
        'descripcion': 'Mezcla premium para recuperación muscular y energía sostenida.',
        'precio': 89990,
        'imagen_archivo': 'producto1.png'
    },
    {
        'id': 2,
        'nombre': 'Creatina Micronized',
        'categoria': 'Suplementos',
        'descripcion': 'Mejora fuerza y potencia explosiva en tus entrenamientos.',
        'precio': 30990,
        'imagen_archivo': 'producto2.jpg'
    },
    {
        'id': 3,
        'nombre': 'Optimum Pro Gainer',
        'categoria': 'Proteínas',
        'descripcion': 'Mezcla óptima de proteínas y carbohidratos para masa muscular.',
        'precio': 84990,
        'imagen_archivo': 'producto3.webp'
    },
    {
        'id': 4,
        'nombre': 'Pro ZMA Sportlab',
        'categoria': 'Vitaminas',
        'descripcion': 'Combinación de Zinc y Magnesio para favorecer el descanso nocturno.',
        'precio': 65990,
        'imagen_archivo': 'producto4.webp'
    },
    {
        'id': 5,
        'nombre': 'Omega 3 Ultra Puro',
        'categoria': 'Suplementos',
        'descripcion': 'Ácidos grasos esenciales para salud cardiovascular y cerebral.',
        'precio': 19990,
        'imagen_archivo': 'omega3.webp'
    }
]

MAPA_FOTOS = {
    'omega': 'omega3.webp',
    'gold': 'producto1.png',
    'whey': 'producto1.png',
    'creatina': 'producto2.jpg',
    'gainer': 'producto3.webp',
    'zma': 'producto4.webp',
    'sportlab': 'producto4.webp',
}

def resolver_foto(prod_obj_o_dict, indice=0):
    if hasattr(prod_obj_o_dict, 'imagen') and prod_obj_o_dict.imagen:
        base = os.path.basename(str(prod_obj_o_dict.imagen)).strip()
        if base:
            return base

    if isinstance(prod_obj_o_dict, dict) and prod_obj_o_dict.get('imagen_archivo'):
        return prod_obj_o_dict['imagen_archivo']

    nombre = getattr(prod_obj_o_dict, 'nombre', '') if hasattr(prod_obj_o_dict, 'nombre') else prod_obj_o_dict.get('nombre', '')
    nom_l = nombre.lower()
    for k, v in MAPA_FOTOS.items():
        if k in nom_l:
            return v

    fotos = ['producto1.png', 'producto2.jpg', 'producto3.webp', 'producto4.webp', 'omega3.webp']
    return fotos[indice % len(fotos)]

def es_admin(user):
    try:
        return user.is_authenticated and (user.is_staff or user.is_superuser)
    except Exception:
        return False

# --- INICIO Y CATÁLOGO ---

def inicio(request):
    productos = []
    try:
        qs = list(Producto.objects.all()[:4])
        for i, p in enumerate(qs):
            productos.append({
                'id': p.id,
                'nombre': p.nombre,
                'categoria': p.categoria,
                'descripcion': p.descripcion,
                'precio': p.precio,
                'imagen_archivo': resolver_foto(p, i)
            })
    except Exception:
        pass

    if not productos:
        productos = [{**p, 'imagen_archivo': resolver_foto(p, i)} for i, p in enumerate(PRODUCTOS_ESTATICOS[:4])]

    try:
        carrito = request.session.get('carrito', {})
        total_items = sum(int(c) for c in carrito.values())
    except Exception:
        total_items = 0

    return render(request, 'index.html', {'productos': productos, 'total_items': total_items})

def catalogo(request):
    categoria = request.GET.get('categoria', '').strip()
    busqueda = request.GET.get('q', '').strip()
    productos = []

    try:
        qs = Producto.objects.all()
        if categoria and categoria.lower() != 'todos':
            qs = qs.filter(categoria__iexact=categoria)
        if busqueda:
            qs = qs.filter(
                Q(nombre__icontains=busqueda) | 
                Q(descripcion__icontains=busqueda) | 
                Q(categoria__icontains=busqueda)
            )
        for i, p in enumerate(qs):
            productos.append({
                'id': p.id,
                'nombre': p.nombre,
                'categoria': p.categoria,
                'descripcion': p.descripcion,
                'precio': p.precio,
                'imagen_archivo': resolver_foto(p, i)
            })
    except Exception:
        pass

    if not productos and not busqueda:
        base = PRODUCTOS_ESTATICOS
        if categoria and categoria.lower() != 'todos':
            base = [p for p in PRODUCTOS_ESTATICOS if p['categoria'].lower() == categoria.lower()]
        productos = [{**p, 'imagen_archivo': resolver_foto(p, i)} for i, p in enumerate(base)]

    try:
        carrito = request.session.get('carrito', {})
        total_items = sum(int(c) for c in carrito.values())
    except Exception:
        total_items = 0

    return render(request, 'catalogo.html', {
        'productos': productos,
        'total_items': total_items,
        'categoria_activa': categoria,
        'busqueda': busqueda
    })

# --- CARRITO Y CHECKOUT ---

def agregar_al_carrito(request, producto_id):
    try:
        if not request.user.is_authenticated:
            return JsonResponse({'status': 'unauthorized'}, status=401)
    except Exception:
        return JsonResponse({'status': 'unauthorized'}, status=401)

    try:
        carrito = request.session.get('carrito', {})
        prod_id_str = str(producto_id)
        carrito[prod_id_str] = int(carrito.get(prod_id_str, 0)) + 1
        request.session['carrito'] = carrito
        total_items = sum(int(c) for c in carrito.values())
    except Exception:
        total_items = 1

    nombre_prod = "Producto"
    try:
        p = Producto.objects.filter(id=producto_id).first()
        if p:
            nombre_prod = p.nombre
    except Exception:
        for p_est in PRODUCTOS_ESTATICOS:
            if p_est['id'] == int(producto_id):
                nombre_prod = p_est['nombre']
                break

    return JsonResponse({'status': 'success', 'mensaje': f"'{nombre_prod}' añadido al carrito", 'total_items': total_items})

def ver_carrito(request):
    try:
        if es_admin(request.user):
            messages.info(request, "Como administrador no dispones de carrito de compras.")
            return redirect('catalogo')
    except Exception:
        pass

    try:
        carrito = request.session.get('carrito', {})
    except Exception:
        carrito = {}

    items = []
    total_general = 0

    for prod_id, cantidad in list(carrito.items()):
        cant = int(cantidad)
        prod_data = None
        try:
            prod_db = Producto.objects.filter(id=int(prod_id)).first()
            if prod_db:
                prod_data = {
                    'producto': prod_db,
                    'imagen_archivo': resolver_foto(prod_db, 0),
                    'precio_unitario': int(prod_db.precio),
                    'cantidad': cant,
                    'subtotal': int(prod_db.precio) * cant
                }
        except Exception:
            pass

        if not prod_data:
            for p in PRODUCTOS_ESTATICOS:
                if p['id'] == int(prod_id):
                    prod_data = {
                        'producto': p,
                        'imagen_archivo': resolver_foto(p, 0),
                        'precio_unitario': p['precio'],
                        'cantidad': cant,
                        'subtotal': p['precio'] * cant
                    }
                    break

        if prod_data:
            total_general += prod_data['subtotal']
            items.append(prod_data)

    return render(request, 'carrito.html', {'items': items, 'total_general': total_general})

def eliminar_del_carrito(request, producto_id):
    try:
        carrito = request.session.get('carrito', {})
        prod_id_str = str(producto_id)
        if prod_id_str in carrito:
            del carrito[prod_id_str]
            request.session['carrito'] = carrito
            messages.info(request, "Producto retirado del carrito.")
    except Exception:
        pass
    return redirect('ver_carrito')

@login_required
def pagar_carrito(request):
    try:
        carrito = request.session.get('carrito', {})
    except Exception:
        carrito = {}

    if not carrito:
        messages.warning(request, "Tu carrito está vacío.")
        return redirect('catalogo')

    detalles_lista = []
    total_compra = 0
    primer_producto = None

    for prod_id, cantidad in carrito.items():
        cant = int(cantidad)
        p_nombre = "Producto"
        p_precio = 0
        try:
            p = Producto.objects.filter(id=int(prod_id)).first()
            if p:
                if primer_producto is None:
                    primer_producto = p
                p_nombre = p.nombre
                p_precio = int(p.precio)
        except Exception:
            for p_est in PRODUCTOS_ESTATICOS:
                if p_est['id'] == int(prod_id):
                    p_nombre = p_est['nombre']
                    p_precio = p_est['precio']
                    break
        total_compra += p_precio * cant
        detalles_lista.append(f"{cant}x {p_nombre}")

    resumen_productos = ", ".join(detalles_lista)

    if request.method == 'POST':
        form = CheckoutClienteForm(request.POST)
        if form.is_valid():
            detalle_pedido = f"Items: {resumen_productos} | Total: ${total_compra:,}".replace(',', '.')
            try:
                run = form.cleaned_data['run_cliente']
                cliente_obj, _ = Cliente.objects.update_or_create(
                    run_cliente=run,
                    defaults={
                        'nombre_cliente': form.cleaned_data['nombre_cliente'],
                        'apellido': form.cleaned_data['apellido'],
                        'correo': form.cleaned_data['correo'],
                        'telefono': form.cleaned_data['telefono'],
                    }
                )
                Solicitud.objects.create(
                    usuario=request.user,
                    cliente=cliente_obj,
                    producto=primer_producto,
                    detalle=detalle_pedido
                )
                request.session['carrito'] = {}
                messages.success(request, "¡Pedido confirmado con éxito! Datos registrados en la base de datos.")
                return redirect('pedidos')
            except (OperationalError, InterfaceError):
                offline_manager.encolar('pedidos_nuevos', {
                    'run_cliente': form.cleaned_data['run_cliente'],
                    'nombre_cliente': form.cleaned_data['nombre_cliente'],
                    'apellido': form.cleaned_data['apellido'],
                    'correo': form.cleaned_data['correo'],
                    'telefono': form.cleaned_data['telefono'],
                    'usuario': request.user.username,
                    'producto_id': int(next(iter(carrito))),
                    'detalle': detalle_pedido,
                })
                request.session['carrito'] = {}
                messages.info(request, "📥 Tu pedido quedó guardado y se procesará cuando el sistema se restablezca.")
                return redirect('inicio')
    else:
        try:
            cliente_previo = Cliente.objects.filter(correo=request.user.email).first()
        except Exception:
            cliente_previo = None

        if cliente_previo:
            form = CheckoutClienteForm(instance=cliente_previo)
        else:
            nombre_ini = getattr(request.user, 'first_name', '') or getattr(request.user, 'username', '')
            form = CheckoutClienteForm(initial={
                'nombre_cliente': nombre_ini,
                'correo': getattr(request.user, 'email', '')
            })

    return render(request, 'checkout.html', {
        'form': form,
        'resumen_productos': resumen_productos,
        'total_compra': total_compra,
        'items_count': sum(int(c) for c in carrito.values())
    })

# --- PEDIDOS Y CONTACTO ---

@login_required
def pedidos_view(request):
    solicitudes = []
    try:
        if es_admin(request.user):
            solicitudes = list(Solicitud.objects.all().select_related('usuario', 'cliente', 'producto').order_by('-fecha'))
        elif request.user.is_authenticated:
            solicitudes = list(Solicitud.objects.filter(usuario=request.user).select_related('producto').order_by('-fecha'))
    except Exception:
        messages.warning(request, "⚠️ Modo de respaldo activo: La base de datos se encuentra en mantenimiento.")

    return render(request, 'pedidos.html', {'solicitudes': solicitudes})

def contacto_view(request):
    try:
        if es_admin(request.user):
            mensajes_recibidos = Contacto.objects.all().order_by('-fecha_envio')
            return render(request, 'mensajes_admin.html', {'mensajes': mensajes_recibidos})
    except Exception:
        pass

    if request.method == 'POST':
        form = ContactoForm(request.POST)
        if form.is_valid():
            try:
                form.save()
                messages.success(request, "Tu mensaje ha sido enviado con éxito y registrado en el sistema.")
                return redirect('contacto')
            except (OperationalError, InterfaceError):
                offline_manager.encolar('contactos_nuevos', dict(form.cleaned_data))
                messages.info(request, "📥 Tu mensaje quedó guardado y se enviará automáticamente cuando el sistema se restablezca.")
                return redirect('contacto')
    else:
        form = ContactoForm()

    return render(request, 'contacto.html', {'form': form})

# --- LOGIN Y REGISTRO ---

def login_seguro_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(request, data=request.POST)
        try:
            if form.is_valid():
                user = form.get_user()
                login(request, user)
                request.session['nombre_usuario'] = user.username
                request.session['es_admin'] = bool(user.is_staff or user.is_superuser)
                return redirect('inicio')
            else:
                messages.error(request, "Usuario o contraseña incorrectos.")
        except Exception:
            messages.error(request, "⚠️ En estos momentos el sistema se encuentra en mantenimiento (base de datos desconectada).")
            return render(request, 'registration/login.html', {'form': AuthenticationForm()})
    else:
        form = AuthenticationForm()

    return render(request, 'registration/login.html', {'form': form})

def registro_view(request):
    if request.method == 'POST':
        try:
            connection.ensure_connection()
            form = RegistroUsuarioForm(request.POST)
            if form.is_valid():
                usuario = form.save()
                login(request, usuario, backend='django.contrib.auth.backends.ModelBackend')
                request.session['nombre_usuario'] = usuario.username
                messages.success(request, f"¡Bienvenido/a {usuario.username}!")
                return redirect('inicio')
            else:
                return render(request, 'registration/registro.html', {'form': form})
        except Exception:
            messages.error(request, "⚠️ En estos momentos el registro se encuentra suspendido debido a mantenimiento en el servidor.")
            return render(request, 'registration/registro.html', {'form': RegistroUsuarioForm()})
    else:
        form = RegistroUsuarioForm()

    return render(request, 'registration/registro.html', {'form': form})

# --- CRUD ADMIN OFFLINE (BD caída): se guarda en db_offline.json ---

def _producto_respaldo(id):
    return next((p for p in PRODUCTOS_ESTATICOS if p['id'] == id), None)

def _guardar_imagen_offline(request):
    archivo = request.FILES.get('imagen')
    if not archivo:
        return ''
    return default_storage.save(os.path.basename(archivo.name), archivo)

def _crear_offline(request):
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES)
        if form.is_valid():
            d = form.cleaned_data
            offline_manager.encolar('productos_nuevos', {
                'nombre': d['nombre'], 'categoria': d['categoria'],
                'descripcion': d['descripcion'], 'precio': d['precio'],
                'imagen': _guardar_imagen_offline(request),
            })
            messages.info(request, "📥 Producto guardado: se creará en la base de datos cuando el sistema se restablezca.")
            return redirect('catalogo')
    else:
        form = ProductoForm()
    return render(request, 'producto_form.html', {'form': form, 'titulo': 'Agregar Producto'})

def _editar_offline(request, id):
    base = _producto_respaldo(id)
    if base is None:
        messages.error(request, "Sin conexión a la base de datos solo se pueden modificar los productos del catálogo de respaldo.")
        return redirect('catalogo')
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES)
        if form.is_valid():
            d = form.cleaned_data
            registro = {'id': id, 'nombre': d['nombre'], 'categoria': d['categoria'],
                        'descripcion': d['descripcion'], 'precio': d['precio']}
            imagen = _guardar_imagen_offline(request)
            if imagen:
                registro['imagen'] = imagen
            offline_manager.encolar('productos_editados', registro)
            messages.info(request, "📥 Cambios guardados: se aplicarán cuando el sistema se restablezca.")
            return redirect('catalogo')
    else:
        form = ProductoForm(initial={k: base[k] for k in ('nombre', 'categoria', 'descripcion', 'precio')})
    return render(request, 'producto_form.html', {'form': form, 'titulo': f"Editar Producto: {base['nombre']}"})

def _eliminar_offline(request, id):
    base = _producto_respaldo(id)
    if base is None:
        messages.error(request, "Sin conexión a la base de datos solo se pueden eliminar los productos del catálogo de respaldo.")
        return redirect('catalogo')
    if request.method == 'POST':
        offline_manager.encolar('productos_eliminados', {'id': id})
        messages.info(request, "📥 Eliminación guardada: se aplicará cuando el sistema se restablezca.")
        return redirect('catalogo')
    return render(request, 'producto_confirmar_borrado.html', {'producto': base})

# --- CRUD ADMIN 100% FUNCIONAL ---

@user_passes_test(es_admin, login_url='/accounts/login/')
def producto_crear(request):
    if getattr(request, 'bd_caida', False):
        return _crear_offline(request)
    if request.method == 'POST':
        form = ProductoForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                prod = form.save(commit=False)
                if 'imagen' in request.FILES:
                    prod.imagen = request.FILES['imagen']
                prod.save()
                messages.success(request, "Producto creado exitosamente en la base de datos.")
                return redirect('catalogo')
            except Exception as e:
                messages.error(request, f"Error al guardar producto: {e}")
    else:
        form = ProductoForm()
    return render(request, 'producto_form.html', {'form': form, 'titulo': 'Agregar Producto'})

@user_passes_test(es_admin, login_url='/accounts/login/')
def producto_editar(request, id):
    if getattr(request, 'bd_caida', False):
        return _editar_offline(request, id)
    try:
        producto = get_object_or_404(Producto, id=id)
        if request.method == 'POST':
            form = ProductoForm(request.POST, request.FILES, instance=producto)
            if form.is_valid():
                prod = form.save(commit=False)
                if 'imagen' in request.FILES:
                    prod.imagen = request.FILES['imagen']
                prod.save()
                messages.success(request, f"Producto '{producto.nombre}' actualizado exitosamente.")
                return redirect('catalogo')
        else:
            form = ProductoForm(instance=producto)
        return render(request, 'producto_form.html', {'form': form, 'titulo': f'Editar Producto: {producto.nombre}'})
    except Exception:
        messages.error(request, "La base de datos está inactiva: no es posible modificar registros.")
        return redirect('catalogo')

@user_passes_test(es_admin, login_url='/accounts/login/')
def producto_eliminar(request, id):
    if getattr(request, 'bd_caida', False):
        return _eliminar_offline(request, id)
    try:
        producto = get_object_or_404(Producto, id=id)
        if request.method == 'POST':
            producto.delete()
            messages.success(request, "Producto eliminado exitosamente.")
            return redirect('catalogo')
        return render(request, 'producto_confirmar_borrado.html', {'producto': producto})
    except Exception:
        messages.error(request, "La base de datos está inactiva: no es posible eliminar registros.")
        return redirect('catalogo')