"""Configuração da aplicação Core."""

from django.apps import AppConfig
from sme_sidecar_sdk import runtime
from sme_sidecar_sdk.config import Settings

from config.settings import SME_SERVICE_NAME, SME_SERVICE_VERSION


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"

    def ready(self) -> None:
        """Inicializa os recursos compartilhados da SDK."""
        runtime.configure(
            Settings(
                service_name=SME_SERVICE_NAME,
                service_version=SME_SERVICE_VERSION,
            )
        )
