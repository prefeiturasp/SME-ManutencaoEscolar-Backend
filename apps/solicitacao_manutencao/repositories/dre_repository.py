"""Repositórios do domínio de solicitações de manutenção."""

from functools import partial
from typing import Any, cast

from django.db import transaction
from django.db.models import Q, QuerySet

from apps.solicitacao_manutencao.constants import SituacaoSolicitacao
from apps.solicitacao_manutencao.models import (
    HistoricoAnaliseSolicitacao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    SolicitacaoManutencaoBaseRepository,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import Usuario


class SolicitacaoManutencaoDreRepository(SolicitacaoManutencaoBaseRepository):
    """Gerencia a persistência de solicitações de manutenção pela DRE."""

    campos_analise = ("decisao", "observacoes")

    def listar_por_usuario(
        self, usuario: Usuario | None
    ) -> QuerySet[SolicitacaoManutencao, dict[str, Any]]:
        """Lista solicitações enviadas para a DRE do usuário.

        Args:
            usuario: Usuário DRE responsável pela análise.

        Returns:
            Queryset de dicionários com dados resumidos.
        """
        if usuario is None or usuario.diretoria_regional_id is None:
            queryset = self.model.objects.none()
        else:
            queryset = self.model.objects.filter(
                Q(
                    unidade_educacional__diretoria_regional_id=(
                        usuario.diretoria_regional_id
                    )
                )
                | Q(diretoria_regional_id=usuario.diretoria_regional_id),
            ).exclude(situacao=SituacaoSolicitacao.NAO_ENVIADO_DRE)

        return cast(
            QuerySet[SolicitacaoManutencao, dict[str, Any]],
            queryset.values(*self.campos_listagem),
        )

    def pode_ser_editada_pelo_usuario(
        self, solicitacao_id: int, usuario: Usuario
    ) -> bool:
        """Verifica se o usuário DRE pode editar a solicitação.

        A solicitação deve ter sido criada por um usuário DRE e pertencer à
        mesma diretoria regional do usuário informado, diretamente ou por
        meio da unidade educacional.

        Args:
            solicitacao_id: Identificador da solicitação.
            usuario: Usuário a ser verificado.

        Returns:
            ``True`` se a solicitação foi criada por um usuário DRE e
            pertence à DRE do usuário.
        """
        if usuario.diretoria_regional_id is None:
            return False
        return self.model.objects.filter(
            Q(diretoria_regional_id=usuario.diretoria_regional_id)
            | Q(
                unidade_educacional__diretoria_regional_id=(
                    usuario.diretoria_regional_id
                )
            ),
            pk=solicitacao_id,
            criado_por__cargo__perfil=PerfilAcesso.DRE,
        ).exists()

    def possui_registro_de_envio_gme_sme(self, solicitacao_id: int) -> bool:
        """Verifica se a solicitação já foi enviada para a GME/SME.

        Args:
            solicitacao_id: Identificador da solicitação.

        Returns:
            ``True`` se houver análise registrada com o envio para a
            GME/SME, ainda que a solicitação tenha voltado para a DRE.
        """
        return HistoricoAnaliseSolicitacao.objects.filter(
            solicitacao_manutencao_id=solicitacao_id,
            decisao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        ).exists()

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

    @transaction.atomic
    def registrar_analise(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Atualiza a solicitação e registra a análise da DRE.

        Args:
            solicitacao: Dados da solicitação analisada.
            dados: Campos da solicitação e da análise já validados.
            usuario: Usuário responsável pela análise.

        Returns:
            Dados da análise registrada.
        """
        dados_analise = {
            campo: dados[campo]
            for campo in self.campos_analise
            if campo in dados
        }
        dados_solicitacao = {
            campo: valor
            for campo, valor in dados.items()
            if campo not in self.campos_analise
        }
        self._atualizar_campos(solicitacao, dados_solicitacao, usuario)
        analise = self.criar_historico_analise(
            solicitacao, dados_analise, usuario
        )
        self._registrar_situacoes_da_analise(
            solicitacao["id"], dados_analise, dados_solicitacao, usuario
        )
        return analise

    def _registrar_situacoes_da_analise(
        self,
        solicitacao_id: int,
        dados_analise: dict[str, Any],
        dados_solicitacao: dict[str, Any],
        usuario: Usuario,
    ) -> None:
        """Registra no histórico a decisão da DRE e a nova situação.

        A decisão leva as observações da análise. Quando a solicitação passa
        para outra situação (por exemplo, aguardando análise da GME/SME), ela
        também é registrada.

        Args:
            solicitacao_id: Identificador da solicitação analisada.
            dados_analise: Decisão e observações da análise.
            dados_solicitacao: Campos aplicados à solicitação.
            usuario: Usuário responsável pela análise.
        """
        decisao = dados_analise["decisao"]
        self.registrar_situacao(
            solicitacao_id,
            decisao,
            usuario,
            dados_analise.get("observacoes", ""),
        )
        nova_situacao = dados_solicitacao.get("situacao")
        if nova_situacao is not None and nova_situacao != decisao:
            self.registrar_situacao(
                solicitacao_id, str(nova_situacao), usuario
            )
