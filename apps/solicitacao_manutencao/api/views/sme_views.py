"""Views de solicitações de manutenção do perfil GME/SME."""

from typing import Any

from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from apps.solicitacao_manutencao.api.views.solicitacao_views import (
    SolicitacaoManutencaoBaseViewSet,
)
from apps.solicitacao_manutencao.constants import PerfisSolicitacao
from apps.solicitacao_manutencao.schemas import (
    SOLICITACAO_MANUTENCAO_SME_SCHEMA,
)
from apps.solicitacao_manutencao.serializers import (
    HistoricoAprovacaoGmeSmeSerializer,
)
from apps.solicitacao_manutencao.services.dre_services import (
    SolicitacaoManutencaoDreService,
)
from apps.solicitacao_manutencao.services.ue_services import (
    SolicitacaoManutencaoUeService,
)
from apps.usuarios.models import Usuario
from apps.usuarios.permissions import PermissaoPerfilSME, PermissaoSolicitacoes


@SOLICITACAO_MANUTENCAO_SME_SCHEMA
class SolicitacaoManutencaoSmeViewSet(SolicitacaoManutencaoBaseViewSet):
    """Disponibiliza as operações de solicitações do perfil GME/SME."""

    permission_classes = [PermissaoSolicitacoes, PermissaoPerfilSME]
    http_method_names = ["put", "options"]
    serializer_classes: dict[str, type[BaseSerializer]] = {
        "aprovar_solicitacao_pela_sme": HistoricoAprovacaoGmeSmeSerializer,
    }

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.ue_service = SolicitacaoManutencaoUeService()
        self.dre_service = SolicitacaoManutencaoDreService()

    def _aprovar_pela_sme(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Aprova a solicitação pelo serviço correspondente à sua origem.

        Args:
            solicitacao: Solicitação a ser aprovada.
            dados: Dados validados da análise.
            usuario: Usuário GME/SME responsável pela aprovação.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação da aprovação (`mensagem`).
        """
        if solicitacao["solicitante"] == PerfisSolicitacao.DRE:
            return self.dre_service.aprovar_pela_sme(
                solicitacao, dados, usuario
            )
        return self.ue_service.aprovar_pela_sme(solicitacao, dados, usuario)

    @action(
        detail=False,
        methods=["put"],
        url_path=r"aprovar-solicitacao-pela-sme/(?P<uuid>[^/.]+)",
    )
    def aprovar_solicitacao_pela_sme(
        self, request: Request, uuid: str
    ) -> Response:
        """Aprova uma solicitação pela GME/SME e a envia para a vistoria.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a aprovar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao(
            request, uuid, self._aprovar_pela_sme
        )
