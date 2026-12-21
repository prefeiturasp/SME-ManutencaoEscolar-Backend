"""Views de solicitações de manutenção comuns aos perfis."""

from collections.abc import Callable
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated
from rest_framework.mixins import ListModelMixin
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.serializers import ValidationError as DRFValidationError
from rest_framework.viewsets import GenericViewSet

from apps.core.exceptions import AnexoArquivoError
from apps.solicitacao_manutencao.constants import (
    FaseExecucao,
    FaseSolicitacao,
    FaseVistoria,
    SituacaoSolicitacao,
    TipoAtendimento,
)
from apps.solicitacao_manutencao.filters import SolicitacaoManutencaoFilter
from apps.solicitacao_manutencao.schemas import SOLICITACAO_MANUTENCAO_SCHEMA
from apps.solicitacao_manutencao.serializers import (
    HistoricoSituacaoSolicitacaoSerializer,
    SolicitacaoManutencaoDetalheDreSerializer,
    SolicitacaoManutencaoDetalheSmeSerializer,
    SolicitacaoManutencaoDetalheUeSerializer,
    SolicitacaoManutencaoListSerializer,
)
from apps.solicitacao_manutencao.services.solicitacao_service import (
    SolicitacaoManutencaoService,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import Usuario
from apps.usuarios.permissions import PermissaoSolicitacoes

MSG_SOLICITACAO_NAO_ENCONTRADA = "Solicitação não encontrada."
MSG_USUARIO_NAO_IDENTIFICADO = "Usuário não identificado."


class SolicitacaoManutencaoBaseViewSet(GenericViewSet):
    """Reúne os fluxos comuns às views de solicitações de manutenção."""

    permission_classes = [PermissaoSolicitacoes]
    lookup_field = "uuid"
    serializer_classes: dict[str, type[BaseSerializer]] = {}
    serializer_class_padrao: type[BaseSerializer] | None = None

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.service = SolicitacaoManutencaoService()

    def get_serializer_class(self) -> type[BaseSerializer]:
        """Retorna o serializer apropriado para a ação atual."""
        serializer_class = self.serializer_classes.get(
            self.action, self.serializer_class_padrao
        )
        if serializer_class is None:
            return super().get_serializer_class()
        return serializer_class

    def get_queryset(self) -> Any:
        """Retorna o queryset das solicitações visíveis ao usuário.

        Returns:
            Queryset de solicitações visíveis para o usuário autenticado.
        """
        return self.service.listar_por_usuario(self._usuario_logado())

    def _usuario_logado(self) -> Usuario | None:
        """Retorna o usuário autenticado, quando houver."""
        usuario = self.request.user
        return usuario if usuario.is_authenticated else None

    def _criar_solicitacao(
        self,
        request: Request,
        criar: Callable[..., dict[str, Any]],
    ) -> Response:
        """Executa o fluxo comum de criação de uma solicitação.

        Args:
            request: Requisição com os dados da solicitação e o parâmetro
                ``enviar``.
            criar: Método do serviço que cria a solicitação.

        Returns:
            Resposta com os dados da solicitação criada.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
            DRFValidationError: Se o serviço rejeitar os dados informados.
        """
        usuario = self._usuario_logado()
        if usuario is None:
            raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        enviar = request.query_params.get("enviar") == "true"
        try:
            serializer.instance = criar(
                serializer.validated_data,
                usuario,
                enviar=enviar,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc

        return Response(serializer.data, status=status.HTTP_201_CREATED)

    def _editar_solicitacao(
        self,
        request: Request,
        uuid: str,
        atualizar: Callable[..., dict[str, Any]],
    ) -> Response:
        """Executa o fluxo comum de edição de uma solicitação.

        Args:
            request: Requisição com os dados atualizados e o parâmetro
                ``enviar``.
            uuid: UUID da solicitação a atualizar.
            atualizar: Método do serviço que atualiza a solicitação.

        Returns:
            Resposta com os dados atualizados da solicitação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
            Http404: Se a solicitação não existir ou não estiver visível.
            DRFValidationError: Se o serviço rejeitar os dados informados.
        """
        try:
            usuario = self._usuario_logado()
            if usuario is None:
                raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
            solicitacao = self.service.get_detalhes_solicitacao(usuario, uuid)
            if solicitacao is None:
                raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
            serializer = self.get_serializer(solicitacao, data=request.data)
            serializer.is_valid(raise_exception=True)
            enviar = request.query_params.get("enviar") == "true"
            serializer.instance = atualizar(
                solicitacao,
                serializer.validated_data,
                usuario,
                enviar=enviar,
            )
            return Response(serializer.data, status=status.HTTP_200_OK)
        except AnexoArquivoError as exc:
            raise DRFValidationError(
                {"title": exc.title, "detail": exc.detail}
            ) from exc
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc

    def _analisar_solicitacao(
        self,
        request: Request,
        uuid: str,
        analisar: Callable[
            [dict[str, Any], dict[str, Any], Usuario], dict[str, Any]
        ],
    ) -> Response:
        """Executa o fluxo comum de análise de uma solicitação.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação analisada.
            analisar: Método do serviço que registra a análise.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
            Http404: Se a solicitação não existir ou não estiver visível.
            DRFValidationError: Se os dados da análise forem inválidos ou se
                o serviço rejeitar a análise.
        """
        usuario = self._usuario_logado()
        if usuario is None:
            raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
        solicitacao = self.service.get_detalhes_solicitacao(usuario, uuid)
        if solicitacao is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            resultado = analisar(
                solicitacao, serializer.validated_data, usuario
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc
        serializer.instance = resultado["analise"]
        return Response(
            {"dados": serializer.data, "detail": resultado["mensagem"]},
            status=status.HTTP_200_OK,
        )

    def _deletar_solicitacao(
        self,
        uuid: str,
        deletar: Callable[[dict[str, Any], Usuario], None],
    ) -> Response:
        """Executa o fluxo comum de exclusão de uma solicitação.

        Args:
            uuid: UUID da solicitação.
            deletar: Método do serviço que exclui a solicitação.

        Returns:
            Resposta sem conteúdo após a exclusão.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
            Http404: Se a solicitação não existir ou não estiver visível.
            DRFValidationError: Se o serviço rejeitar a exclusão.
        """
        usuario = self._usuario_logado()
        if usuario is None:
            raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
        solicitacao = self.service.get_detalhes_solicitacao(usuario, uuid)
        if solicitacao is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        try:
            deletar(solicitacao, usuario)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


@SOLICITACAO_MANUTENCAO_SCHEMA
class SolicitacaoManutencaoViewSet(
    ListModelMixin, SolicitacaoManutencaoBaseViewSet
):
    """Disponibiliza a consulta de solicitações para todos os perfis."""

    http_method_names = ["get", "options"]
    filter_backends = [DjangoFilterBackend]
    filterset_class = SolicitacaoManutencaoFilter
    serializer_classes: dict[str, type[BaseSerializer]] = {
        "list": SolicitacaoManutencaoListSerializer,
        "historico": HistoricoSituacaoSolicitacaoSerializer,
    }

    def get_serializer_class(self) -> type[BaseSerializer]:
        """Retorna o serializer apropriado para a ação atual.

        Nos detalhes, o serializer é escolhido conforme o perfil do usuário.
        """
        if self.action == "retrieve":
            usuario = self._usuario_logado()
            perfil = usuario.perfil if usuario is not None else None
            if perfil == PerfilAcesso.DRE:
                return SolicitacaoManutencaoDetalheDreSerializer
            if perfil == PerfilAcesso.SME:
                return SolicitacaoManutencaoDetalheSmeSerializer
            return SolicitacaoManutencaoDetalheUeSerializer
        return super().get_serializer_class()

    def retrieve(self, request: Request, uuid: str) -> Response:
        """Retorna os detalhes de uma solicitação visível pelo UUID.

        Args:
            request: Requisição de consulta.
            uuid: UUID da solicitação.

        Returns:
            Resposta com os dados detalhados da solicitação.

        Raises:
            Http404: Se a solicitação não existir ou não estiver visível.
        """
        solicitacao = self.service.get_detalhes_solicitacao(
            self._usuario_logado(), uuid
        )
        if solicitacao is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        serializer = self.get_serializer(solicitacao)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="historico")
    def historico(self, request: Request, uuid: str) -> Response:
        """Retorna o histórico de situações de uma solicitação visível.

        Args:
            request: Requisição de consulta.
            uuid: UUID da solicitação.

        Returns:
            Resposta com os registros do mais recente ao mais antigo.

        Raises:
            Http404: Se a solicitação não existir ou não estiver visível.
        """
        historico = self.service.listar_historico_situacoes(
            self._usuario_logado(), uuid
        )
        if historico is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        return Response(self.get_serializer(historico, many=True).data)

    @action(detail=False, methods=["get"], url_path="situacoes")
    def situacoes(self, request: Request) -> Response:
        """Retorna as situações disponíveis para uma solicitação.

        Args:
            request: Requisição para consulta das situações.

        Returns:
            Resposta com os valores e rótulos das situações.
        """
        return Response(
            {
                choice.value: [
                    {"value": sub_choice.value, "label": sub_choice.label}
                    for sub_choice in enum_choices
                ]
                for choice, enum_choices in (
                    (FaseSolicitacao.SOLICITACAO, SituacaoSolicitacao),
                    (FaseSolicitacao.VISTORIA, FaseVistoria),
                    (FaseSolicitacao.EXECUCAO, FaseExecucao),
                )
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="fases")
    def fases(self, request: Request) -> Response:
        """Retorna as fases disponíveis para uma solicitação.

        Args:
            request: Requisição para consulta das fases.

        Returns:
            Resposta com os valores e rótulos das fases.
        """
        return Response(
            [
                {"value": choice.value, "label": choice.label}
                for choice in FaseSolicitacao
            ],
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="tipos-atendimento")
    def tipos_atendimento(self, request: Request) -> Response:
        """Retorna os tipos de atendimento disponíveis.

        Args:
            request: Requisição para consulta dos tipos de atendimento.

        Returns:
            Resposta com os valores e rótulos dos tipos de atendimento.
        """
        return Response(
            [
                {"value": choice.value, "label": choice.label}
                for choice in TipoAtendimento
            ],
            status=status.HTTP_200_OK,
        )
