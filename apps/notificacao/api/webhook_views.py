"""Endpoint receptor do webhook de notificações."""

from django.conf import settings
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.notificacao.schemas import WEBHOOK_NOTIFICACOES_SCHEMA
from apps.notificacao.serializers import EventoWebhookSerializer
from apps.notificacao.services.webhook_service import (
    WebhookNotificacaoService,
)
from apps.notificacao.tasks import CABECALHO_ASSINATURA, CABECALHO_TIMESTAMP
from apps.notificacao.webhook.assinatura import assinatura_valida

MSG_ASSINATURA_INVALIDA = "Assinatura do webhook inválida."


def _cabecalho(request: Request, nome: str) -> str:
    """Retorna o valor de um cabeçalho ``X-Webhook-*`` da requisição."""
    valor: str = request.META.get(f"HTTP_{nome.upper().replace('-', '_')}", "")
    return valor


@WEBHOOK_NOTIFICACOES_SCHEMA
class WebhookNotificacaoView(APIView):
    """Recebe os eventos do webhook e cria as notificações internas.

    A autenticação não usa JWT: cada requisição é validada pela assinatura
    HMAC-SHA256 do corpo, feita com o segredo compartilhado.
    """

    authentication_classes: list = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        """Valida a assinatura e processa o evento recebido.

        Args:
            request: Requisição assinada com o envelope do evento.

        Returns:
            Resposta 202 com a quantidade de notificações originadas, 401 se
            a assinatura for inválida ou 400 se o evento for inválido.
        """
        corpo = request.body
        if not assinatura_valida(
            settings.WEBHOOK_NOTIFICACOES_SECRET,
            _cabecalho(request, CABECALHO_TIMESTAMP),
            corpo,
            _cabecalho(request, CABECALHO_ASSINATURA),
        ):
            return Response(
                {"detail": MSG_ASSINATURA_INVALIDA},
                status=status.HTTP_401_UNAUTHORIZED,
            )
        serializer = EventoWebhookSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dados = serializer.validated_data
        criadas = WebhookNotificacaoService().processar(
            dados["id"], dados["evento"], dados["dados"]
        )
        return Response(
            {"notificacoes": criadas}, status=status.HTTP_202_ACCEPTED
        )
