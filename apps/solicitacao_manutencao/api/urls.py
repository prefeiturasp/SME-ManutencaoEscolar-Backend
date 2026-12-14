"""Rotas da API de solicitações de manutenção."""

from rest_framework.routers import DefaultRouter

from apps.solicitacao_manutencao.api.views import (
    SolicitacaoManutencaoDreViewSet,
    SolicitacaoManutencaoSmeViewSet,
    SolicitacaoManutencaoUeViewSet,
    SolicitacaoManutencaoViewSet,
)

PREFIXO_SOLICITACOES = r"solicitacoes-manutencao"

router = DefaultRouter()
router.trailing_slash = "/?"

# As views por perfil são registradas antes da geral para que suas rotas
# (ex.: ``solicitacao-ue/``) não sejam capturadas pela rota de detalhe
# (``{uuid}/``) da view geral.
router.register(
    PREFIXO_SOLICITACOES,
    SolicitacaoManutencaoUeViewSet,
    basename="solicitacao-manutencao-ue",
)
router.register(
    PREFIXO_SOLICITACOES,
    SolicitacaoManutencaoDreViewSet,
    basename="solicitacao-manutencao-dre",
)
router.register(
    PREFIXO_SOLICITACOES,
    SolicitacaoManutencaoSmeViewSet,
    basename="solicitacao-manutencao-sme",
)
router.register(
    PREFIXO_SOLICITACOES,
    SolicitacaoManutencaoViewSet,
    basename="solicitacao-manutencao",
)

urlpatterns = router.urls
