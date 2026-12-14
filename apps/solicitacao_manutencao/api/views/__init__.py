"""Views da API de solicitações de manutenção, separadas por perfil."""

from apps.solicitacao_manutencao.api.views.dre_views import (
    SolicitacaoManutencaoDreViewSet,
)
from apps.solicitacao_manutencao.api.views.sme_views import (
    SolicitacaoManutencaoSmeViewSet,
)
from apps.solicitacao_manutencao.api.views.solicitacao_views import (
    SolicitacaoManutencaoViewSet,
)
from apps.solicitacao_manutencao.api.views.ue_views import (
    SolicitacaoManutencaoUeViewSet,
)

__all__ = [
    "SolicitacaoManutencaoDreViewSet",
    "SolicitacaoManutencaoSmeViewSet",
    "SolicitacaoManutencaoUeViewSet",
    "SolicitacaoManutencaoViewSet",
]
