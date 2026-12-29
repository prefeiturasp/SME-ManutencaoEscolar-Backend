"""Publicação e processamento dos eventos do webhook de notificações."""

import logging
from collections.abc import Callable
from typing import Any
from uuid import UUID, uuid4

from django.utils import timezone

from apps.notificacao.constants import EventoWebhook
from apps.notificacao.models import Notificacao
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
        servico = self.notificacao_service
        tratamentos: dict[
            str, Callable[[UUID, dict[str, Any]], list[Notificacao]]
        ] = {
            EventoWebhook.SOLICITACAO_ENVIADA_PARA_DRE: (
                servico.notificar_envio_para_dre
            ),
            EventoWebhook.SOLICITACAO_APROVADA_PELA_DRE: (
                servico.notificar_aprovacao_dre
            ),
            EventoWebhook.SOLICITACAO_REPROVADA_PELA_DRE: (
                servico.notificar_reprovacao_dre
            ),
            EventoWebhook.SOLICITACAO_DEVOLVIDA_PARA_REVISAO: (
                servico.notificar_devolucao_para_revisao
            ),
            EventoWebhook.SOLICITACAO_APROVADA_PELA_GME: (
                servico.notificar_aprovacao_pela_gme_sme
            ),
            EventoWebhook.SOLICITACAO_REPROVADA_PELA_GME: (
                servico.notificar_reprovacao_pela_gme_sme
            ),
            EventoWebhook.SOLICITACAO_REVISAO_SOLICITADA_PELA_GME: (
                servico.notificar_revisao_pela_gme_sme
            ),
            EventoWebhook.SOLICITACAO_ENVIADA_PARA_GME: (
                servico.notificar_envio_para_gme_sme
            ),
        }
        if evento not in tratamentos:
            raise ValueError(f"Evento desconhecido: {evento}")
        criadas = tratamentos[evento](evento_id, dados)
        return len(criadas)
