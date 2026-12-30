"""Views de solicitações de manutenção do perfil UE."""

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import ValidationError as DRFValidationError

from apps.solicitacao_manutencao.api.views.solicitacao_views import (
    MSG_SOLICITACAO_NAO_ENCONTRADA,
    MSG_USUARIO_NAO_IDENTIFICADO,
    SolicitacaoManutencaoBaseViewSet,
)
from apps.solicitacao_manutencao.schemas import (
    SOLICITACAO_MANUTENCAO_UE_SCHEMA,
)
from apps.solicitacao_manutencao.serializers.ue_serializer import (
    SolicitacaoManutencaoUeCriarEditarSerializer,
)
from apps.solicitacao_manutencao.services.ue_services import (
    SolicitacaoManutencaoUeService,
)
from apps.usuarios.permissions import PermissaoPerfilUE, PermissaoSolicitacoes


@SOLICITACAO_MANUTENCAO_UE_SCHEMA
class SolicitacaoManutencaoUeViewSet(SolicitacaoManutencaoBaseViewSet):
    """Disponibiliza as operações de solicitações do perfil UE."""

    permission_classes = [PermissaoSolicitacoes, PermissaoPerfilUE]
    http_method_names = ["post", "put", "delete", "options"]
    serializer_class_padrao = SolicitacaoManutencaoUeCriarEditarSerializer

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.ue_service = SolicitacaoManutencaoUeService()

    @action(detail=False, methods=["post"], url_path="solicitacao-ue")
    def criar_solicitacao_ue(self, request: Request) -> Response:
        """Unidade Educacional cria uma solicitação de manutenção.

        Args:
            request: Requisição com os dados da solicitação.

        Returns:
            Resposta com os dados da solicitação criada.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._criar_solicitacao(request, self.ue_service.criar)

    @action(
        detail=False,
        methods=["put"],
        url_path=r"editar-solicitacao-ue/(?P<uuid>[^/.]+)",
    )
    def editar_solicitacao_ue(self, request: Request, uuid: str) -> Response:
        """Unidade Educacional atualiza uma solicitação de manutenção.

        Args:
            request: Requisição com os dados atualizados.
            uuid: UUID da solicitação a atualizar.

        Returns:
            Resposta com os dados atualizados da solicitação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._editar_solicitacao(
            request, uuid, self.ue_service.atualizar
        )

    @action(
        detail=False,
        methods=["delete"],
        url_path=r"deletar-solicitacao-ue/(?P<uuid>[^/.]+)",
    )
    def deletar_solicitacao_ue(self, request: Request, uuid: str) -> Response:
        """Unidade Educacional exclui logicamente uma solicitação.

        Args:
            request: Requisição de exclusão.
            uuid: UUID da solicitação.

        Returns:
            Resposta sem conteúdo após a exclusão.

        Raises:
            NotAuthenticated: Se o usuário não for identificado.
            Http404: Se a solicitação não estiver visível.
        """
        usuario = self._usuario_logado()
        if usuario is None:
            raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
        solicitacao = self.service.get_detalhes_solicitacao(usuario, uuid)
        if solicitacao is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        try:
            self.ue_service.deletar(solicitacao, usuario)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)
