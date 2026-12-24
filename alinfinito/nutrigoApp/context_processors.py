def cookies_y_sesiones(request):
    # Sesión: contador de visitas durante la sesión
    visitas = request.session.get('contador_visitas', 0) + 1
    request.session['contador_visitas'] = visitas
    # Cookie: la fecha guardada en la visita anterior
    ultima = request.COOKIES.get('cookie_ultima_visita', 'Primera visita')
    return {'visitas_sesion': visitas, 'cookie_ultima_visita': ultima}