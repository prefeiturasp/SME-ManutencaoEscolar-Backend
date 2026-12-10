"""Schemas para a API de notificações."""

from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)

from apps.notificacao.serializers import (
    EventoWebhookSerializer,
    NotificacaoDetalheSerializer,
    NotificacaoListSerializer,
    NotificacaoSelecaoSerializer,
)

_TAG = "Notificação"

WEBHOOK_NOTIFICACOES_URL = "/api/v1/webhooks/notificacoes/"

WEBHOOK_NOTIFICACOES_SCHEMA = extend_schema(
    tags=[_TAG],
    summary="Receber evento do webhook de notificações",
    description=(
        f"Endpoint `POST {WEBHOOK_NOTIFICACOES_URL}` que recebe os eventos "
        "publicados pelo próprio sistema e cria as notificações internas. "
        "Não usa JWT: a requisição é autenticada pela assinatura "
        "HMAC-SHA256 de `timestamp.corpo`, enviada em `X-Webhook-Signature`."
        " Reentregas do mesmo evento não duplicam notificações."
    ),
    auth=[],
    parameters=[
        OpenApiParameter(
            "X-Webhook-Timestamp",
            str,
            OpenApiParameter.HEADER,
            required=True,
            description="Instante da assinatura, em segundos (Unix).",
        ),
        OpenApiParameter(
            "X-Webhook-Signature",
            str,
            OpenApiParameter.HEADER,
            required=True,
            description="Assinatura no formato `sha256=<hex>`.",
        ),
    ],
    request=EventoWebhookSerializer,
    responses={
        202: OpenApiResponse(
            description='Evento processado: `{"notificacoes": 0}`.'
        ),
        400: OpenApiResponse(description="Evento ou dados inválidos."),
        401: OpenApiResponse(description="Assinatura inválida ou expirada."),
    },
)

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
