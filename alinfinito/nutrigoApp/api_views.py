import json
import logging
import os

from django.db import transaction
from rest_framework import viewsets, permissions, status
from rest_framework.parsers import JSONParser, MultiPartParser, FormParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Producto, Cliente, Solicitud
from .serializers import ProductoSerializer, ClienteSerializer, SolicitudSerializer

logger = logging.getLogger(__name__)

# Límites de seguridad para la carga masiva
MAX_PAYLOAD_SIZE_BYTES = 5 * 1024 * 1024   # 5 MB
MAX_RECORDS_PER_BATCH = 1000
EXTENSIONES_IMAGEN = ('.png', '.jpg', '.jpeg', '.webp', '.gif')


# ======================================================================
# CRUD RESTful (ModelViewSet)
# ======================================================================
class ProductoViewSet(viewsets.ModelViewSet):
    queryset = Producto.objects.all().order_by('id')
    serializer_class = ProductoSerializer
    permission_classes = [permissions.IsAuthenticated]


class ClienteViewSet(viewsets.ModelViewSet):
    queryset = Cliente.objects.all().order_by('apellido', 'nombre_cliente')
    serializer_class = ClienteSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = 'run_cliente'       # la clave primaria es el RUN (texto)
    lookup_value_regex = '[^/]+'       # permite guiones y puntos en la URL


class SolicitudViewSet(viewsets.ModelViewSet):
    queryset = Solicitud.objects.select_related('usuario', 'cliente', 'producto').order_by('-fecha')
    serializer_class = SolicitudSerializer
    permission_classes = [permissions.IsAuthenticated]

    def perform_create(self, serializer):
        # El usuario sale del token JWT, no del JSON enviado.
        serializer.save(usuario=self.request.user)


# ======================================================================
# Funciones de validación para la carga masiva
# ======================================================================
def _limpiar_imagen(valor):
    """Deja solo el nombre del archivo y exige una extensión de imagen permitida.
    Evita rutas como '../../algo.png' (path traversal)."""
    if not isinstance(valor, str) or not valor.strip():
        return ''
    nombre = os.path.basename(valor.replace('\\', '/')).strip()
    if not nombre.lower().endswith(EXTENSIONES_IMAGEN):
        return ''
    return nombre[:100]


def _validar_registros(registros, serializer_class, chequeo_extra=None):
    """Valida cada registro con su serializer. Devuelve (validos, errores).
    Un registro corrupto se descarta, pero no detiene al resto."""
    validos, errores = [], []
    for idx, item in enumerate(registros):
        if not isinstance(item, dict):
            errores.append({'indice': idx, 'registro': item,
                            'motivo': 'El elemento no es un objeto JSON válido.'})
            continue
        serializer = serializer_class(data=item)
        if not serializer.is_valid():
            errores.append({'indice': idx, 'registro': item, 'motivo': serializer.errors})
            continue
        datos = serializer.validated_data
        if chequeo_extra:
            motivo = chequeo_extra(datos, item)
            if motivo:
                errores.append({'indice': idx, 'registro': item, 'motivo': motivo})
                continue
        validos.append((datos, item))
    return validos, errores


def validar_productos(registros):
    # Una sola consulta para traer los nombres existentes (en vez de una por registro).
    existentes = {n.lower() for n in Producto.objects.values_list('nombre', flat=True)}

    def chequeo(datos, item):
        clave = datos['nombre'].lower()
        if clave in existentes:
            return f"El producto '{datos['nombre']}' ya existe o está repetido en el lote."
        existentes.add(clave)

    validos, errores = _validar_registros(registros, ProductoSerializer, chequeo)
    instancias = [Producto(**datos, imagen=_limpiar_imagen(item.get('imagen')))
                  for datos, item in validos]
    return instancias, errores


def validar_clientes(registros):
    runs, correos = set(), set()

    def chequeo(datos, item):
        run, correo = datos['run_cliente'], datos['correo'].lower()
        if run in runs or correo in correos:
            return 'RUN o correo repetido dentro del lote.'
        runs.add(run)
        correos.add(correo)

    # Los duplicados contra la BD los detecta el propio serializer (campos únicos).
    validos, errores = _validar_registros(registros, ClienteSerializer, chequeo)
    return [Cliente(**datos) for datos, _ in validos], errores


def validar_solicitudes(registros, usuario):
    validos, errores = _validar_registros(registros, SolicitudSerializer)
    return [Solicitud(usuario=usuario, **datos) for datos, _ in validos], errores


