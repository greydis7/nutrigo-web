from django.urls import path
from . import views

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('catalogo/', views.catalogo, name='catalogo'),
    path('pedidos/', views.pedidos_view, name='pedidos'),
    path('contacto/', views.contacto_view, name='contacto'),
    path('registro/', views.registro_view, name='registro'),

    # Rutas del Carrito
    path('carrito/', views.ver_carrito, name='ver_carrito'),
    path('carrito/agregar/<int:producto_id>/', views.agregar_al_carrito, name='agregar_al_carrito'),
    path('carrito/eliminar/<int:producto_id>/', views.eliminar_del_carrito, name='eliminar_del_carrito'),
    path('carrito/pagar/', views.pagar_carrito, name='pagar_carrito'),

    # Rutas CRUD (solo Administrador)
    path('producto/nuevo/', views.producto_crear, name='producto_crear'),
    path('producto/editar/<int:id>/', views.producto_editar, name='producto_editar'),
    path('producto/eliminar/<int:id>/', views.producto_eliminar, name='producto_eliminar'),
]