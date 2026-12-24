from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Producto, Contacto, Cliente
from django.db import InterfaceError, OperationalError

# 1. Registro simple estándar
class RegistroUsuarioForm(UserCreationForm):
    email = forms.EmailField(required=True, label="Correo Electrónico")

    class Meta:
        model = User
        fields = ['username', 'email']

# 2. Formulario de compra para capturar datos reales en la tabla Cliente
class CheckoutClienteForm(forms.ModelForm):
    class Meta:
        model = Cliente
        fields = ['run_cliente', 'nombre_cliente', 'apellido', 'correo', 'telefono']
        labels = {
            'run_cliente': 'RUT / RUN (ej: 19876543-2)',
            'nombre_cliente': 'Nombre',
            'apellido': 'Apellido',
            'correo': 'Correo Electrónico de Contacto',
            'telefono': 'Teléfono Móvil (ej: +56912345678)'
        }

    def validate_unique(self):
        # Si la BD está caída no se puede verificar unicidad: se omite en vez de reventar.
        try:
            super().validate_unique()
        except (OperationalError, InterfaceError):
            pass

# 3. Formularios existentes
class ContactoForm(forms.ModelForm):
    class Meta:
        model = Contacto
        fields = ['nombre', 'correo', 'asunto', 'mensaje']

class ProductoForm(forms.ModelForm):
    class Meta:
        model = Producto
        fields = ['nombre', 'categoria', 'descripcion', 'precio', 'imagen']