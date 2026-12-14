"""Tasks assíncronas do domínio de notificações."""

import json
import time
from typing import Any

import requests
from celery import shared_task
from celery.utils.log import get_task_logger
from django.conf import settings

from apps.notificacao.webhook.assinatura import gerar_assinatura

logger = get_task_logger(__name__)

CABECALHO_EVENTO = "X-Webhook-Event"
CABECALHO_ID = "X-Webhook-Id"
CABECALHO_TIMESTAMP = "X-Webhook-Timestamp"
CABECALHO_ASSINATURA = "X-Webhook-Signature"


@shared_task(
    autoretry_for=(requests.RequestException,),
    retry_backoff=True,
    retry_kwargs={"max_retries": 5},
)
def enviar_webhook_notificacao_task(envelope: dict[str, Any]) -> None:
    """Envia um evento assinado para o endpoint do webhook de notificações.

    Falhas de rede e respostas 5xx provocam nova tentativa com backoff, até
    cinco vezes. Respostas 4xx são registradas e não são repetidas, pois o
    receptor rejeitou o evento e reenviá-lo não mudaria o resultado.

    Args:
        envelope: Evento com ``id``, ``evento``, ``criado_em`` e ``dados``.

    Raises:
        requests.RequestException: Em falha de rede ou resposta 5xx, para que
            o Celery agende nova tentativa.
    """
    corpo = json.dumps(envelope, separators=(",", ":")).encode()
    timestamp = str(int(time.time()))
    resposta = requests.post(
        settings.WEBHOOK_NOTIFICACOES_URL,
        data=corpo,
        headers={
            "Content-Type": "application/json",
            CABECALHO_EVENTO: envelope["evento"],
            CABECALHO_ID: envelope["id"],
            CABECALHO_TIMESTAMP: timestamp,
            CABECALHO_ASSINATURA: gerar_assinatura(
                settings.WEBHOOK_NOTIFICACOES_SECRET, timestamp, corpo
            ),
        },
        timeout=settings.WEBHOOK_NOTIFICACOES_TIMEOUT,
    )
    if resposta.status_code >= 500:
        resposta.raise_for_status()
    if not resposta.ok:
        logger.error(
            "Webhook de notificações rejeitado (%s) para o evento '%s': %s",
            resposta.status_code,
            envelope["id"],
            resposta.text[:200],
        )
