"""Repositório de solicitações de manutenção para o perfil GME/SME."""

from typing import Any, cast

from django.db.models import QuerySet

from apps.solicitacao_manutencao.constants import SITUACOES_VISIVEIS_GME_SME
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
        situação "Aguardando análise GME/SME". Situações anteriores, que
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
                situacao__in=SITUACOES_VISIVEIS_GME_SME
            )

        return cast(
            QuerySet[SolicitacaoManutencao, dict[str, Any]],
            queryset.values(*self.campos_listagem),
        )
