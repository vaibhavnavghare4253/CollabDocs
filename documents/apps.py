from django.apps import AppConfig


class DocumentsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'documents'

    def ready(self):
        # Register Document post_save signal once when the app is ready
        import documents.signals  # noqa: F401
