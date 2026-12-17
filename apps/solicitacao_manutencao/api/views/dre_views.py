"""Views de solicitações de manutenção do perfil DRE."""

from typing import Any

from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from apps.solicitacao_manutencao.api.views.solicitacao_views import (
    SolicitacaoManutencaoBaseViewSet,
)
from apps.solicitacao_manutencao.schemas import (
    SOLICITACAO_MANUTENCAO_DRE_SCHEMA,
)
from apps.solicitacao_manutencao.serializers.dre_serializer import (
    HistoricoAprovacaoSolicitacaoSerializer,
    HistoricoReprovacaoSolicitacaoSerializer,
    HistoricoRevisaoSolicitacaoSerializer,
    SolicitacaoManutencaoDreCriarSerializer,
)
from apps.solicitacao_manutencao.services.dre_services import (
    SolicitacaoManutencaoDreService,
)
from apps.solicitacao_manutencao.services.ue_services import (
    SolicitacaoManutencaoUeService,
)
from apps.usuarios.permissions import PermissaoPerfilDRE, PermissaoSolicitacoes


@SOLICITACAO_MANUTENCAO_DRE_SCHEMA
class SolicitacaoManutencaoDreViewSet(SolicitacaoManutencaoBaseViewSet):
    """Disponibiliza as operações de solicitações do perfil DRE."""

    permission_classes = [PermissaoSolicitacoes, PermissaoPerfilDRE]
    http_method_names = ["post", "put", "delete", "options"]
    serializer_classes: dict[str, type[BaseSerializer]] = {
        "criar_solicitacao_dre": SolicitacaoManutencaoDreCriarSerializer,
        "editar_solicitacao_dre": SolicitacaoManutencaoDreCriarSerializer,
        "aprovar_solicitacao_pela_dre": (
            HistoricoAprovacaoSolicitacaoSerializer
        ),
        "reprovar_solicitacao_pela_dre": (
            HistoricoReprovacaoSolicitacaoSerializer
        ),
        "solicitar_revisao_pela_dre": HistoricoRevisaoSolicitacaoSerializer,
    }

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.ue_service = SolicitacaoManutencaoUeService()
        self.dre_service = SolicitacaoManutencaoDreService()

    @action(detail=False, methods=["post"], url_path="solicitacao-dre")
    def criar_solicitacao_dre(self, request: Request) -> Response:
        """DRE cria uma solicitação de manutenção.

        Args:
            request: Requisição com os dados da solicitação.

        Returns:
            Resposta com os dados da solicitação criada.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._criar_solicitacao(request, self.dre_service.criar)

    @action(
        detail=False,
        methods=["put"],
        url_path=r"editar-solicitacao-dre/(?P<uuid>[^/.]+)",
    )
    def editar_solicitacao_dre(self, request: Request, uuid: str) -> Response:
        """DRE atualiza uma solicitação de manutenção criada por ela.

        Args:
            request: Requisição com os dados atualizados.
            uuid: UUID da solicitação a atualizar.

        Returns:
            Resposta com os dados atualizados da solicitação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._editar_solicitacao(
            request, uuid, self.dre_service.atualizar
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"aprovar-solicitacao-pela-dre/(?P<uuid>[^/.]+)",
    )
    def aprovar_solicitacao_pela_dre(
        self, request: Request, uuid: str
    ) -> Response:
        """DRE aprova uma solicitação e a envia para a GME/SME.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a aprovar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao(
            request, uuid, self.ue_service.aprovar_pela_dre
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"reprovar-solicitacao-pela-dre/(?P<uuid>[^/.]+)",
    )
    def reprovar_solicitacao_pela_dre(
        self, request: Request, uuid: str
    ) -> Response:
        """DRE reprova uma solicitação de manutenção.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a reprovar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao(
            request, uuid, self.ue_service.reprovar
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"solicitar-revisao-pela-dre/(?P<uuid>[^/.]+)",
    )
    def solicitar_revisao_pela_dre(
        self, request: Request, uuid: str
    ) -> Response:
        """DRE solicita revisão de uma solicitação.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a ser revisada.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao(
            request, uuid, self.ue_service.solicitar_revisao
        )

    @action(
        detail=False,
        methods=["delete"],
        url_path=r"deletar-solicitacao-dre/(?P<uuid>[^/.]+)",
    )
    def deletar_solicitacao_dre(self, request: Request, uuid: str) -> Response:
        """DRE exclui logicamente uma solicitação não enviada à GME/SME.

        Args:
            request: Requisição de exclusão.
            uuid: UUID da solicitação.

        Returns:
            Resposta sem conteúdo após a exclusão.

        Raises:
            NotAuthenticated: Se o usuário não for identificado.
            Http404: Se a solicitação não estiver visível.
            DRFValidationError: Se a situação ou o registro de envio não
                permitirem a exclusão.
        """
        return self._deletar_solicitacao(uuid, self.dre_service.deletar)
