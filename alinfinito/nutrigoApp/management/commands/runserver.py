from django.contrib.staticfiles.management.commands.runserver import Command as BaseRunserverCommand
from django.db import connection


class Command(BaseRunserverCommand):
    def check_migrations(self):
        try:
            connection.ensure_connection()
            super().check_migrations()
        except Exception:
            self.stdout.write(self.style.WARNING(
                "⚠️ Base de datos desconectada: Omitiendo chequeo de migraciones (Modo Offline Activo)."))