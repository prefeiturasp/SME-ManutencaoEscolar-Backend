"""Serializers específicos do perfil Diretoria Regional."""

from typing import Any

from rest_framework import serializers

from apps.escola.models import ResponsavelUnidade
from apps.escola.models.diretoria_regional import DiretoriaRegional
from apps.escola.serializers.unidade_educacional_serializers import (
    ResponsavelUnidadeResumoSerializer,
    UnidadeEducacionalResumoSerializer,
    UnidadeEducacionalSerializer,
)
from apps.solicitacao_manutencao.constants import (
    MSG_DECISAO_DRE_DEVE_SER_APROVADA,
    MSG_DECISAO_DRE_DEVE_SER_REPROVADA,
    MSG_DECISAO_DRE_DEVE_SER_REVISAO,
    MSG_SERVIDOR_RESPONSAVEL_UE_OBRIGATORIO,
    MSG_SERVIDOR_RESPONSAVEL_UE_SEM_UNIDADE,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import (
    HistoricoAnaliseSolicitacao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.serializers.base_serializer import (
    SolicitacaoManutencaoCriarEditarSerializer,
    SolicitacaoManutencaoDetalheSerializer,
)


class SolicitacaoManutencaoDreCriarSerializer(
    SolicitacaoManutencaoCriarEditarSerializer
):
    """Valida e serializa a criação e edição de solicitação pela DRE."""

    diretoria_regional = serializers.SlugRelatedField(
        slug_field="codigo",
        queryset=DiretoriaRegional.objects.all(),
        required=False,
        allow_null=True,
    )
    servidor_responsavel_ue = serializers.SlugRelatedField(
        slug_field="uuid",
        queryset=ResponsavelUnidade.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta(SolicitacaoManutencaoCriarEditarSerializer.Meta):
        """Inclui os campos exclusivos da DRE nos campos de entrada."""

        fields = (
            *SolicitacaoManutencaoCriarEditarSerializer.Meta.fields,
            "diretoria_regional",
            "servidor_responsavel_ue",
        )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Valida o servidor responsável conforme a unidade informada."""
        possui_unidade = bool(attrs.get("unidade_educacional"))
        possui_servidor = bool(attrs.get("servidor_responsavel_ue"))
        if possui_unidade and not possui_servidor:
            raise serializers.ValidationError(
                {
                    "servidor_responsavel_ue": [
                        MSG_SERVIDOR_RESPONSAVEL_UE_OBRIGATORIO
                    ]
                }
            )
        if possui_servidor and not possui_unidade:
            raise serializers.ValidationError(
                {
                    "servidor_responsavel_ue": [
                        MSG_SERVIDOR_RESPONSAVEL_UE_SEM_UNIDADE
                    ]
                }
            )
        return attrs


class HistoricoAprovacaoSolicitacaoSerializer(serializers.ModelSerializer):
    """Valida e serializa uma aprovação da solicitação pela DRE."""

    usuario = serializers.IntegerField(read_only=True)
    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.APROVADA_DRE.value,
                SituacaoSolicitacao.APROVADA_DRE.label,
            )
        ],
        error_messages={"invalid_choice": MSG_DECISAO_DRE_DEVE_SER_APROVADA},
    )

    class Meta:
        """Configura os campos da análise da DRE."""

        model = HistoricoAnaliseSolicitacao
        fields = (
            "uuid",
            "usuario",
            "decisao",
            "observacoes",
            "data_alteracao",
        )
        read_only_fields = ("uuid", "usuario")


class HistoricoReprovacaoSolicitacaoSerializer(
    HistoricoAprovacaoSolicitacaoSerializer
):
    """Valida e serializa a reprovação de uma solicitação pela DRE."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.REPROVADA_DRE.value,
                SituacaoSolicitacao.REPROVADA_DRE.label,
            )
        ],
        error_messages={"invalid_choice": MSG_DECISAO_DRE_DEVE_SER_REPROVADA},
    )


class HistoricoRevisaoSolicitacaoSerializer(
    HistoricoAprovacaoSolicitacaoSerializer
):
    """Valida e serializa a solicitação de revisão da DRE para a UE."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.NECESSIDADE_REVISAO_UE.value,
                SituacaoSolicitacao.NECESSIDADE_REVISAO_UE.label,
            )
        ],
        error_messages={"invalid_choice": MSG_DECISAO_DRE_DEVE_SER_REVISAO},
    )


class SolicitacaoManutencaoDetalheSmeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para os perfis DRE e SME."""

    serializer_unidade_educacional = UnidadeEducacionalResumoSerializer


class UnidadeEducacionalDreSerializer(UnidadeEducacionalSerializer):
    """Serializa a unidade sem dados pessoais dos demais responsáveis."""

    responsaveis = serializers.SerializerMethodField()

    def get_responsaveis(self, obj: Any) -> list[dict[str, str]]:
        """Retorna UUID e nome dos responsáveis atualmente vinculados."""
        return list(
            ResponsavelUnidadeResumoSerializer(
                [item.responsavel for item in obj.responsaveis_atuais],
                many=True,
            ).data
        )


class SolicitacaoManutencaoDetalheDreSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa detalhes para DRE com acesso mínimo aos responsáveis."""

    serializer_unidade_educacional = UnidadeEducacionalDreSerializer

    def get_unidade_educacional(
        self, obj: dict[str, Any] | SolicitacaoManutencao
    ) -> dict[str, Any] | None:
        """Inclui somente o servidor associado à solicitação."""
        dados = super().get_unidade_educacional(obj)
        if dados is None:
            return None
        return dict(dados)
