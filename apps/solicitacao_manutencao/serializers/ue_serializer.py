"""Serializers específicos do perfil Unidade Educacional."""

from rest_framework import serializers

from apps.escola.models import ResponsavelUnidade
from apps.escola.serializers.unidade_educacional_serializers import (
    UnidadeEducacionalResumoSerializer,
)
from apps.solicitacao_manutencao.serializers.base_serializer import (
    SolicitacaoManutencaoDetalheSerializer,
)


class ServidorResponsavelUeSerializer(serializers.ModelSerializer):
    """Serializa o servidor responsável da UE vinculado à solicitação."""

    class Meta:
        """Configura os campos exibidos do servidor responsável."""

        model = ResponsavelUnidade
        fields = ("uuid", "nome")


class SolicitacaoManutencaoDetalheUeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para o perfil UE."""

    serializer_unidade_educacional = UnidadeEducacionalResumoSerializer
    nome_usuario = serializers.CharField(read_only=True)
    username = serializers.CharField(read_only=True)
    observacoes_ultima_analise = serializers.CharField(
        read_only=True, required=False, allow_null=True, allow_blank=True
    )

    class Meta:
        """Inclui os dados da análise mais recente."""

        model = SolicitacaoManutencaoDetalheSerializer.Meta.model
        fields = (
            *SolicitacaoManutencaoDetalheSerializer.Meta.fields,
            "nome_usuario",
            "username",
            "observacoes_ultima_analise",
        )
