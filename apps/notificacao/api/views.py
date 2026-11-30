"""Views da API de notificações."""

from typing import Any

from django.http import Http404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.mixins import ListModelMixin
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.viewsets import GenericViewSet

from apps.notificacao.constants import (
    MSG_NOTIFICACAO_NAO_ENCONTRADA,
    CategoriaNotificacao,
    SituacaoNotificacao,
    TipoNotificacao,
)
from apps.notificacao.filters import NotificacaoFilter
from apps.notificacao.schemas import NOTIFICACAO_SCHEMA
from apps.notificacao.serializers import (
    NotificacaoDetalheSerializer,
    NotificacaoListSerializer,
    NotificacaoSelecaoSerializer,
)
from apps.notificacao.services.notificacao_service import NotificacaoService
from apps.usuarios.models import Usuario


def _opcoes(escolhas: Any) -> list[dict[str, str]]:
    """Retorna as escolhas de um enum em valor e rótulo."""
    return [
        {"value": escolha.value, "label": escolha.label}
        for escolha in escolhas
    ]


@NOTIFICACAO_SCHEMA
class NotificacaoViewSet(ListModelMixin, GenericViewSet):
    """Disponibiliza as notificações do usuário autenticado."""

    http_method_names = ["get", "post", "options"]
    filter_backends = [DjangoFilterBackend]
    filterset_class = NotificacaoFilter
    lookup_field = "uuid"

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.service = NotificacaoService()

    def get_serializer_class(self) -> type[BaseSerializer]:
        """Retorna o serializer apropriado para a ação atual."""
        if self.action == "retrieve":
            return NotificacaoDetalheSerializer
        if self.action in ("marcar_como_lidas", "excluir"):
            return NotificacaoSelecaoSerializer
        return NotificacaoListSerializer

    def _usuario_logado(self) -> Usuario | None:
        """Retorna o usuário autenticado, quando houver."""
        usuario = self.request.user
        return usuario if usuario.is_authenticated else None

    def get_queryset(self) -> Any:
        """Retorna as notificações do usuário autenticado."""
        return self.service.listar_por_usuario(self._usuario_logado())

    def retrieve(self, request: Request, uuid: str) -> Response:
        """Retorna os detalhes da notificação e a marca como lida.

        Args:
            request: Requisição de consulta.
            uuid: UUID da notificação.

        Returns:
            Resposta com os dados detalhados da notificação.

        Raises:
            Http404: Se a notificação não existir para o usuário.
        """
        notificacao = self.service.abrir(self._usuario_logado(), uuid)
        if notificacao is None:
            raise Http404(MSG_NOTIFICACAO_NAO_ENCONTRADA)
        return Response(self.get_serializer(notificacao).data)

    def _uuids_selecionados(self, request: Request) -> list[Any]:
        """Valida e retorna os UUIDs enviados na ação em lote."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return list(serializer.validated_data["uuids"])

    @action(detail=False, methods=["post"], url_path="marcar-como-lidas")
    def marcar_como_lidas(self, request: Request) -> Response:
        """Marca como lidas as notificações selecionadas.

        Args:
            request: Requisição com os UUIDs selecionados.

        Returns:
            Resposta com a quantidade de notificações atualizadas.
        """
        quantidade = self.service.marcar_como_lidas(
            self._usuario_logado(), self._uuids_selecionados(request)
        )
        return Response({"quantidade": quantidade}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="excluir")
    def excluir(self, request: Request) -> Response:
        """Exclui as notificações selecionadas.

        Args:
            request: Requisição com os UUIDs selecionados.

        Returns:
            Resposta com a quantidade de notificações excluídas.
        """
        quantidade = self.service.excluir(
            self._usuario_logado(), self._uuids_selecionados(request)
        )
        return Response({"quantidade": quantidade}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="nao-lidas")
    def nao_lidas(self, request: Request) -> Response:
        """Retorna a quantidade de notificações não lidas do usuário.

        Args:
            request: Requisição de consulta.

        Returns:
            Resposta com a quantidade de notificações não lidas.
        """
        quantidade = self.service.contar_nao_lidas(self._usuario_logado())
        return Response({"quantidade": quantidade}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="opcoes")
    def opcoes(self, request: Request) -> Response:
        """Retorna as opções dos filtros de tipo, categoria e situação.

        Args:
            request: Requisição de consulta.

        Returns:
            Resposta com os valores e rótulos de cada filtro.
        """
        return Response(
            {
                "tipos": _opcoes(TipoNotificacao),
                "categorias": _opcoes(CategoriaNotificacao),
                "situacoes": _opcoes(SituacaoNotificacao),
            },
            status=status.HTTP_200_OK,
        )
