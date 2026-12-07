"""Rotas da API de notificações."""

from django.urls import path
from rest_framework.routers import DefaultRouter

from apps.notificacao.api.views import NotificacaoViewSet
from apps.notificacao.api.webhook_views import WebhookNotificacaoView

router = DefaultRouter()
router.trailing_slash = "/?"
router.register(
    r"notificacoes",
    NotificacaoViewSet,
    basename="notificacao",
)

urlpatterns = [
    *router.urls,
    path(
        "webhooks/notificacoes/",
        WebhookNotificacaoView.as_view(),
        name="webhook-notificacoes",
    ),
]
