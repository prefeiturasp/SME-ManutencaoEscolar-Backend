"""Repositórios do domínio de solicitações de manutenção."""

from typing import Any, cast

from django.db import transaction
from django.db.models import Q, QuerySet

from apps.solicitacao_manutencao.constants import SituacaoSolicitacao
from apps.solicitacao_manutencao.models import (
    HistoricoSituacaoSolicitacao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    SolicitacaoManutencaoBaseRepository,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import Usuario


class SolicitacaoManutencaoDreRepository(SolicitacaoManutencaoBaseRepository):
    """Gerencia a persistência de solicitações de manutenção pela DRE."""

    campos_analise = ("situacao", "observacoes")

    def get_detalhes_solicitacao(
        self, usuario: Usuario | None, uuid: str
    ) -> dict[str, Any] | None:
        """Busca os detalhes da solicitação e inclui a última análise.

        Args:
            usuario: Usuário DRE responsável pela solicitação.
            uuid: UUID da solicitação.

        Returns:
            Detalhes da solicitação com as observações da última análise,
            ou ``None`` se ela não estiver visível ao usuário.
        """
        solicitacao = super().get_detalhes_solicitacao(usuario, uuid)
        situacoes_com_analise_visivel = {
            SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
            SituacaoSolicitacao.REPROVADA_GME_SME,
        }
        if (
            solicitacao is not None
            and solicitacao["situacao"] in situacoes_com_analise_visivel
        ):
            ultima_analise = self.obter_ultima_analise(solicitacao["id"])
            solicitacao.update(ultima_analise)
            solicitacao["observacoes_ultima_analise"] = ultima_analise[
                "observacoes_ultima_analise"
            ]
        return solicitacao

    def listar_por_usuario(
        self, usuario: Usuario | None
    ) -> QuerySet[SolicitacaoManutencao, dict[str, Any]]:
        """Lista solicitações enviadas para a DRE do usuário.

        Args:
            usuario: Usuário DRE responsável pela análise.

        Returns:
            Queryset de dicionários com dados resumidos.
        """
        diretoria_regional = (
            usuario.diretoria_regional if usuario is not None else None
        )
        diretoria_regional_id = (
            diretoria_regional.id if diretoria_regional is not None else None
        )

        if diretoria_regional_id is None:
            queryset = self.model.objects.none()
        else:
            queryset = self.model.objects.filter(
                Q(
                    unidade_educacional__diretoria_regional_id=(
                        diretoria_regional_id
                    )
                )
                | Q(diretoria_regional_id=diretoria_regional_id),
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
        diretoria_regional = usuario.diretoria_regional
        if diretoria_regional is None:
            return False

        diretoria_regional_id = diretoria_regional.id

        return self.model.objects.filter(
            Q(diretoria_regional_id=diretoria_regional_id)
            | Q(
                unidade_educacional__diretoria_regional_id=(
                    diretoria_regional_id
                )
            ),
            pk=solicitacao_id,
            criado_por__historicos_acesso__perfil=PerfilAcesso.DRE,
            criado_por__historicos_acesso__data_fim__isnull=True,
            criado_por__historicos_acesso__deletado_em__isnull=True,
        ).exists()

    def possui_registro_de_envio_gme_sme(self, solicitacao_id: int) -> bool:
        """Verifica se a solicitação já foi enviada para a GME/SME.

        Args:
            solicitacao_id: Identificador da solicitação.

        Returns:
            ``True`` se houver análise registrada com o envio para a
            GME/SME, ainda que a solicitação tenha voltado para a DRE.
        """
        return HistoricoSituacaoSolicitacao.objects.filter(
            solicitacao_manutencao_id=solicitacao_id,
            situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        ).exists()

    @transaction.atomic
    def registrar_analise(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
        nova_situacao: str | None = None,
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
        if nova_situacao is not None:
            dados_solicitacao["situacao"] = nova_situacao
        self._atualizar_campos(solicitacao, dados_solicitacao, usuario)
        historico = self._registrar_situacoes_da_analise(
            solicitacao["id"],
            dados_analise,
            usuario,
            nova_situacao,
        )
        return {
            "uuid": historico["uuid"],
            "usuario": usuario.id,
            **dados_analise,
            "data_alteracao": historico["data_alteracao"],
            "criado_em": historico["criado_em"],
        }

    def _registrar_situacoes_da_analise(
        self,
        solicitacao_id: int,
        dados_analise: dict[str, Any],
        usuario: Usuario,
        nova_situacao: str | None,
    ) -> dict[str, Any]:
        """Registra no histórico a decisão da DRE e a nova situação.

        A decisão leva as observações da análise. Quando a solicitação passa
        para outra situação (por exemplo, aguardando análise da GME/SME), ela
        também é registrada.

        Args:
            solicitacao_id: Identificador da solicitação analisada.
            dados_analise: Decisão e observações da análise.
            usuario: Usuário responsável pela análise.
        """
        situacao = dados_analise["situacao"]
        historico = self.registrar_situacao(
            solicitacao_id,
            situacao,
            usuario,
            dados_analise.get("observacoes", ""),
        )
        if nova_situacao is not None and nova_situacao != situacao:
            self.registrar_situacao(
                solicitacao_id, str(nova_situacao), usuario
            )
        return historico
