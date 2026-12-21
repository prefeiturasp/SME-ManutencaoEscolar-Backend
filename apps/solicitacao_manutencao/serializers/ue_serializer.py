"""Serializers específicos do perfil Unidade Educacional."""

from rest_framework import serializers

from apps.escola.models.unidade_educacional import Unidadeeducacional
from apps.escola.serializers.unidade_educacional_serializers import (
    UnidadeEducacionalResumoSerializer,
)
from apps.solicitacao_manutencao.serializers.base_serializer import (
    SolicitacaoManutencaoCriarEditarSerializer,
    SolicitacaoManutencaoDetalheSerializer,
)


class SolicitacaoManutencaoUeCriarEditarSerializer(
    SolicitacaoManutencaoCriarEditarSerializer
):
    """Valida solicitação criada ou editada pelo perfil UE."""

    unidade_educacional = serializers.SlugRelatedField(
        slug_field="uuid",
        queryset=Unidadeeducacional.objects.all(),
        required=True,
    )


class SolicitacaoManutencaoDetalheUeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para o perfil UE."""

    serializer_unidade_educacional = UnidadeEducacionalResumoSerializer
