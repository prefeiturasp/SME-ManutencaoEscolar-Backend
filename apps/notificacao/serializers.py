"""Serializers da API de notificações."""

from typing import Any

from rest_framework import serializers

from apps.notificacao.constants import EventoWebhook
from apps.notificacao.models import Notificacao

CAMPOS_USUARIO = ("usuario_id", "usuario_nome", "usuario_rf")
CAMPOS_ANALISE_DRE = (
    "solicitacao_uuid",
    "codigo",
    "unidade_educacional_id",
    *CAMPOS_USUARIO,
)
CAMPOS_ANALISE_GME = (
    "solicitacao_uuid",
    "codigo",
    "unidade_educacional_id",
    "diretoria_regional_id",
    *CAMPOS_USUARIO,
)
CAMPOS_POR_EVENTO = {
    EventoWebhook.SOLICITACAO_ENVIADA_PARA_DRE: (
        "solicitacao_uuid",
        "codigo",
        "diretoria_regional_id",
        *CAMPOS_USUARIO,
    ),
    EventoWebhook.SOLICITACAO_APROVADA_PELA_DRE: CAMPOS_ANALISE_DRE,
    EventoWebhook.SOLICITACAO_REPROVADA_PELA_DRE: CAMPOS_ANALISE_DRE,
    EventoWebhook.SOLICITACAO_DEVOLVIDA_PARA_REVISAO: CAMPOS_ANALISE_DRE,
    EventoWebhook.SOLICITACAO_APROVADA_PELA_GME: CAMPOS_ANALISE_GME,
    EventoWebhook.SOLICITACAO_REPROVADA_PELA_GME: CAMPOS_ANALISE_GME,
    EventoWebhook.SOLICITACAO_REVISAO_SOLICITADA_PELA_GME: (
        "solicitacao_uuid",
        "codigo",
        "diretoria_regional_id",
        *CAMPOS_USUARIO,
    ),
    EventoWebhook.SOLICITACAO_ENVIADA_PARA_GME: (
        "solicitacao_uuid",
        "codigo",
        *CAMPOS_USUARIO,
    ),
}


class NotificacaoSelecaoSerializer(serializers.Serializer):
    """Valida a seleção de notificações para uma ação em lote."""

    uuids = serializers.ListField(
        child=serializers.UUIDField(),
        allow_empty=False,
        max_length=100,
        help_text="UUIDs das notificações selecionadas.",
    )


class NotificacaoListSerializer(serializers.ModelSerializer):
    """Serializa uma notificação para a listagem."""

    codigo = serializers.CharField(read_only=True)
    situacao = serializers.CharField(read_only=True)

    class Meta:
        """Configura os campos exibidos na listagem."""

        model = Notificacao
        fields: tuple[str, ...] = (
            "uuid",
            "codigo",
            "tipo",
            "categoria",
            "titulo",
            "situacao",
            "criado_em",
        )
        read_only_fields: tuple[str, ...] = fields


class EventoWebhookSerializer(serializers.Serializer):
    """Valida o envelope de um evento recebido pelo webhook."""

    id = serializers.UUIDField()
    evento = serializers.ChoiceField(choices=EventoWebhook.choices)
    criado_em = serializers.DateTimeField()
    dados = serializers.DictField()

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Exige no ``dados`` os campos do evento informado."""
        faltantes = [
            campo
            for campo in CAMPOS_POR_EVENTO[attrs["evento"]]
            if campo not in attrs["dados"]
        ]
        if faltantes:
            raise serializers.ValidationError(
                {"dados": f"Campos obrigatórios ausentes: {faltantes}."}
            )
        return attrs


class NotificacaoDetalheSerializer(NotificacaoListSerializer):
    """Serializa os detalhes de uma notificação."""

    class Meta(NotificacaoListSerializer.Meta):
        """Configura os campos exibidos nos detalhes."""

        fields: tuple[str, ...] = (
            *NotificacaoListSerializer.Meta.fields,
            "mensagem",
            "solicitacao_manutencao_uuid",
            "lida_em",
        )
        read_only_fields = fields
