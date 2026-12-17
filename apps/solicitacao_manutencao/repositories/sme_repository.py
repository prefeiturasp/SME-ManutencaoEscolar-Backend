"""Repositório de solicitações de manutenção para o perfil GME/SME."""

from typing import Any, cast

from django.db import transaction
from django.db.models import Q, QuerySet

from apps.solicitacao_manutencao.constants import (
    FASES_VISIVEIS_GME_SME,
    SITUACOES_VISIVEIS_GME_SME,
    FaseSolicitacao,
    FaseVistoria,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import SolicitacaoManutencao
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    SolicitacaoManutencaoBaseRepository,
)
from apps.usuarios.models import Usuario


class SolicitacaoManutencaoSmeRepository(SolicitacaoManutencaoBaseRepository):
    """Gerencia a consulta de solicitações de manutenção pela GME/SME."""

    def listar_por_usuario(
        self, usuario: Usuario | None
    ) -> QuerySet[SolicitacaoManutencao, dict[str, Any]]:
        """Lista as solicitações que já chegaram à GME/SME.

        A GME/SME enxerga as solicitações de todas as unidades a partir da
        situação "Aguardando análise GME/SME", incluindo as que já seguiram
        para as fases de vistoria e execução. Situações anteriores, que
        ainda dependem da UE ou da DRE, não são listadas.

        Args:
            usuario: Usuário GME/SME que consulta as solicitações.

        Returns:
            Queryset de dicionários com dados resumidos.
        """
        if usuario is None:
            queryset = self.model.objects.none()
        else:
            queryset = self.model.objects.filter(
                Q(situacao__in=SITUACOES_VISIVEIS_GME_SME)
                | Q(fase__in=FASES_VISIVEIS_GME_SME)
            )

        return cast(
            QuerySet[SolicitacaoManutencao, dict[str, Any]],
            queryset.values(*self.campos_listagem),
        )

    @transaction.atomic
    def registrar_aprovacao(
        self,
        solicitacao: dict[str, Any],
        dados_analise: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Registra a aprovação da GME/SME e envia a solicitação à vistoria.

        A decisão é registrada no histórico ainda na fase de solicitação.
        Em seguida, a solicitação passa para a fase de vistoria, aguardando
        agendamento, e a nova situação também é registrada no histórico.

        Args:
            solicitacao: Dados da solicitação aprovada.
            dados_analise: Decisão e observações da análise.
            usuario: Usuário GME/SME responsável pela aprovação.

        Returns:
            Dados da análise registrada.
        """
        self.registrar_situacao(
            solicitacao["id"],
            dados_analise["decisao"],
            usuario,
            dados_analise.get("observacoes", ""),
        )
        self._atualizar_campos(
            solicitacao,
            {
                "fase": FaseSolicitacao.VISTORIA,
                "situacao": FaseVistoria.VISTORIA_AGUARDANDO,
            },
            usuario,
        )
        analise = self.criar_historico_analise(
            solicitacao, dados_analise, usuario
        )
        self.registrar_situacao(
            solicitacao["id"], FaseVistoria.VISTORIA_AGUARDANDO, usuario
        )
        return analise

    @transaction.atomic
    def registrar_reprovacao(
        self,
        solicitacao: dict[str, Any],
        dados_analise: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Registra a reprovação da GME/SME na solicitação.

        A solicitação permanece na fase de solicitação com a situação
        "Reprovada (GME/SME)", que é registrada no histórico junto com as
        observações da análise.

        Args:
            solicitacao: Dados da solicitação reprovada.
            dados_analise: Decisão e observações da análise.
            usuario: Usuário GME/SME responsável pela reprovação.

        Returns:
            Dados da análise registrada.
        """
        self._atualizar_campos(
            solicitacao,
            {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
            usuario,
        )
        analise = self.criar_historico_analise(
            solicitacao, dados_analise, usuario
        )
        self.registrar_situacao(
            solicitacao["id"],
            dados_analise["decisao"],
            usuario,
            dados_analise.get("observacoes", ""),
        )
        return analise

    @transaction.atomic
    def registrar_revisao(
        self,
        solicitacao: dict[str, Any],
        dados_analise: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Registra a necessidade de revisão solicitada pela GME/SME.

        Args:
            solicitacao: Dados da solicitação analisada.
            dados_analise: Decisão e observações da análise.
            usuario: Usuário GME/SME responsável pela análise.

        Returns:
            Dados da análise registrada.
        """
        self._atualizar_campos(
            solicitacao,
            {"situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE},
            usuario,
        )
        analise = self.criar_historico_analise(
            solicitacao, dados_analise, usuario
        )
        self.registrar_situacao(
            solicitacao["id"],
            dados_analise["decisao"],
            usuario,
            dados_analise.get("observacoes", ""),
        )
        return analise
