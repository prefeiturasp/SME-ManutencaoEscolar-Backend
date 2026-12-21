"""Serializers específicos do perfil Unidade Educacional."""

from apps.escola.serializers.unidade_educacional_serializers import (
    UnidadeEducacionalResumoSerializer,
)
from apps.solicitacao_manutencao.serializers.base_serializer import (
    SolicitacaoManutencaoDetalheSerializer,
)


class SolicitacaoManutencaoDetalheUeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para o perfil UE."""

    serializer_unidade_educacional = UnidadeEducacionalResumoSerializer
