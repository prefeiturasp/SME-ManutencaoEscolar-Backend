"""Configuração da aplicação Notificação."""

from django.apps import AppConfig


class NotificacaoConfig(AppConfig):
    """Configura o domínio de notificações internas do sistema."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.notificacao"
    verbose_name = "Notificações"
