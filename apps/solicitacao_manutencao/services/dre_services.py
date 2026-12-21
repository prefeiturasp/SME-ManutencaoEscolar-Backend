"""Serviços de solicitações de manutenção do perfil DRE."""

from typing import Any

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from apps.core.services.anexo_service import AnexoService
from apps.solicitacao_manutencao.constants import (
    MSG_DRE_DIFERENTE_DO_USUARIO,
    MSG_EDICAO_PERMITIDA_APENAS_A_MESMA_DRE,
    MSG_EXCLUSAO_PERMITIDA_APENAS_NAO_ENVIADA_GME_SME,
    MSG_SOLICITACAO_COM_REGISTRO_DE_ENVIO_GME_SME,
    MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO,
    PerfisSolicitacao,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.repositories.dre_repository import (
    SolicitacaoManutencaoDreRepository,
)
from apps.solicitacao_manutencao.repositories.sme_repository import (
    SolicitacaoManutencaoSmeRepository,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    ArquivoServicoManutencaoBaseRepository,
    ServicoManutencaoBaseRepository,
)
from apps.solicitacao_manutencao.services.notificacao_service import (
    NotificacaoSolicitacaoService,
)
from apps.solicitacao_manutencao.services.solicitacao_service import (
    SolicitacaoManutencaoBaseService,
    aprovar_pela_gme_sme,
    registrar_envio,
    reprovar_pela_gme_sme,
    solicitar_revisao_pela_gme_sme,
    validar_situacao_editavel,
)
from apps.usuarios.models import Usuario


class SolicitacaoManutencaoDreService(SolicitacaoManutencaoBaseService):
    """Orquestra a criação e edição de solicitações pela DRE."""

    repository: SolicitacaoManutencaoDreRepository

    def __init__(
        self,
        repository: SolicitacaoManutencaoDreRepository | None = None,
        servico_repository: ServicoManutencaoBaseRepository | None = None,
        arquivo_repository: (
            ArquivoServicoManutencaoBaseRepository | None
        ) = None,
        anexo_service: AnexoService | None = None,
        sme_repository: SolicitacaoManutencaoSmeRepository | None = None,
        notificacao_service: NotificacaoSolicitacaoService | None = None,
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            repository: Repositório de solicitações de manutenção da DRE.
            servico_repository: Repositório de serviços de manutenção.
            arquivo_repository: Repositório de arquivos de serviços
                de manutenção.
            anexo_service: Serviço de anexos para validação e preparação
                de arquivos.
            sme_repository: Repositório de análises da GME/SME.
            notificacao_service: Serviço de notificações por e-mail.
        """
        super().__init__(
            repository=repository or SolicitacaoManutencaoDreRepository(),
            servico_repository=servico_repository,
            arquivo_repository=arquivo_repository,
            anexo_service=anexo_service,
        )
        self.sme_repository = (
            sme_repository or SolicitacaoManutencaoSmeRepository()
        )
        self.notificacao_service = (
            notificacao_service or NotificacaoSolicitacaoService()
        )

    def deletar(self, solicitacao: dict[str, Any], usuario: Usuario) -> None:
        """Exclui logicamente uma solicitação não enviada para a GME/SME.

        Remove também os serviços, as fotos (inclusive os arquivos
        armazenados) e o histórico de análises da solicitação.

        Args:
            solicitacao: Dados da solicitação a excluir.
            usuario: Usuário DRE responsável pela exclusão.

        Raises:
            ValidationError: Se a situação não for "Não enviada para a
                GME/SME" ou se houver registro de envio para a GME/SME.
        """
        if solicitacao["situacao"] != SituacaoSolicitacao.NAO_ENVIADO_GME_SME:
            raise ValidationError(
                {"situacao": MSG_EXCLUSAO_PERMITIDA_APENAS_NAO_ENVIADA_GME_SME}
            )
        if self.repository.possui_registro_de_envio_gme_sme(solicitacao["id"]):
            raise ValidationError(
                {"situacao": MSG_SOLICITACAO_COM_REGISTRO_DE_ENVIO_GME_SME}
            )
        self.repository.deletar(solicitacao["id"], usuario)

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
        solicitante registrado é a UE; caso contrário, a própria DRE. Quando
        enviada para a GME/SME, registra o envio no histórico de análises.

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
        dados = self._definir_solicitante(
            self._definir_situacao(dados, enviar), usuario
        )
        solicitacao = self._criar_solicitacao_com_servicos(dados, usuario)
        if enviar:
            self._registrar_envio_gme_sme(solicitacao, usuario)
        return solicitacao

    @transaction.atomic
    def atualizar(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
        enviar: bool = False,
    ) -> dict[str, Any]:
        """Atualiza uma solicitação criada por um usuário da mesma DRE.

        Sincroniza os serviços e anexos por UUID. Quando enviada para a
        GME/SME, registra o envio no histórico de análises.

        Args:
            solicitacao: Solicitação a ser atualizada.
            dados: Dados validados da solicitação e de seus serviços.
            usuario: Usuário DRE responsável pela atualização.
            enviar: Indica se a solicitação deve ser enviada para a GME/SME.

        Returns:
            Dados atualizados da solicitação com seus serviços.

        Raises:
            PermissionDenied: Se a solicitação não tiver sido criada por um
                usuário DRE da mesma diretoria regional do usuário.
            ValidationError: Se a situação não permitir edição ou se a
                validação do contexto do solicitante (DRE ou UE) falhar.
        """
        if not self.repository.pode_ser_editada_pelo_usuario(
            solicitacao["id"], usuario
        ):
            raise PermissionDenied(MSG_EDICAO_PERMITIDA_APENAS_A_MESMA_DRE)
        validar_situacao_editavel(
            solicitacao,
            [
                SituacaoSolicitacao.NAO_ENVIADO_GME_SME,
                SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
            ],
        )
        dados = self._definir_solicitante(
            self._definir_situacao(dados, enviar), usuario
        )
        servicos = dados.pop("servicos")

        solicitacao_atualizada = self.repository.atualizar(
            solicitacao, dados, usuario
        )
        solicitacao_atualizada["servicos"] = self._sincronizar_servicos(
            solicitacao["id"], servicos, usuario
        )
        if enviar:
            self._registrar_envio_gme_sme(solicitacao_atualizada, usuario)
        return solicitacao_atualizada

    @transaction.atomic
    def aprovar_pela_sme(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Aprova pela GME/SME uma solicitação e a envia à vistoria.

        Atende solicitações de origem UE e DRE. Após a confirmação da
        transação, notifica por e-mail os usuários UE da unidade da
        solicitação e os usuários DRE da diretoria regional.

        Args:
            solicitacao: Solicitação a ser aprovada.
            dados: Dados validados da análise.
            usuario: Usuário GME/SME responsável pela aprovação.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação da aprovação (`mensagem`).
        """
        resultado = aprovar_pela_gme_sme(
            solicitacao, dados, usuario, self.sme_repository
        )
        transaction.on_commit(
            lambda: self.notificacao_service.notificar_aprovacao_gme_sme(
                solicitacao["id"], resultado["analise"], usuario
            )
        )
        return resultado

    @transaction.atomic
    def reprovar_pela_sme(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Reprova pela GME/SME uma solicitação.

        Atende solicitações de origem UE e DRE. Após a confirmação da
        transação, notifica por e-mail os usuários UE da unidade da
        solicitação e os usuários DRE da diretoria regional.

        Args:
            solicitacao: Solicitação a ser reprovada.
            dados: Dados validados da análise.
            usuario: Usuário GME/SME responsável pela reprovação.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação da reprovação (`mensagem`).
        """
        resultado = reprovar_pela_gme_sme(
            solicitacao, dados, usuario, self.sme_repository
        )
        transaction.on_commit(
            lambda: self.notificacao_service.notificar_reprovacao_gme_sme(
                solicitacao["id"], resultado["analise"], usuario
            )
        )
        return resultado

    @transaction.atomic
    def solicitar_revisao_pela_sme(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Solicita revisão de uma solicitação pela GME/SME.

        Após a confirmação da transação, notifica por e-mail os usuários DRE
        da diretoria regional da solicitação.

        Args:
            solicitacao: Solicitação a ser revisada.
            dados: Dados validados da análise.
            usuario: Usuário GME/SME responsável.

        Returns:
            Dados da análise registrada e mensagem de confirmação.
        """
        resultado = solicitar_revisao_pela_gme_sme(
            solicitacao, dados, usuario, self.sme_repository
        )
        transaction.on_commit(
            lambda: self.notificacao_service.notificar_revisao_gme_sme(
                solicitacao["id"], resultado["analise"], usuario
            )
        )
        return resultado

    @staticmethod
    def _definir_situacao(
        dados: dict[str, Any], enviar: bool
    ) -> dict[str, Any]:
        """Aplica aos dados a situação conforme o envio para a GME/SME.

        Args:
            dados: Dados validados da solicitação.
            enviar: Indica se a solicitação deve ser enviada para a GME/SME.

        Returns:
            Novos dados com a situação (e a data de envio, se enviada).
        """
        if enviar:
            return registrar_envio(
                dados, SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
            )
        return {**dados, "situacao": SituacaoSolicitacao.NAO_ENVIADO_GME_SME}

    def _registrar_envio_gme_sme(
        self, solicitacao: dict[str, Any], usuario: Usuario
    ) -> dict[str, Any]:
        """Registra no histórico de análises o envio para a GME/SME.

        Args:
            solicitacao: Solicitação enviada.
            usuario: Usuário DRE responsável pelo envio.

        Returns:
            Dados da análise registrada.
        """
        return self.repository.criar_historico_analise(
            solicitacao,
            {"decisao": SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME},
            usuario,
        )

    @staticmethod
    def _definir_solicitante(
        dados: dict[str, Any], usuario: Usuario
    ) -> dict[str, Any]:
        """Valida o contexto do solicitante e o aplica aos dados.

        Quando a unidade educacional é informada, ela deve pertencer à DRE
        do usuário e o solicitante é a UE. Caso contrário, a diretoria
        regional informada deve ser a do usuário e o solicitante é a DRE,
        sem unidade educacional nem servidor responsável.

        Args:
            dados: Dados validados da solicitação.
            usuario: Usuário DRE responsável pela operação.

        Returns:
            Novos dados com o solicitante definido.

        Raises:
            ValidationError: Se a unidade educacional não pertencer à DRE do
                usuário ou se a diretoria regional não for a do usuário.
        """
        diretoria_regional = usuario.diretoria_regional
        diretoria_regional_id = (
            diretoria_regional.id if diretoria_regional is not None else None
        )

        unidade = dados.get("unidade_educacional")
        if unidade:
            if unidade.diretoria_regional_id != diretoria_regional_id:
                raise ValidationError(
                    {"unidade_educacional": MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO}
                )
            return {**dados, "solicitante": PerfisSolicitacao.UE}

        if (
            diretoria_regional_id is None
            or dados["diretoria_regional"].id != diretoria_regional_id
        ):
            raise ValidationError(
                {"diretoria_regional": MSG_DRE_DIFERENTE_DO_USUARIO}
            )
        return {
            **dados,
            "solicitante": PerfisSolicitacao.DRE,
            "unidade_educacional": None,
            "servidor_responsavel_ue": None,
        }
