"""Modelos do domínio de notificações."""

from django.conf import settings
from django.db import models

from apps.core.models.mixins import BaseModel
from apps.notificacao.constants import (
    CategoriaNotificacao,
    SituacaoNotificacao,
    TipoNotificacao,
)


class Notificacao(BaseModel):
    """Representa uma notificação interna destinada a um usuário."""

    destinatario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notificacoes",
    )
    tipo = models.CharField(max_length=30, choices=TipoNotificacao.choices)
    categoria = models.CharField(
        max_length=20,
        choices=CategoriaNotificacao.choices,
        default=CategoriaNotificacao.AVISO,
    )
    titulo = models.CharField(max_length=500)
    mensagem = models.TextField()
    solicitacao_manutencao_uuid = models.UUIDField(null=True, blank=True)
    lida = models.BooleanField(default=False)
    lida_em = models.DateTimeField(null=True, blank=True)
    evento_uuid = models.UUIDField(null=True, blank=True)

    class Meta:
        """Configura os metadados da notificação."""

        verbose_name = "Notificação"
        verbose_name_plural = "Notificações"
        ordering = ["-id"]
        constraints = [
            models.UniqueConstraint(
                fields=["destinatario", "evento_uuid"],
                name="notificacao_destinatario_evento_unico",
            )
        ]
        indexes = [
            models.Index(
                fields=["destinatario", "lida"],
                name="notificacao_destinatario_lida",
            )
        ]

    @property
    def codigo(self) -> str:
        """Retorna o número sequencial da notificação com sete dígitos."""
        return f"{self.pk:07d}"

    @property
    def situacao(self) -> str:
        """Retorna a situação de leitura da notificação."""
        if self.lida:
            return SituacaoNotificacao.LIDA.value
        return SituacaoNotificacao.NAO_LIDA.value

    def __str__(self) -> str:
        """Retorna o código e o título da notificação."""
        return f"{self.codigo} - {self.titulo}"
