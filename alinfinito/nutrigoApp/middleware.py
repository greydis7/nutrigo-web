import re

from django.contrib.auth.models import AnonymousUser, User
from django.db import InterfaceError, OperationalError
from django.http import HttpResponse, JsonResponse
from django.utils import timezone

from . import offline_manager

BANNER = (
    '<div style="position:sticky;top:0;z-index:99999;background:#fef3c7;color:#92400e;'
    'padding:10px 16px;text-align:center;font:600 14px sans-serif;border-bottom:2px solid #f59e0b;">'
    '⚠️ Servicio en modo de respaldo: la base de datos no está disponible en este momento. '
    'Puedes seguir navegando; los formularios compatibles se guardarán y se enviarán al restablecerse el servicio.'
    '</div>'
)

PAGINA_503 = (
    '<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Servicio no disponible</title></head>'
    '<body style="font-family:sans-serif;text-align:center;padding:4rem;">'
    '<h1>Servicio temporalmente no disponible</h1>'
    '<p>En estos momentos no es posible realizar esta acción (base de datos en mantenimiento).</p>'
    '<p><a href="/">Volver al inicio</a></p></body></html>'
)


class ResilienciaBDMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(('/static/', '/media/')):
            return self.get_response(request)

        request.bd_caida = not offline_manager.bd_disponible()

        if request.bd_caida:
            self._usuario_sin_bd(request)
        elif offline_manager.hay_pendientes():
            try:
                offline_manager.sincronizar_con_mariadb()
            except Exception:
                pass

        response = self.get_response(request)

        if request.bd_caida:
            response = self._agregar_banner(response)
        return response

    def process_exception(self, request, exception):
        if not isinstance(exception, (OperationalError, InterfaceError)):
            return None
        if request.path.startswith('/api/'):
            return JsonResponse(
                {'error': 'Servicio no disponible: base de datos desconectada. Intente más tarde.'},
                status=503)
        return HttpResponse(PAGINA_503, status=503)

    @staticmethod
    def _usuario_sin_bd(request):
        """Reconstruye al usuario desde la cookie de sesión, sin tocar la BD."""
        uid = request.session.get('_auth_user_id')
        nombre = request.session.get('nombre_usuario')
        try:
            if uid and nombre:
                request.user = User(pk=int(uid), username=nombre,
                                    is_staff=bool(request.session.get('es_admin')))
            else:
                request.user = AnonymousUser()
        except (TypeError, ValueError):
            request.user = AnonymousUser()

    @staticmethod
    def _agregar_banner(response):
        if getattr(response, 'streaming', False) or 'text/html' not in response.get('Content-Type', ''):
            return response
        html = response.content.decode(response.charset or 'utf-8')
        nuevo, n = re.subn(r'(<body[^>]*>)', lambda m: m.group(1) + BANNER, html, count=1, flags=re.I)
        if n:
            response.content = nuevo.encode(response.charset or 'utf-8')
        return response

class CookieVisitaMiddleware:
    """Guarda en una cookie la fecha de la última visita (solo en respuestas HTML)."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if 'text/html' in response.get('Content-Type', ''):
            ahora = timezone.localtime().strftime('%d-%m-%Y_%H:%M:%S')
            response.set_cookie('cookie_ultima_visita', ahora, max_age=60 * 60 * 24 * 30)
        return response