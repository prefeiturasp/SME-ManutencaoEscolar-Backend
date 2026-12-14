"""Repositórios do domínio de solicitações de manutenção."""

from functools import partial
from typing import Any, cast

from django.db import transaction
from django.db.models import QuerySet

from apps.escola.models import HistoricoResponsavel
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
        if usuario is None:
            queryset = self.model.objects.none()
        elif usuario.username:
            # Pegar a unidade do usuário da tabela de usuários.
            unidades_do_usuario = HistoricoResponsavel.objects.filter(
                ativo=True,
                responsavel__registro_funcional=usuario.username,
            ).values("unidade_educacional_id")
            queryset = self.model.objects.filter(
                unidade_educacional_id__in=unidades_do_usuario
            )
        else:
            queryset = self.model.objects.none()

        return cast(
            QuerySet[SolicitacaoManutencao, dict[str, Any]],
            queryset.values(*self.campos_listagem),
        )

    def get_detalhes_solicitacao(
        self, usuario: Usuario | None, uuid: str
    ) -> dict[str, Any] | None:
        """Busca os detalhes de uma solicitação visível à UE.

        Quando a solicitação está em revisão pela UE, inclui os dados da
        análise mais recente (``nome_usuario``, ``username`` e
        ``observacoes``).

        Args:
            usuario: Usuário responsável pela solicitação.
            uuid: UUID da solicitação.

        Returns:
            Dicionário com os detalhes ou ``None`` se não for encontrada.
        """
        solicitacao = super().get_detalhes_solicitacao(usuario, uuid)
        if (
            solicitacao is not None
            and solicitacao["situacao"]
            == SituacaoSolicitacao.NECESSIDADE_REVISAO_UE
        ):
            solicitacao.update(self.obter_ultima_analise(solicitacao["id"]))
        return solicitacao

    @transaction.atomic
    def deletar(self, solicitacao_id: int, usuario: Usuario) -> None:
        """Exclui logicamente a solicitação e seus registros associados.

        Args:
            solicitacao_id: Identificador da solicitação a excluir.
            usuario: Usuário responsável pela exclusão.
        """
        solicitacao = self.model.objects.get(pk=solicitacao_id)
        servicos = solicitacao.servicos_manutencao.all()

        for servico in servicos:
            fotos = servico.fotos.all()
            for foto in fotos:
                transaction.on_commit(partial(foto.arquivo.delete, save=False))
                foto.soft_delete(usuario=usuario)

            servico.soft_delete(usuario=usuario)

        for historico in solicitacao.analises_solicitacao.all():
            historico.soft_delete(usuario=usuario)

        solicitacao.soft_delete(usuario=usuario)


class ServicoManutencaoUeRepository(ServicoManutencaoBaseRepository):
    """Gerencia a persistência de serviços de manutenção."""


class ArquivoServicoManutencaoUeRepository(
    ArquivoServicoManutencaoBaseRepository
):
    """Gerencia a persistência de arquivos de serviços de manutenção."""
