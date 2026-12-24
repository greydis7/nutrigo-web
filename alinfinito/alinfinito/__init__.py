try:
    # Solo se necesita cuando se usa MySQL/MariaDB (ver requirements.txt)
    import pymysql
    from django.db.backends.base.base import BaseDatabaseWrapper

    # Conector compatible con Django
    pymysql.install_as_MySQLdb()

    # Ignorar la verificación de versión mínima de MariaDB
    BaseDatabaseWrapper.check_database_version_supported = lambda self: None
except ImportError:
    pass
