"""Views de solicitações de manutenção do perfil GME/SME."""

from typing import Any

from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from apps.solicitacao_manutencao.api.views.solicitacao_views import (
    SolicitacaoManutencaoBaseViewSet,
)
from apps.solicitacao_manutencao.schemas import (
    SOLICITACAO_MANUTENCAO_SME_SCHEMA,
)
from apps.solicitacao_manutencao.serializers import (
    HistoricoAprovacaoGmeSmeSerializer,
    HistoricoReprovacaoGmeSmeSerializer,
    HistoricoRevisaoGmeSmeSerializer,
)
from apps.solicitacao_manutencao.services.dre_services import (
    SolicitacaoManutencaoDreService,
)
from apps.usuarios.permissions import PermissaoPerfilSME, PermissaoSolicitacoes


@SOLICITACAO_MANUTENCAO_SME_SCHEMA
class SolicitacaoManutencaoSmeViewSet(SolicitacaoManutencaoBaseViewSet):
    """Disponibiliza as operações de solicitações do perfil GME/SME."""

    permission_classes = [PermissaoSolicitacoes, PermissaoPerfilSME]
    http_method_names = ["put", "options"]
    serializer_classes: dict[str, type[BaseSerializer]] = {
        "aprovar_solicitacao_pela_sme": HistoricoAprovacaoGmeSmeSerializer,
        "reprovar_solicitacao_pela_sme": HistoricoReprovacaoGmeSmeSerializer,
        "solicitar_revisao_pela_sme": HistoricoRevisaoGmeSmeSerializer,
    }

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.dre_service = SolicitacaoManutencaoDreService()

    @action(
        detail=False,
        methods=["put"],
        url_path=r"aprovar-solicitacao-pela-sme/(?P<uuid>[^/.]+)",
    )
    def aprovar_solicitacao_pela_sme(
        self, request: Request, uuid: str
    ) -> Response:
        """Aprova uma solicitação e a envia para a vistoria.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a aprovar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao(
            request, uuid, self.dre_service.aprovar_pela_sme
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"reprovar-solicitacao-pela-sme/(?P<uuid>[^/.]+)",
    )
    def reprovar_solicitacao_pela_sme(
        self, request: Request, uuid: str
    ) -> Response:
        """Reprova uma solicitação.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a reprovar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao(
            request, uuid, self.dre_service.reprovar_pela_sme
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"solicitar-revisao-pela-sme/(?P<uuid>[^/.]+)",
    )
    def solicitar_revisao_pela_sme(
        self, request: Request, uuid: str
    ) -> Response:
        """Solicita revisão de uma solicitação.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a revisar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.
        """
        return self._analisar_solicitacao(
            request, uuid, self.dre_service.solicitar_revisao_pela_sme
        )
