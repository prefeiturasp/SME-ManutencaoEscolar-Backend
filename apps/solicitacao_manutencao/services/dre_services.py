"""Serviços de solicitações de manutenção do perfil DRE."""

from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction

from apps.core.services.anexo_service import AnexoService
from apps.solicitacao_manutencao.constants import (
    MSG_DRE_DIFERENTE_DO_USUARIO,
    MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO,
    PerfisSolicitacao,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.repositories.dre_repository import (
    SolicitacaoManutencaoDreRepository,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    ArquivoServicoManutencaoBaseRepository,
    ServicoManutencaoBaseRepository,
)
from apps.solicitacao_manutencao.services.solicitacao_service import (
    SolicitacaoManutencaoBaseService,
    registrar_envio,
)
from apps.usuarios.models import Usuario


class SolicitacaoManutencaoDreService(SolicitacaoManutencaoBaseService):
    """Orquestra a criação de solicitações de manutenção pela DRE."""

    repository: SolicitacaoManutencaoDreRepository

    def __init__(
        self,
        repository: SolicitacaoManutencaoDreRepository | None = None,
        servico_repository: ServicoManutencaoBaseRepository | None = None,
        arquivo_repository: (
            ArquivoServicoManutencaoBaseRepository | None
        ) = None,
        anexo_service: AnexoService | None = None,
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            repository: Repositório de solicitações de manutenção da DRE.
            servico_repository: Repositório de serviços de manutenção.
            arquivo_repository: Repositório de arquivos de serviços
                de manutenção.
            anexo_service: Serviço de anexos para validação e preparação
                de arquivos.
        """
        super().__init__(
            repository=repository or SolicitacaoManutencaoDreRepository(),
            servico_repository=servico_repository,
            arquivo_repository=arquivo_repository,
            anexo_service=anexo_service,
        )

    @transaction.atomic
    def criar(
        self,
        dados: dict[str, Any],
        usuario: Usuario,
        enviar: bool = False,
    ) -> dict[str, Any]:
        """Cria uma solicitação da DRE e seus serviços de forma atômica.

        A solicitação é vinculada à diretoria regional informada, que deve
        ser a mesma do usuário. Quando a unidade educacional é informada, o
        solicitante registrado é a UE; caso contrário, a própria DRE.

        Args:
            dados: Dados validados da solicitação e de seus serviços,
                incluindo a ``diretoria_regional``.
            usuario: Usuário DRE responsável pelo cadastro.
            enviar: Indica se a solicitação deve ser enviada para a GME/SME.

        Returns:
            Dados da solicitação criada com seus serviços associados.

        Raises:
            ValidationError: Se a validação do contexto do solicitante
                (DRE ou UE) falhar.
        """
        if enviar:
            dados = registrar_envio(
                dados, SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
            )
        else:
            dados["situacao"] = SituacaoSolicitacao.NAO_ENVIADO_GME_SME

        if dados.get("unidade_educacional"):
            return self._criar_com_solicitante_ue(dados, usuario)
        return self._criar_com_solicitante_dre(dados, usuario)

    def _criar_com_solicitante_dre(
        self, dados: dict[str, Any], usuario: Usuario
    ) -> dict[str, Any]:
        """Cria a solicitação aberta pela DRE para ela mesma.

        Args:
            dados: Dados validados da solicitação, já com a situação definida.
            usuario: Usuário DRE responsável pelo cadastro.

        Returns:
            Dados da solicitação criada com seus serviços associados.

        Raises:
            ValidationError: Se a diretoria regional informada não for a do
                usuário.
        """
        if dados["diretoria_regional"].id != usuario.diretoria_regional_id:
            raise ValidationError(
                {"diretoria_regional": MSG_DRE_DIFERENTE_DO_USUARIO}
            )
        dados["solicitante"] = PerfisSolicitacao.DRE
        return self._criar_solicitacao_com_servicos(dados, usuario)

    def _criar_com_solicitante_ue(
        self, dados: dict[str, Any], usuario: Usuario
    ) -> dict[str, Any]:
        """Cria pela DRE uma solicitação cujo solicitante é a UE.

        Args:
            dados: Dados validados da solicitação, já com a situação definida
                e com a ``unidade_educacional`` informada.
            usuario: Usuário DRE responsável pelo cadastro.

        Returns:
            Dados da solicitação criada com seus serviços associados.

        Raises:
            ValidationError: Se a unidade educacional não pertencer à DRE do
                usuário.
        """
        unidade = dados["unidade_educacional"]
        if unidade.diretoria_regional_id != usuario.diretoria_regional_id:
            raise ValidationError(
                {"unidade_educacional": MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO}
            )
        dados["solicitante"] = PerfisSolicitacao.UE
        return self._criar_solicitacao_com_servicos(dados, usuario)
