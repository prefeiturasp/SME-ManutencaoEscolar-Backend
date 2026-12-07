"""Assinatura e validação das requisições do webhook de notificações."""

import hashlib
import hmac
import time

PREFIXO_ASSINATURA = "sha256="
TOLERANCIA_SEGUNDOS = 300


def gerar_assinatura(segredo: str, timestamp: str, corpo: bytes) -> str:
    """Gera a assinatura HMAC-SHA256 de uma requisição.

    A assinatura cobre o timestamp e o corpo, o que impede que uma requisição
    capturada seja reenviada com outro horário.

    Args:
        segredo: Segredo compartilhado entre emissor e receptor.
        timestamp: Instante do envio, em segundos desde a época Unix.
        corpo: Corpo da requisição, exatamente como será enviado.

    Returns:
        Assinatura no formato ``sha256=<hexadecimal>``.
    """
    mensagem = timestamp.encode() + b"." + corpo
    resumo = hmac.new(segredo.encode(), mensagem, hashlib.sha256).hexdigest()
    return f"{PREFIXO_ASSINATURA}{resumo}"


def assinatura_valida(
    segredo: str,
    timestamp: str,
    corpo: bytes,
    assinatura: str,
    agora: float | None = None,
) -> bool:
    """Confere a assinatura e a validade do timestamp de uma requisição.

    Args:
        segredo: Segredo compartilhado entre emissor e receptor.
        timestamp: Valor do cabeçalho de timestamp.
        corpo: Corpo bruto da requisição recebida.
        assinatura: Valor do cabeçalho de assinatura.
        agora: Instante de referência; usa o relógio atual por padrão.

    Returns:
        ``True`` se o timestamp está dentro da tolerância e a assinatura
        confere; caso contrário, ``False``.
    """
    try:
        enviado_em = float(timestamp)
    except ValueError:
        return False
    referencia = time.time() if agora is None else agora
    if abs(referencia - enviado_em) > TOLERANCIA_SEGUNDOS:
        return False
    esperada = gerar_assinatura(segredo, timestamp, corpo)
    return hmac.compare_digest(esperada, assinatura)
