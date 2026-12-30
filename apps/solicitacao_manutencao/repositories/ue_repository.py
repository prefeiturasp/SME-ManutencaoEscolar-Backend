"""Repositórios do domínio de solicitações de manutenção."""

from typing import Any, cast

from django.db.models import QuerySet

from apps.solicitacao_manutencao.constants import SituacaoSolicitacao
from apps.solicitacao_manutencao.models import (
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    ArquivoServicoManutencaoBaseRepository,
    ServicoManutencaoBaseRepository,
    SolicitacaoManutencaoBaseRepository,
)
from apps.usuarios.models import Usuario


class SolicitacaoManutencaoUeRepository(SolicitacaoManutencaoBaseRepository):
    """Gerencia a persistência de solicitações de manutenção."""

    def listar_por_usuario(
        self, usuario: Usuario | None
    ) -> QuerySet[SolicitacaoManutencao, dict[str, Any]]:
        """Lista solicitações visíveis ao usuário.

        O usuário UE visualiza todas as solicitações das unidades às quais
        está vinculado como responsável ativo, independentemente de quem as
        criou.

        Args:
            usuario: Usuário responsável pelas solicitações.
        Returns:
            Queryset de dicionários com dados resumidos.
        """
        unidade_educacional = (
            usuario.unidade_educacional
            if usuario is not None and usuario.username
            else None
        )

        if unidade_educacional is None:
            queryset = self.model.objects.none()
        else:
            queryset = self.model.objects.filter(
                unidade_educacional=unidade_educacional
            )

        return cast(
            QuerySet[SolicitacaoManutencao, dict[str, Any]],
            queryset.values(*self.campos_listagem),
        )

    def get_detalhes_solicitacao(
        self, usuario: Usuario | None, uuid: str
    ) -> dict[str, Any] | None:
        """Busca os detalhes de uma solicitação visível à UE.

        Quando a solicitação está em revisão pela UE ou reprovada pela DRE,
        inclui os dados da análise mais recente (``nome_usuario``,
        ``username`` e ``observacoes``).

        Args:
            usuario: Usuário responsável pela solicitação.
            uuid: UUID da solicitação.

        Returns:
            Dicionário com os detalhes ou ``None`` se não for encontrada.
        """
        solicitacao = super().get_detalhes_solicitacao(usuario, uuid)
        situacoes_com_analise_visivel = {
            SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
            SituacaoSolicitacao.REPROVADA_DRE,
        }
        if (
            solicitacao is not None
            and solicitacao["situacao"] in situacoes_com_analise_visivel
        ):
            solicitacao.update(self.obter_ultima_analise(solicitacao["id"]))
        return solicitacao


class ServicoManutencaoUeRepository(ServicoManutencaoBaseRepository):
    """Gerencia a persistência de serviços de manutenção."""


class ArquivoServicoManutencaoUeRepository(
    ArquivoServicoManutencaoBaseRepository
):
    """Gerencia a persistência de arquivos de serviços de manutenção."""
