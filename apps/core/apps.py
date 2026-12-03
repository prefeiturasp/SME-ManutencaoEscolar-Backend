"""Configuração da aplicação Core."""

from django.apps import AppConfig
from sme_sidecar_sdk import runtime
from sme_sidecar_sdk.config import Settings


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"

    def ready(self) -> None:
        """Inicializa os recursos compartilhados da SDK."""
        runtime.configure(
            Settings(
                service_name="sme-manutencao-escolar",
                service_version="1.1.0",
            )
        )