def _insertar_y_responder(modelo, instancias, errores, total, entidad, usuario):
    insertados = 0
    if instancias:
        try:
            with transaction.atomic():   # todo o nada
                creados = modelo.objects.bulk_create(instancias, batch_size=500)
                insertados = len(creados)
        except Exception:
            logger.exception("Error en la inserción masiva de %s", entidad)
            # No se devuelve el detalle de la excepción al cliente (seguridad).
            return Response({'error': 'Error interno al guardar. No se insertó ningún registro.'},
                            status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    return Response({
        'mensaje': f'Sincronización offline de {entidad} finalizada.',
        'usuario': usuario.username,
        'entidad': entidad,
        'total_recibidos': total,
        'total_insertados': insertados,
        'total_descartados_corruptos': len(errores),
        'errores_detalle': errores,
    }, status=status.HTTP_201_CREATED if insertados else status.HTTP_400_BAD_REQUEST)


# ======================================================================
# Endpoint de sincronización offline: /api/sync/
# ======================================================================
class OfflineSyncView(APIView):
    """
    Carga masiva desde un .json (multipart, campo 'archivo') o desde el body JSON.
    Formato: {"entidad": "productos", "datos": [ {...}, {...} ]}  o una lista directa.
    Requiere JWT.
    """
    permission_classes = [permissions.IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def get(self, request):
        return Response({
            'mensaje': 'Endpoint de sincronización offline de NutriGo.',
            'metodo_permitido': 'POST',
            'entidades': ['productos', 'clientes', 'solicitudes'],
            'ejemplo': {'entidad': 'productos',
                        'datos': [{'nombre': 'Creatina', 'categoria': 'Suplementos',
                                   'descripcion': 'Texto', 'precio': 30990}]},
        })

    def post(self, request):
        usuario = request.user
        logger.info("Sincronización offline solicitada por %s", usuario.username)

        # 1. Seguridad: tamaño máximo del request
        try:
            if int(request.META.get('CONTENT_LENGTH') or 0) > MAX_PAYLOAD_SIZE_BYTES:
                return Response({'error': 'El payload excede el máximo de 5 MB.'},
                                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
        except ValueError:
            return Response({'error': 'Cabecera Content-Length inválida.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # 2. Obtener el contenido: archivo subido o body JSON
        archivo = request.FILES.get('archivo') or request.FILES.get('file')
        if archivo:
            if not archivo.name.lower().endswith('.json'):
                return Response({'error': 'El archivo debe tener extensión .json.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if archivo.size > MAX_PAYLOAD_SIZE_BYTES:
                return Response({'error': 'El archivo excede el máximo de 5 MB.'},
                                status=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE)
            try:
                # utf-8-sig tolera archivos guardados con BOM
                contenido = json.loads(archivo.read().decode('utf-8-sig'))
            except UnicodeDecodeError:
                return Response({'error': 'El archivo debe estar codificado en UTF-8.'},
                                status=status.HTTP_400_BAD_REQUEST)
            except json.JSONDecodeError as e:
                return Response({'error': f'JSON mal formado: {e}'},
                                status=status.HTTP_400_BAD_REQUEST)
        else:
            contenido = request.data

        # 3. Separar entidad y registros
        if isinstance(contenido, dict):
            entidad = contenido.get('entidad', 'productos')
            registros = contenido.get('datos')
        else:
            entidad, registros = 'productos', contenido

        if not isinstance(registros, list) or not registros:
            return Response({'error': "Se esperaba una lista de registros (clave 'datos')."},
                            status=status.HTTP_400_BAD_REQUEST)

        # 4. Seguridad: límite de registros por lote
        if len(registros) > MAX_RECORDS_PER_BATCH:
            return Response({'error': f'Máximo {MAX_RECORDS_PER_BATCH} registros por lote.'},
                            status=status.HTTP_400_BAD_REQUEST)

        # 5. Validar según la entidad
        entidad = str(entidad).lower().strip()
        if entidad in ('producto', 'productos'):
            nombre, modelo = 'productos', Producto
            instancias, errores = validar_productos(registros)
        elif entidad in ('cliente', 'clientes'):
            nombre, modelo = 'clientes', Cliente
            instancias, errores = validar_clientes(registros)
        elif entidad in ('solicitud', 'solicitudes'):
            nombre, modelo = 'solicitudes', Solicitud
            instancias, errores = validar_solicitudes(registros, usuario)
        else:
            return Response({'error': f"Entidad '{entidad}' no soportada."},
                            status=status.HTTP_400_BAD_REQUEST)

        # 6. Inserción masiva
        return _insertar_y_responder(modelo, instancias, errores, len(registros), nombre, usuario)