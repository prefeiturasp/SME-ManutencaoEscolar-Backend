"""Serviços gerais do domínio de solicitações de manutenção."""

from collections.abc import Callable, Sequence
from typing import Any

from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone
from sme_sidecar_sdk import get_logger

from apps.core.services.anexo_service import AnexoService
from apps.solicitacao_manutencao.constants import (
    MSG_SOLICITACAO_APROVADA_GME_SME,
    MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME,
    MSG_SOLICITACAO_REPROVADA_GME_SME,
    MSG_SOLICITACAO_REVISAO_GME_SME,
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
    SolicitacaoManutencaoBaseRepository,
)
from apps.solicitacao_manutencao.repositories.ue_repository import (
    SolicitacaoManutencaoUeRepository,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import Usuario

logger = get_logger(__name__)


def validar_situacao_editavel(
    solicitacao: dict[str, Any],
    situacoes_editaveis: Sequence[SituacaoSolicitacao],
) -> None:
    """Garante que a solicitação esteja em uma situação que permite edição.

    Args:
        solicitacao: Solicitação a ser validada.
        situacoes_editaveis: Situações em que a edição é permitida.

    Raises:
        ValidationError: Se a situação atual não permitir edição.
    """
    if solicitacao["situacao"] not in situacoes_editaveis:
        descricao = " ou ".join(
            situacao.label for situacao in situacoes_editaveis
        )
        raise ValidationError(
            {
                "situacao": (
                    "A solicitação só pode ser editada nessa situação. "
                    f"Precisa estar com a situação: {descricao}."
                )
            }
        )


def registrar_envio(
    dados: dict[str, Any], situacao: SituacaoSolicitacao
) -> dict[str, Any]:
    """Aplica a situação de destino e a data de envio aos dados.

    Args:
        dados: Dados da solicitação.
        situacao: Situação para a qual a solicitação será enviada.

    Returns:
        Novos dados com situação e data de envio preenchidas.
    """
    return {**dados, "situacao": situacao, "data_envio": timezone.now()}


def _registrar_analise_gme_sme(
    solicitacao: dict[str, Any],
    dados: dict[str, Any],
    usuario: Usuario,
    registrar: Callable[
        [dict[str, Any], dict[str, Any], Usuario], dict[str, Any]
    ],
    mensagem: str,
) -> dict[str, Any]:
    """Valida e registra a análise da GME/SME de uma solicitação.

    Args:
        solicitacao: Solicitação analisada.
        dados: Dados validados da análise.
        usuario: Usuário GME/SME responsável pela análise.
        registrar: Método do repositório que registra a análise.
        mensagem: Mensagem de confirmação com o marcador `{codigo}`.

    Returns:
        Dicionário com os dados da análise registrada (`analise`) e a
        mensagem de confirmação (`mensagem`).

    Raises:
        ValidationError: Se a solicitação não estiver aguardando análise
            da GME/SME.
    """
    if (
        solicitacao["situacao"]
        != SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    ):
        raise ValidationError(
            {"situacao": MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME}
        )
    try:
        analise = registrar(solicitacao, dados, usuario)
    except Exception:
        logger.exception(
            "Falha ao registrar a análise da GME/SME da solicitação "
            f"{solicitacao.get('codigo')} pelo usuário {usuario.uuid}."
        )
        raise
    return {
        "analise": analise,
        "mensagem": mensagem.format(codigo=solicitacao["codigo"]),
    }


def aprovar_pela_gme_sme(
    solicitacao: dict[str, Any],
    dados: dict[str, Any],
    usuario: Usuario,
    sme_repository: SolicitacaoManutencaoSmeRepository,
) -> dict[str, Any]:
    """Aprova uma solicitação pela GME/SME e a envia para a vistoria.

    Args:
        solicitacao: Solicitação a ser aprovada.
        dados: Dados validados da análise.
        usuario: Usuário GME/SME responsável pela aprovação.
        sme_repository: Repositório que registra a aprovação da GME/SME.

    Returns:
        Dicionário com os dados da análise registrada (`analise`) e a
        mensagem de confirmação da aprovação (`mensagem`).

    Raises:
        ValidationError: Se a solicitação não estiver aguardando análise
            da GME/SME.
    """
    return _registrar_analise_gme_sme(
        solicitacao,
        dados,
        usuario,
        sme_repository.registrar_aprovacao,
        MSG_SOLICITACAO_APROVADA_GME_SME,
    )


def reprovar_pela_gme_sme(
    solicitacao: dict[str, Any],
    dados: dict[str, Any],
    usuario: Usuario,
    sme_repository: SolicitacaoManutencaoSmeRepository,
) -> dict[str, Any]:
    """Reprova uma solicitação pela GME/SME.

    Args:
        solicitacao: Solicitação a ser reprovada.
        dados: Dados validados da análise.
        usuario: Usuário GME/SME responsável pela reprovação.
        sme_repository: Repositório que registra a reprovação da GME/SME.

    Returns:
        Dicionário com os dados da análise registrada (`analise`) e a
        mensagem de confirmação da reprovação (`mensagem`).

    Raises:
        ValidationError: Se a solicitação não estiver aguardando análise
            da GME/SME.
    """
    return _registrar_analise_gme_sme(
        solicitacao,
        dados,
        usuario,
        sme_repository.registrar_reprovacao,
        MSG_SOLICITACAO_REPROVADA_GME_SME,
    )


def solicitar_revisao_pela_gme_sme(
    solicitacao: dict[str, Any],
    dados: dict[str, Any],
    usuario: Usuario,
    sme_repository: SolicitacaoManutencaoSmeRepository,
) -> dict[str, Any]:
    """Solicita revisão de uma solicitação pela GME/SME.

    Args:
        solicitacao: Solicitação analisada.
        dados: Dados validados da análise.
        usuario: Usuário GME/SME responsável.
        sme_repository: Repositório que registra a revisão.

    Returns:
        Dados da análise e a mensagem de confirmação.
    """
    return _registrar_analise_gme_sme(
        solicitacao,
        dados,
        usuario,
        sme_repository.registrar_revisao,
        MSG_SOLICITACAO_REVISAO_GME_SME,
    )


class SolicitacaoManutencaoBaseService:
    """Operações de criação comuns aos serviços de solicitações por perfil."""

    def __init__(
        self,
        repository: SolicitacaoManutencaoBaseRepository | None = None,
        servico_repository: ServicoManutencaoBaseRepository | None = None,
        arquivo_repository: (
            ArquivoServicoManutencaoBaseRepository | None
        ) = None,
        anexo_service: AnexoService | None = None,
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            repository: Repositório de solicitações de manutenção.
            servico_repository: Repositório de serviços de manutenção.
            arquivo_repository: Repositório de arquivos de serviços
                de manutenção.
            anexo_service: Serviço de anexos para validação e preparação
                de arquivos.
        """
        self.repository = repository or SolicitacaoManutencaoBaseRepository()
        self.servico_repository = (
            servico_repository or ServicoManutencaoBaseRepository()
        )
        self.arquivo_repository = (
            arquivo_repository or ArquivoServicoManutencaoBaseRepository()
        )
        self.anexo_service = anexo_service or AnexoService()

    def gerar_codigo(self) -> str:
        """Gera o próximo código numérico com sete dígitos.

        Returns:
            Próximo código sequencial preenchido com zeros à esquerda.
        """
        ultimo_codigo = self.repository.obter_ultimo_codigo().get("codigo")
        proximo_codigo = int(ultimo_codigo or 0) + 1
        return f"{proximo_codigo:07d}"

    def _criar_solicitacao_com_servicos(
        self,
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Gera o código e cria a solicitação com seus serviços e arquivos.

        Args:
            dados: Dados validados da solicitação, já com situação e
                solicitante definidos, incluindo a lista ``servicos``.
            usuario: Usuário responsável pelo cadastro.

        Returns:
            Dados da solicitação criada com seus serviços associados.
        """
        dados_servicos = dados.pop("servicos")
        dados["codigo"] = self.gerar_codigo()
        solicitacao = self.repository.criar(dados=dados, usuario=usuario)
        solicitacao["servicos"] = self._criar_servicos(
            solicitacao, dados_servicos, usuario
        )
        return solicitacao

    def _criar_servicos(
        self,
        solicitacao: dict[str, Any],
        dados: list[dict[str, Any]],
        usuario: Usuario,
    ) -> list[dict[str, Any]]:
        """Cria serviços de manutenção com seus respectivos arquivos.

        Args:
            solicitacao: Solicitação à qual os serviços pertencem.
            dados: Lista de dados validados dos serviços e de seus arquivos.
            usuario: Usuário responsável pelo cadastro.

        Returns:
            Lista de dados dos serviços criados com seus arquivos associados.
        """
        servicos = []
        for dados_servico in dados:
            dados_arquivos = dados_servico.pop("arquivos", [])
            servico = self.servico_repository.criar(
                dados=dados_servico,
                solicitacao_id=solicitacao["id"],
                usuario=usuario,
            )
            servico["arquivos"] = self._criar_arquivos(
                servico, dados_arquivos, usuario
            )
            servicos.append(servico)
        return servicos

    def _criar_arquivos(
        self,
        servico: dict[str, Any],
        dados: list[dict[str, Any]],
        usuario: Usuario,
    ) -> list[dict[str, Any]]:
        """Cria e associa arquivos a um serviço de manutenção.

        Args:
            servico: Dados do serviço ao qual os arquivos serão associados.
            dados: Dados validados dos arquivos que serão criados.
            usuario: Usuário responsável pela criação dos arquivos.

        Returns:
            Dados dos arquivos criados e associados ao serviço.
        """
        arquivos = []
        for dados_arquivo in dados:
            dados_anexo = self.anexo_service.validar_e_preparar_anexo(
                arquivo=dados_arquivo["arquivo"],
                id_usuario=usuario.id,
            )
            dados_anexo.pop("usuario_id", None)
            arquivo = self.arquivo_repository.criar(
                dados=dados_anexo,
                servico_id=servico["id"],
                usuario=usuario,
            )
            arquivos.append(arquivo)
        return arquivos

    def _sincronizar_servicos(
        self,
        solicitacao_id: int,
        dados_servicos: list[dict[str, Any]],
        usuario: Usuario,
    ) -> list[dict[str, Any]]:
        """Atualiza serviços existentes, cria novos e remove os não informados.

        Args:
            solicitacao_id: Identificador da solicitação.
            dados_servicos: Serviços enviados na atualização.
            usuario: Usuário responsável pela atualização.

        Returns:
            Serviços sincronizados na ordem recebida.
        """
        servicos_existentes = (
            self.servico_repository.listar_servicos_por_solicitacao(
                solicitacao_id
            )
        )
        existentes_uuids = {
            str(servico["uuid"]): servico for servico in servicos_existentes
        }

        uuids_informados = {
            str(dados["uuid"]) for dados in dados_servicos if dados.get("uuid")
        }

        if uuids_informados - existentes_uuids.keys():
            raise ValidationError(
                {"servicos": "Serviço não encontrado na solicitação."}
            )

        # Remove serviços não informados
        for servico_existente in servicos_existentes:
            if str(servico_existente["uuid"]) not in uuids_informados:
                self.servico_repository.remover(
                    servico_existente["id"], usuario
                )

        servicos_sincronizados = []
        for dados_servico in dados_servicos:
            dados_arquivos = dados_servico.pop("arquivos", [])
            uuid_servico = dados_servico.pop("uuid", None)
            if uuid_servico:
                servico_atual = existentes_uuids[str(uuid_servico)]
                servico = self.servico_repository.atualizar(
                    servico_atual, dados_servico
                )
            else:
                servico = self.servico_repository.criar(
                    dados_servico, solicitacao_id, usuario
                )
            servico["arquivos"] = self._sincronizar_arquivos(
                servico["id"], dados_arquivos, usuario
            )
            servicos_sincronizados.append(servico)
        return servicos_sincronizados

    def _sincronizar_arquivos(
        self,
        servico_id: int,
        dados: list[dict[str, Any]],
        usuario: Usuario,
    ) -> list[dict[str, Any]]:
        """Mantém anexos informados e cria anexos novos.

        Args:
            servico_id: Identificador do serviço.
            dados: Anexos enviados na atualização.
            usuario: Usuário responsável.

        Returns:
            Anexos mantidos ou criados.
        """
        existentes = self.arquivo_repository.listar_anexos_por_servico(
            servico_id
        )
        uuids_existentes = {
            str(arquivo["uuid"]): arquivo for arquivo in existentes
        }
        uuids_informados = {
            str(arquivo["uuid"]) for arquivo in dados if arquivo.get("uuid")
        }
        if uuids_informados - uuids_existentes.keys():
            raise ValidationError(
                {"arquivos": "Arquivo não encontrado no serviço."}
            )

        # remove se não estiver na lista de informados
        self.arquivo_repository.excluir_nao_preservados(
            servico_id=servico_id,
            uuids_preservados=uuids_informados,
        )

        arquivos_preservados = [
            arquivo
            for arquivo in existentes
            if str(arquivo["uuid"]) in uuids_informados
        ]

        # Cria novos registros se não houver uuid
        for dados_arquivo in dados:
            uuid_arquivo = dados_arquivo.get("uuid")
            if uuid_arquivo is None:
                arquivo = dados_arquivo["arquivo"]
                dados_anexo = self.anexo_service.validar_e_preparar_anexo(
                    arquivo=arquivo,
                    id_usuario=usuario.id if usuario is not None else None,
                )
                dados_anexo.pop("usuario_id", None)

                documento = self.arquivo_repository.criar(
                    dados=dados_anexo,
                    servico_id=servico_id,
                    usuario=usuario,
                )

                arquivos_preservados.append(documento)
        return arquivos_preservados


class SolicitacaoManutencaoService:
    """Orquestra as operações gerais de solicitações de manutenção."""

    def __init__(
        self,
        repository: SolicitacaoManutencaoUeRepository | None = None,
        dre_repository: SolicitacaoManutencaoDreRepository | None = None,
        sme_repository: SolicitacaoManutencaoSmeRepository | None = None,
    ) -> None:
        """Inicializa o serviço com os repositórios de solicitações.

        Args:
            repository: Repositório de solicitações de manutenção da UE.
            dre_repository: Repositório de solicitações de manutenção da DRE.
            sme_repository: Repositório de solicitações de manutenção da
                GME/SME.
        """
        self.repository = repository or SolicitacaoManutencaoUeRepository()
        self.dre_repository = (
            dre_repository or SolicitacaoManutencaoDreRepository()
        )
        self.sme_repository = (
            sme_repository or SolicitacaoManutencaoSmeRepository()
        )

    def _repository_por_usuario(
        self, usuario: Usuario | None
    ) -> SolicitacaoManutencaoBaseRepository:
        """Seleciona o repositório conforme o perfil do usuário.

        Args:
            usuario: Usuário autenticado.

        Returns:
            Repositório da DRE para perfil DRE, o da GME/SME para perfil
            SME; caso contrário, o da UE.
        """
        perfil = usuario.perfil if usuario is not None else None
        if perfil == PerfilAcesso.DRE:
            return self.dre_repository
        if perfil == PerfilAcesso.SME:
            return self.sme_repository
        return self.repository

    def listar_por_usuario(
        self, usuario: Usuario | None
    ) -> QuerySet[Any, dict[str, Any]]:
        """Lista solicitações visíveis ao usuário.

        Args:
            usuario: Usuário para o qual as solicitações serão listadas.
        Returns:
            Queryset de dicionários com dados resumidos.
        """
        return self._repository_por_usuario(usuario).listar_por_usuario(
            usuario
        )

    def listar_historico_situacoes(
        self, usuario: Usuario | None, uuid: str
    ) -> QuerySet[Any, dict[str, Any]] | None:
        """Lista o histórico de situações de uma solicitação visível.

        Args:
            usuario: Usuário que consulta o histórico.
            uuid: UUID da solicitação.

        Returns:
            Queryset de dicionários com o histórico, do mais recente ao mais
            antigo, ou ``None`` se a solicitação não estiver visível.
        """
        solicitacao = self._repository_por_usuario(
            usuario
        ).get_detalhes_solicitacao(usuario, uuid)
        if solicitacao is None:
            return None
        return self.repository.listar_historico_situacoes(solicitacao["id"])

    def get_detalhes_solicitacao(
        self, usuario: Usuario | None, uuid: str
    ) -> dict[str, Any] | None:
        """Retorna os detalhes de uma solicitação visível ao usuário.

        Os dados retornados são definidos pelo repositório do perfil do
        usuário.

        Args:
            usuario: Usuário responsável pela solicitação.
            uuid: UUID da solicitação.

        Returns:
            Dicionário com os detalhes ou ``None`` se não for encontrada.
        """
        try:
            return self._repository_por_usuario(
                usuario
            ).get_detalhes_solicitacao(usuario, uuid)
        except Exception:
            logger.exception(
                f"Falha ao consultar os detalhes da solicitação {uuid} "
                "para o usuário "
                f"{usuario.uuid if usuario else 'não identificado'}."
            )
            raise
