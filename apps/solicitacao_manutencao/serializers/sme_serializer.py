"""Serializers específicos do perfil GME/SME."""

from rest_framework import serializers

from apps.escola.serializers.unidade_educacional_serializers import (
    UnidadeEducacionalResumoSerializer,
)
from apps.solicitacao_manutencao.constants import (
    MSG_DECISAO_GME_SME_DEVE_SER_APROVADA,
    MSG_DECISAO_GME_SME_DEVE_SER_REPROVADA,
    MSG_DECISAO_GME_SME_DEVE_SER_REVISAO,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import HistoricoAnaliseSolicitacao
from apps.solicitacao_manutencao.serializers.base_serializer import (
    SolicitacaoManutencaoDetalheSerializer,
)


class SolicitacaoManutencaoDetalheSmeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para o perfil SME."""

    serializer_unidade_educacional = UnidadeEducacionalResumoSerializer


class HistoricoAnaliseGmeSmeSerializer(serializers.ModelSerializer):
    """Serializa a análise comum aos fluxos de decisão da GME/SME."""

    usuario = serializers.IntegerField(read_only=True)

    class Meta:
        """Configura os campos comuns da análise da GME/SME."""

        model = HistoricoAnaliseSolicitacao
        fields = (
            "uuid",
            "usuario",
            "decisao",
            "observacoes",
            "data_alteracao",
        )
        read_only_fields = ("uuid", "usuario")


class HistoricoAprovacaoGmeSmeSerializer(HistoricoAnaliseGmeSmeSerializer):
    """Valida e serializa a aprovação de uma solicitação pela GME/SME."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.APROVADA_GME_SME.value,
                SituacaoSolicitacao.APROVADA_GME_SME.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_DECISAO_GME_SME_DEVE_SER_APROVADA
        },
    )


class HistoricoReprovacaoGmeSmeSerializer(HistoricoAnaliseGmeSmeSerializer):
    """Valida e serializa a reprovação de uma solicitação pela GME/SME."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.REPROVADA_GME_SME.value,
                SituacaoSolicitacao.REPROVADA_GME_SME.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_DECISAO_GME_SME_DEVE_SER_REPROVADA
        },
    )


class HistoricoRevisaoGmeSmeSerializer(HistoricoAnaliseGmeSmeSerializer):
    """Valida a solicitação de revisão da GME/SME."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE.value,
                SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_DECISAO_GME_SME_DEVE_SER_REVISAO
        },
    )
