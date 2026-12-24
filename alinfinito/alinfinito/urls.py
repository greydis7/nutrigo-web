from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from nutrigoApp.views import login_seguro_view

urlpatterns = [
    path('admin/', admin.site.urls),
    # Ruta de Login blindada: si MySQL se apaga, no revienta
    path('accounts/login/', login_seguro_view, name='login'),
    path('accounts/', include('django.contrib.auth.urls')),
    path('api/', include('nutrigoApp.api_urls')),
    path('', include('nutrigoApp.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)