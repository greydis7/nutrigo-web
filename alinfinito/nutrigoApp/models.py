import os
from django.db import models
from django.contrib.auth.models import User
from django.conf import settings

class Cliente(models.Model):
    run_cliente = models.CharField(primary_key=True, max_length=12)
    nombre_cliente = models.CharField(max_length=50)
    apellido = models.CharField(max_length=50)
    correo = models.EmailField(unique=True)
    telefono = models.CharField(max_length=15)

    def __str__(self):
        return f"{self.nombre_cliente} {self.apellido}"

class Producto(models.Model):
    nombre = models.CharField(max_length=100)
    categoria = models.CharField(max_length=50)
    descripcion = models.TextField()
    precio = models.IntegerField()
    imagen = models.ImageField(upload_to='', null=True, blank=True)

    def __str__(self):
        return self.nombre

    @property
    def nombre_archivo_limpio(self):
        if not self.imagen:
            return ''
        # Extrae solo el nombre base (ej: si guardó 'productos/whey.png' devuelve 'whey.png')
        return os.path.basename(str(self.imagen))

class Solicitud(models.Model):
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, null=True, blank=True, related_name='pedidos')
    cliente = models.ForeignKey(Cliente, on_delete=models.SET_NULL, null=True, blank=True)
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    detalle = models.CharField(max_length=255, default='Compra directa desde tienda web')
    fecha = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Solicitud / Pedido"
        verbose_name_plural = "Solicitudes / Pedidos"

    def __str__(self):
        usr = self.usuario.username if self.usuario else "Anónimo"
        return f"Pedido #{self.id} - {self.producto.nombre} ({usr})"

class Contacto(models.Model):
    nombre = models.CharField(max_length=100)
    correo = models.EmailField()
    asunto = models.CharField(max_length=150)
    mensaje = models.TextField()
    fecha_envio = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Mensaje de Contacto"
        verbose_name_plural = "Mensajes de Contacto"

    def __str__(self):
        return f"{self.nombre} - {self.asunto}"