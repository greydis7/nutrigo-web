from rest_framework import serializers
from .models import Producto, Cliente, Solicitud


class ProductoSerializer(serializers.ModelSerializer):
    # La imagen es solo lectura: por JSON no se puede subir un archivo.
    # En la sincronización offline se recibe como texto (nombre del archivo).
    imagen = serializers.ImageField(read_only=True)

    class Meta:
        model = Producto
        fields = ['id', 'nombre', 'categoria', 'descripcion', 'precio', 'imagen']

    # DRF ya rechaza por sí solo campos vacíos, faltantes o de tipo incorrecto.
    def validate_nombre(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("El nombre debe tener al menos 2 caracteres.")
        return value

    def validate_precio(self, value):
        if value <= 0:
            raise serializers.ValidationError("El precio debe ser mayor a 0.")
        if value > 100_000_000:
            raise serializers.ValidationError("El precio es demasiado alto.")
        return value


class ClienteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Cliente
        fields = ['run_cliente', 'nombre_cliente', 'apellido', 'correo', 'telefono']

    def validate_run_cliente(self, value):
        value = value.strip().upper()
        if len(value) < 3:
            raise serializers.ValidationError("El RUN ingresado no es válido.")
        return value

    def validate_correo(self, value):
        return value.lower()


class SolicitudSerializer(serializers.ModelSerializer):
    # El usuario se asigna en el servidor, no lo envía el cliente.
    usuario = serializers.StringRelatedField(read_only=True)
    producto_detalle = ProductoSerializer(source='producto', read_only=True)

    class Meta:
        model = Solicitud
        fields = ['id', 'usuario', 'cliente', 'producto', 'detalle', 'fecha', 'producto_detalle']
        read_only_fields = ['id', 'fecha']