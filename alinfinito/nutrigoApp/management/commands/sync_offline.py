import json
import os

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from nutrigoApp.models import Producto
from nutrigoApp.api_views import validar_productos


class Command(BaseCommand):
    help = 'Carga masiva de productos desde un archivo JSON offline.'

    def add_arguments(self, parser):
        parser.add_argument('json_path', type=str, help='Ruta al archivo JSON')

    def handle(self, *args, **options):
        ruta = options['json_path']
        if not os.path.exists(ruta):
            raise CommandError(f"El archivo '{ruta}' no existe.")
        try:
            with open(ruta, 'r', encoding='utf-8-sig') as f:
                data = json.load(f)
        except json.JSONDecodeError as e:
            raise CommandError(f'JSON mal formado: {e}')

        registros = data.get('datos', []) if isinstance(data, dict) else data
        if not isinstance(registros, list) or not registros:
            raise CommandError('No hay registros para sincronizar.')

        instancias, errores = validar_productos(registros)
        if instancias:
            with transaction.atomic():
                Producto.objects.bulk_create(instancias, batch_size=500)
            self.stdout.write(self.style.SUCCESS(f'Insertados: {len(instancias)} productos.'))
        for e in errores:
            self.stdout.write(self.style.WARNING(f"Descartado #{e['indice']}: {e['motivo']}"))