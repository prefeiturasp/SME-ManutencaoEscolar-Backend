"""Serviços do domínio de solicitações de manutenção."""

from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from sme_sidecar_sdk import get_logger

from apps.core.exceptions import AnexoArquivoError
from apps.core.services.anexo_service import AnexoService
from apps.solicitacao_manutencao.constants import (
    MSG_SOLICITACAO_APROVADA_DRE,
    MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_DRE,
    MSG_SOLICITACAO_REPROVADA_DRE,
    MSG_SOLICITACAO_REVISAO_DRE,
    PerfisSolicitacao,
)
from apps.solicitacao_manutencao.models import (
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.repositories.dre_repository import (
    SolicitacaoManutencaoDreRepository,
)
from apps.solicitacao_manutencao.repositories.sme_repository import (
    SolicitacaoManutencaoSmeRepository,
)
from apps.solicitacao_manutencao.repositories.ue_repository import (
    ArquivoServicoManutencaoUeRepository,
    ServicoManutencaoUeRepository,
    SolicitacaoManutencaoUeRepository,
)
from apps.solicitacao_manutencao.services.notificacao_service import (
    NotificacaoSolicitacaoService,
)
from apps.solicitacao_manutencao.services.solicitacao_service import (
    SolicitacaoManutencaoBaseService,
    aprovar_pela_gme_sme,
    registrar_envio,
    validar_situacao_editavel,
)
from apps.usuarios.models import Usuario

logger = get_logger(__name__)


class SolicitacaoManutencaoUeService(SolicitacaoManutencaoBaseService):
    """Orquestra a criação de solicitações de manutenção."""

    repository: SolicitacaoManutencaoUeRepository
    servico_repository: ServicoManutencaoUeRepository
    arquivo_repository: ArquivoServicoManutencaoUeRepository

    def __init__(
        self,
        repository: SolicitacaoManutencaoUeRepository | None = None,
        servico_repository: ServicoManutencaoUeRepository | None = None,
        arquivo_repository: ArquivoServicoManutencaoUeRepository | None = None,
        anexo_service: AnexoService | None = None,
        notificacao_service: NotificacaoSolicitacaoService | None = None,
        dre_repository: SolicitacaoManutencaoDreRepository | None = None,
        sme_repository: SolicitacaoManutencaoSmeRepository | None = None,
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            repository: Repositório de solicitações de manutenção.
            servico_repository: Repositório de serviços de manutenção.
            arquivo_repository: Repositório de arquivos de serviços
                de manutenção.
            anexo_service: Serviço de anexos para validação e preparação
                de arquivos.
            notificacao_service: Serviço de notificações por e-mail.
            dre_repository: Repositório de análises da DRE.
            sme_repository: Repositório de análises da GME/SME.
        """
        super().__init__(
            repository=repository or SolicitacaoManutencaoUeRepository(),
            servico_repository=(
                servico_repository or ServicoManutencaoUeRepository()
            ),
            arquivo_repository=(
                arquivo_repository or ArquivoServicoManutencaoUeRepository()
            ),
            anexo_service=anexo_service,
        )
        self.dre_repository = (
            dre_repository or SolicitacaoManutencaoDreRepository()
        )
        self.sme_repository = (
            sme_repository or SolicitacaoManutencaoSmeRepository()
        )
        self.notificacao_service = (
            notificacao_service or NotificacaoSolicitacaoService()
        )

    def deletar(self, solicitacao: dict[str, Any], usuario: Usuario) -> None:
        """Exclui logicamente uma solicitação.

        A exclusão é delegada ao repositório da UE, que usa o método
        ``deletar`` herdado de ``SolicitacaoManutencaoBaseRepository``.

        Args:
            solicitacao: Dados da solicitação a excluir.
            usuario: Usuário responsável pela exclusão.

        Raises:
            ValidationError: Se a situação não permitir a exclusão.
        """
        if solicitacao["situacao"] != SituacaoSolicitacao.NAO_ENVIADO_DRE:
            raise ValidationError(
                {
                    "situacao": (
                        "Apenas solicitações não enviadas à DRE "
                        "podem ser excluídas."
                    )
                }
            )
        try:
            # Repositório da UE (herda ``deletar`` da base).
            self.repository.deletar(solicitacao["id"], usuario)
        except Exception:
            logger.exception(
                f"Falha ao excluir a solicitação {solicitacao.get('codigo')} "
                f"pelo usuário {usuario.uuid}."
            )
            raise

    @transaction.atomic
    def criar(
        self,
        dados: dict[str, Any],
        usuario: Usuario,
        enviar: bool = False,
    ) -> dict[str, Any]:
        """Cria uma solicitação e seus serviços de forma atômica.

        Args:
            dados: Dados validados da solicitação e de seus serviços.
            usuario: Usuário responsável pelo cadastro.
            enviar: Indica se a solicitação deve ser enviada para a DRE.

        Returns:
            Dados da solicitação criada com seus serviços associados.
        """
        try:
            if enviar:
                dados = registrar_envio(
                    dados, SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
                )
            else:
                dados["situacao"] = SituacaoSolicitacao.NAO_ENVIADO_DRE
            dados["solicitante"] = PerfisSolicitacao.UE

            solicitacao = self._criar_solicitacao_com_servicos(dados, usuario)
            if enviar:
                transaction.on_commit(
                    lambda: self.notificacao_service.notificar_envio_para_dre(
                        solicitacao, usuario
                    )
                )

            return solicitacao
        except (ValidationError, AnexoArquivoError):
            raise
        except Exception:
            logger.exception(
                "Falha ao criar solicitação de manutenção para o usuário "
                f"{usuario.uuid}.",
            )
            raise

    @transaction.atomic
    def atualizar(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
        enviar: bool = False,
    ) -> dict[str, Any]:
        """Atualiza solicitação e sincroniza serviços e anexos por UUID.

        Args:
            solicitacao: Solicitação a ser atualizada.
            dados: Dados validados da solicitação e de seus serviços.
            usuario: Usuário responsável pela atualização.
            enviar: Indica se a solicitação deve ser enviada para a DRE.

        Returns:
            Dados atualizados da solicitação com seus serviços.
        """
        try:
            validar_situacao_editavel(
                solicitacao,
                [
                    SituacaoSolicitacao.NAO_ENVIADO_DRE,
                    SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
                ],
            )

            dados = {**dados, "atualizado_por": usuario}
            servicos = dados.pop("servicos", None)

            if enviar:
                dados = registrar_envio(
                    dados, SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
                )
            else:
                dados["situacao"] = SituacaoSolicitacao.NAO_ENVIADO_DRE

            solicitacao_atualizada = self.repository.atualizar(
                solicitacao, dados, usuario
            )

            if servicos is not None:
                solicitacao_atualizada["servicos"] = (
                    self._sincronizar_servicos(
                        solicitacao["id"], servicos, usuario
                    )
                )
            if enviar:
                transaction.on_commit(
                    lambda: self.notificacao_service.notificar_envio_para_dre(
                        solicitacao_atualizada, usuario
                    )
                )
            return solicitacao_atualizada
        except (ValidationError, AnexoArquivoError):
            raise
        except Exception:
            logger.exception(
                f"Falha ao atualizar a solicitação {solicitacao.get('codigo')}"
                f" pelo usuário {usuario.uuid}."
            )
            raise

    @transaction.atomic
    def aprovar_pela_dre(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Aprova uma solicitação pela DRE e a envia para a GME/SME.

        Após a confirmação da transação, notifica por e-mail os usuários UE
        da unidade da solicitação e os usuários GME/SME.

        Args:
            solicitacao: Solicitação a ser aprovada.
            dados: Dados validados da análise.
            usuario: Usuário responsável pela aprovação.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação da aprovação (`mensagem`).
        """
        resultado = self._registrar_analise_pela_dre(
            solicitacao,
            {
                **dados,
                "situacao": SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
            },
            usuario,
            MSG_SOLICITACAO_APROVADA_DRE,
        )
        transaction.on_commit(
            lambda: self.notificacao_service.notificar_aprovacao_dre(
                solicitacao["id"], resultado["analise"], usuario
            )
        )
        transaction.on_commit(
            lambda: self.notificacao_service.notificar_envio_para_gme(
                solicitacao["id"], resultado["analise"], usuario
            )
        )
        return resultado

    @transaction.atomic
    def reprovar(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Reprova uma solicitação pela DRE.

        Após a confirmação da transação, notifica por e-mail os usuários UE
        da unidade da solicitação.

        Args:
            solicitacao: Solicitação a ser reprovada.
            dados: Dados validados da análise.
            usuario: Usuário responsável pela reprovação.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação da reprovação (`mensagem`).
        """
        resultado = self._registrar_analise_pela_dre(
            solicitacao,
            {**dados, "situacao": SituacaoSolicitacao.REPROVADA_DRE},
            usuario,
            MSG_SOLICITACAO_REPROVADA_DRE,
        )
        transaction.on_commit(
            lambda: self.notificacao_service.notificar_reprovacao_dre(
                solicitacao["id"], resultado["analise"], usuario
            )
        )
        return resultado

    @transaction.atomic
    def solicitar_revisao(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Solicita revisão de uma solicitação pela DRE.

        Após a confirmação da transação, publica a notificação interna e
        envia o e-mail aos usuários UE da unidade da solicitação.

        Args:
            solicitacao: Solicitação a ser revisada.
            dados: Dados validados da análise.
            usuario: Usuário responsável pela solicitação de revisão.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação da solicitação de revisão (`mensagem`).
        """
        resultado = self._registrar_analise_pela_dre(
            solicitacao,
            {**dados, "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE},
            usuario,
            MSG_SOLICITACAO_REVISAO_DRE,
        )
        transaction.on_commit(
            lambda: self.notificacao_service.notificar_solicitacao_revisao(
                solicitacao["id"], resultado["analise"], usuario
            )
        )
        return resultado

    def aprovar_pela_sme(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Aprova pela GME/SME uma solicitação da UE e a envia à vistoria.

        Args:
            solicitacao: Solicitação a ser aprovada.
            dados: Dados validados da análise.
            usuario: Usuário GME/SME responsável pela aprovação.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação da aprovação (`mensagem`).
        """
        return aprovar_pela_gme_sme(
            solicitacao, dados, usuario, self.sme_repository
        )

    def _registrar_analise_pela_dre(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
        mensagem: str,
    ) -> dict[str, Any]:
        """Registra a análise da DRE na solicitação.

        A análise da DRE só se aplica a solicitações de origem UE que
        aguardam essa análise, situação alcançada apenas pelo envio da UE.

        Args:
            solicitacao: Solicitação analisada.
            dados: Dados da análise e da nova situação da solicitação.
            usuario: Usuário responsável pela análise.
            mensagem: Mensagem de confirmação com o marcador `{codigo}`.

        Returns:
            Dicionário com os dados da análise registrada (`analise`) e a
            mensagem de confirmação (`mensagem`).

        Raises:
            ValidationError: Se a solicitação não estiver aguardando análise
                da DRE.
        """
        if (
            solicitacao["situacao"]
            != SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
        ):
            raise ValidationError(
                {"situacao": MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_DRE}
            )
        try:
            analise = self.dre_repository.registrar_analise(
                solicitacao, dados, usuario
            )
            return {
                "analise": analise,
                "mensagem": mensagem.format(codigo=solicitacao["codigo"]),
            }
        except (ValidationError, AnexoArquivoError):
            raise
        except Exception:
            logger.exception(
                "Falha ao registrar análise da solicitação "
                f"{solicitacao.get('codigo')}"
            )
            raise
