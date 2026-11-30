"""Rotas da API de notificações."""

from rest_framework.routers import DefaultRouter

from apps.notificacao.api.views import NotificacaoViewSet

router = DefaultRouter()
router.trailing_slash = "/?"
router.register(
    r"notificacoes",
    NotificacaoViewSet,
    basename="notificacao",
)

urlpatterns = router.urls
