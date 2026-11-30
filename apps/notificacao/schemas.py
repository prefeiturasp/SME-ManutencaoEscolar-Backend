"""Schemas para a API de notificações."""

from drf_spectacular.utils import (
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)

from apps.notificacao.serializers import (
    NotificacaoDetalheSerializer,
    NotificacaoListSerializer,
    NotificacaoSelecaoSerializer,
)

_TAG = "Notificação"

NOTIFICACAO_SCHEMA = extend_schema_view(
    list=extend_schema(
        tags=[_TAG],
        summary="Listar notificações do usuário",
        description=(
            "Lista as notificações do usuário autenticado, das mais "
            "recentes às mais antigas. Aceita filtros por código, tipo, "
            "categoria, título e situação (lida ou não lida)."
        ),
        responses={200: NotificacaoListSerializer(many=True)},
    ),
    retrieve=extend_schema(
        tags=[_TAG],
        summary="Detalhar notificação e marcá-la como lida",
        description=(
            "Retorna os detalhes da notificação do usuário autenticado. "
            "A consulta marca a notificação como lida."
        ),
        responses={
            200: NotificacaoDetalheSerializer,
            404: OpenApiResponse(description="Notificação não encontrada."),
        },
    ),
    marcar_como_lidas=extend_schema(
        tags=[_TAG],
        summary="Marcar notificações como lidas",
        description=(
            "Marca como lidas as notificações selecionadas do usuário "
            "autenticado. Notificações de outros usuários são ignoradas."
        ),
        request=NotificacaoSelecaoSerializer,
        responses={
            200: OpenApiResponse(
                description='`{"quantidade": 0}` das notificações lidas.'
            ),
            400: OpenApiResponse(description="Seleção inválida."),
        },
    ),
    excluir=extend_schema(
        tags=[_TAG],
        summary="Excluir notificações",
        description=(
            "Exclui logicamente as notificações selecionadas do usuário "
            "autenticado. Notificações de outros usuários são ignoradas."
        ),
        request=NotificacaoSelecaoSerializer,
        responses={
            200: OpenApiResponse(
                description='`{"quantidade": 0}` das notificações excluídas.'
            ),
            400: OpenApiResponse(description="Seleção inválida."),
        },
    ),
    nao_lidas=extend_schema(
        tags=[_TAG],
        summary="Contar notificações não lidas",
        description="Retorna a quantidade de notificações não lidas.",
        responses={200: OpenApiResponse(description='`{"quantidade": 0}`')},
    ),
    opcoes=extend_schema(
        tags=[_TAG],
        summary="Listar opções dos filtros",
        description="Retorna os tipos, categorias e situações disponíveis.",
        responses={200: OpenApiResponse(description="Opções dos filtros.")},
    ),
)
