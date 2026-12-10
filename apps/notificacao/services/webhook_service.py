"""Publicação e processamento dos eventos do webhook de notificações."""

import logging
from typing import Any
from uuid import UUID, uuid4

from django.utils import timezone

from apps.notificacao.constants import EventoWebhook
from apps.notificacao.services.notificacao_service import NotificacaoService
from apps.notificacao.tasks import enviar_webhook_notificacao_task

logger = logging.getLogger(__name__)


class WebhookNotificacaoService:
    """Publica eventos no webhook e processa os que chegam ao receptor."""

    def __init__(
        self, notificacao_service: NotificacaoService | None = None
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            notificacao_service: Serviço que cria as notificações internas.
        """
        self.notificacao_service = notificacao_service or NotificacaoService()

    @staticmethod
    def publicar(evento: EventoWebhook, dados: dict[str, Any]) -> str:
        """Agenda o envio assíncrono de um evento para o webhook.

        Args:
            evento: Tipo do evento publicado.
            dados: Dados do evento, serializáveis em JSON.

        Returns:
            Identificador único do evento publicado.
        """
        envelope: dict[str, Any] = {
            "id": str(uuid4()),
            "evento": evento.value,
            "criado_em": timezone.now().isoformat(),
            "dados": dados,
        }
        enviar_webhook_notificacao_task.delay(envelope)
        evento_id: str = envelope["id"]
        return evento_id

    def processar(
        self,
        evento_id: UUID,
        evento: str,
        dados: dict[str, Any],
    ) -> int:
        """Cria as notificações internas correspondentes a um evento.

        O processamento é idempotente: reentregas do mesmo evento não
        duplicam as notificações.

        Args:
            evento_id: Identificador único do evento.
            evento: Tipo do evento recebido.
            dados: Dados do evento.

        Returns:
            Quantidade de notificações que o evento originou.
        """
        if evento == EventoWebhook.SOLICITACAO_ENVIADA_PARA_DRE:
            criadas = self.notificacao_service.notificar_envio_para_dre(
                evento_id, dados
            )
        elif evento == EventoWebhook.SOLICITACAO_APROVADA_PELA_DRE:
            criadas = self.notificacao_service.notificar_aprovacao_dre(
                evento_id, dados
            )
        elif evento == EventoWebhook.SOLICITACAO_REPROVADA_PELA_DRE:
            criadas = self.notificacao_service.notificar_reprovacao_dre(
                evento_id, dados
            )
        else:
            raise ValueError(f"Evento desconhecido: {evento}")
        return len(criadas)
