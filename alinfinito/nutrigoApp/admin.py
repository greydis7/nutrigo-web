from django.contrib import admin
from .models import Cliente, Producto, Solicitud, Contacto

class ClienteAdmin(admin.ModelAdmin):
    list_display = ['run_cliente', 'nombre_cliente', 'apellido', 'correo', 'telefono']
    search_fields = ['run_cliente', 'nombre_cliente', 'apellido', 'correo']

class ProductoAdmin(admin.ModelAdmin):
    list_display = ['id', 'nombre', 'categoria', 'precio', 'imagen']
    list_filter = ['categoria']
    search_fields = ['nombre', 'categoria']

class SolicitudAdmin(admin.ModelAdmin):
    list_display = ['id', 'usuario', 'cliente', 'detalle', 'fecha']
    list_filter = ['fecha', 'usuario']
    search_fields = ['usuario__username', 'cliente__nombre_cliente', 'cliente__run_cliente', 'detalle']

class ContactoAdmin(admin.ModelAdmin):
    list_display = ['id', 'nombre', 'correo', 'asunto', 'fecha_envio']
    list_filter = ['fecha_envio']
    search_fields = ['nombre', 'correo', 'asunto']

# Desregistrar y volver a registrar limpiamente
for model in (Cliente, Producto, Solicitud, Contacto):
    if admin.site.is_registered(model):
        admin.site.unregister(model)

admin.site.register(Cliente, ClienteAdmin)
admin.site.register(Producto, ProductoAdmin)
admin.site.register(Solicitud, SolicitudAdmin)
admin.site.register(Contacto, ContactoAdmin)