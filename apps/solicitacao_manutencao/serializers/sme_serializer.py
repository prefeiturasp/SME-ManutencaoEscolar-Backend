"""Serializers específicos do perfil GME/SME."""

from rest_framework import serializers

from apps.escola.serializers.unidade_educacional_serializers import (
    UnidadeEducacionalResumoSerializer,
)
from apps.solicitacao_manutencao.constants import (
    MSG_SITUACAO_GME_SME_DEVE_SER_APROVADA,
    MSG_SITUACAO_GME_SME_DEVE_SER_REPROVADA,
    MSG_SITUACAO_GME_SME_DEVE_SER_REVISAO,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.serializers.base_serializer import (
    AnaliseSolicitacaoSerializer,
    SolicitacaoManutencaoDetalheSerializer,
)


class SolicitacaoManutencaoDetalheSmeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para o perfil SME."""

    serializer_unidade_educacional = UnidadeEducacionalResumoSerializer


class HistoricoAprovacaoGmeSmeSerializer(AnaliseSolicitacaoSerializer):
    """Valida e serializa a aprovação de uma solicitação pela GME/SME."""

    situacao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.APROVADA_GME_SME.value,
                SituacaoSolicitacao.APROVADA_GME_SME.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_SITUACAO_GME_SME_DEVE_SER_APROVADA
        },
    )


class HistoricoReprovacaoGmeSmeSerializer(AnaliseSolicitacaoSerializer):
    """Valida e serializa a reprovação de uma solicitação pela GME/SME."""

    situacao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.REPROVADA_GME_SME.value,
                SituacaoSolicitacao.REPROVADA_GME_SME.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_SITUACAO_GME_SME_DEVE_SER_REPROVADA
        },
    )


class HistoricoRevisaoGmeSmeSerializer(AnaliseSolicitacaoSerializer):
    """Valida a solicitação de revisão da GME/SME."""

    situacao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE.value,
                SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_SITUACAO_GME_SME_DEVE_SER_REVISAO
        },
    )
