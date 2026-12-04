"""Serializers da API de notificações."""

from rest_framework import serializers

from apps.notificacao.models import Notificacao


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
