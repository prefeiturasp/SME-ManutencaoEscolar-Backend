"""Serviços de Empresa."""

from typing import Any

from django.core.exceptions import ValidationError
from django.db import transaction
from sme_sidecar_sdk import get_logger

from apps.core.exceptions import AnexoArquivoError
from apps.empresa.constants import EmpresaErrorMessages
from apps.empresa.exceptions import (
    EmpresaCnpjDuplicadoError,
    EmpresaJaPossuiCNPJError,
    EmpresaPossuiLotesVinculadosError,
)
from apps.empresa.models import Empresa
from apps.empresa.repository.empresa_repository import (
    EmpresaRepository,
)
from apps.empresa.services.logo_service import LogoEmpresaService
from apps.empresa.services.responsavel_service import ResponsavelTecnicoService
from apps.lote.repository.lote_repository import LoteRepository
from apps.usuarios.models import Usuario

logger = get_logger(__name__)


class EmpresaService:
    """Orquestra as regras de negócio relacionadas a Empresa."""

    def __init__(
        self,
        empresa_repository: EmpresaRepository | None = None,
        responsavel_tecnico_service: ResponsavelTecnicoService | None = None,
        logo_service: LogoEmpresaService | None = None,
    ) -> None:
        """Inicializa o serviço com os repositórios informados ou os padrões.

        Args:
            empresa_repository: Repositório de empresas a ser utilizado.
                Quando não informado, uma instância padrão de
                `EmpresaRepository` é criada.
            responsavel_tecnico_service: Serviço de responsáveis técnicos
                a ser utilizado. Quando não informado, uma instância padrão
                de `ResponsavelTecnicoService` é criada.
            logo_service: Serviço da logo da empresa a ser utilizado.
                Quando não informado, uma instância padrão de
                `LogoEmpresaService` é criada.
        """
        self.empresa_repository = empresa_repository or EmpresaRepository()
        self.responsavel_tecnico_service = (
            responsavel_tecnico_service or ResponsavelTecnicoService()
        )
        self.logo_service = logo_service or LogoEmpresaService()

    def criar(
        self, dados: dict[str, Any], usuario: Usuario | None = None
    ) -> dict[str, Any]:
        """Cria uma empresa e retorna seus dados serializados.

        Registra o usuário logado como responsável pela criação.

        Args:
            dados: Dados da empresa a ser criada.
            usuario: Usuário logado responsável pela criação.

        Returns:
            Dados serializados da empresa criada.
        """
        try:
            self._validar_cnpj_duplicado(
                dados["cnpj"],
                titulo=EmpresaErrorMessages.CNPJ_JA_CADASTRADO_TITULO_CRIAR,
            )
            return self.criar_com_responsaveis(
                {**dados, "criado_por": usuario}
            )
        except (
            EmpresaJaPossuiCNPJError,
            EmpresaCnpjDuplicadoError,
            AnexoArquivoError,
            ValidationError,
        ):
            raise
        except Exception:
            logger.exception(
                "Falha inesperada ao criar empresa.",
                usuario_id=usuario.pk if usuario is not None else None,
            )
            raise

    def criar_com_responsaveis(self, dados: dict[str, Any]) -> dict[str, Any]:
        """Cria uma empresa e seus responsáveis técnicos em uma transação.

        Registra o usuário logado como responsável pela criação da empresa
        e de cada responsável técnico vinculado.

        Args:
            dados: Dados da empresa, incluindo a lista de responsáveis
                técnicos em "responsaveis_tecnicos" e, opcionalmente, a
                imagem da logo em "logo".

        Returns:
            Dados serializados da empresa criada, incluindo ``logo_url``.
        """
        responsaveis_dados = dados.pop("responsaveis_tecnicos")
        logo = dados.pop("logo", None)

        with transaction.atomic():
            empresa = self.empresa_repository.criar({**dados})
            empresa["logo_url"] = (
                self.logo_service.sincronizar(
                    empresa["id"], logo, dados["criado_por"]
                )
                if logo is not None
                else None
            )

            empresa["responsaveis_tecnicos"] = (
                self.responsavel_tecnico_service.bulk_criar(
                    [
                        {
                            **responsavel_dados,
                            "empresa_id": empresa["id"],
                            "criado_por": dados["criado_por"],
                        }
                        for responsavel_dados in responsaveis_dados
                    ]
                )
            )

        return empresa

    def atualizar(
        self,
        empresa: Empresa,
        dados: dict[str, Any],
        usuario: Usuario | None = None,
    ) -> dict[str, Any]:
        """Atualiza uma empresa existente e retorna seus dados serializados.

        Registra o usuário logado como responsável pela atualização. Quando
        ``dados`` contém a chave ``responsaveis_tecnicos``, a lista informada
        é sincronizada dentro de uma transação (upsert por ``uuid``:
        atualiza os existentes, cria os novos e remove os ausentes).

        Args:
            empresa: Instância da empresa a ser atualizada.
            dados: Dados a serem aplicados na atualização, podendo incluir
                a lista de responsáveis técnicos em ``responsaveis_tecnicos``.
            usuario: Usuário logado responsável pela atualização.

        Returns:
            Dados serializados da empresa atualizada.
        """
        try:
            dados = {**dados, "atualizado_por": usuario}
            responsaveis_dados = dados.pop("responsaveis_tecnicos", None)
            atualizar_logo = "logo" in dados
            logo = dados.pop("logo", None)

            if "cnpj" in dados:
                self._validar_cnpj_duplicado(
                    dados["cnpj"],
                    titulo=(
                        EmpresaErrorMessages.CNPJ_JA_CADASTRADO_TITULO_EDITAR
                    ),
                    empresa_ignorada=empresa,
                )

            with transaction.atomic():
                empresa_atualizada = self.empresa_repository.atualizar(
                    empresa, dados
                )
                empresa_atualizada["logo_url"] = (
                    self.logo_service.sincronizar(
                        empresa_atualizada["id"], logo, usuario
                    )
                    if atualizar_logo
                    else self.logo_service.obter_url(empresa_atualizada["id"])
                )
                empresa_atualizada["responsaveis_tecnicos"] = (
                    self.responsavel_tecnico_service.sincronizar(
                        empresa_id=empresa_atualizada["id"],
                        dados_lista=responsaveis_dados,
                        usuario=usuario,
                    )
                )

            return empresa_atualizada
        except (
            EmpresaJaPossuiCNPJError,
            EmpresaCnpjDuplicadoError,
            AnexoArquivoError,
            ValidationError,
        ):
            raise
        except Exception:
            logger.exception(
                f"Falha inesperada ao atualizar empresa {empresa.uuid}.",
            )
            raise

    @transaction.atomic
    def deletar(
        self,
        empresa: Empresa,
        usuario: Usuario | None = None,
    ) -> None:
        """Exclui logicamente uma empresa sem lotes vinculados.

        Args:
            empresa: Empresa a ser excluída.
            usuario: Usuário responsável pela exclusão.

        Raises:
            EmpresaPossuiLotesVinculadosError: Se a empresa possuir lotes
                não excluídos vinculados.
        """
        try:
            codigos = LoteRepository().codigos_lotes_vinculados_a_empresa(
                empresa
            )
            if codigos:
                if len(codigos) == 1:
                    exc = EmpresaErrorMessages.EMPRESA_VINCULADA_A_LOTE
                    detail: dict[str, str | list[str]] = {
                        "message": (
                            exc.format(
                                cnpj=empresa.cnpj,
                                codigo=codigos[0],
                            )
                        ),
                    }
                else:
                    exc = EmpresaErrorMessages.EMPRESA_VINCULADA_A_VARIOS_LOTES
                    mensagem = exc.format(
                        cnpj=empresa.cnpj,
                    )
                    detail = {
                        "message": mensagem,
                        "vinculados": codigos,
                    }

                raise EmpresaPossuiLotesVinculadosError(
                    title=EmpresaErrorMessages.EMPRESA_VINCULADA_A_LOTE_TITULO,
                    detail=detail,
                )

            responsaveis = list(empresa.responsaveis_tecnicos.all())
            self.responsavel_tecnico_service.remover(responsaveis, usuario)
            self.empresa_repository.deletar(empresa, usuario)
        except EmpresaPossuiLotesVinculadosError:
            raise
        except Exception:
            logger.exception(
                f"Falha inesperada ao excluir empresa {empresa.uuid}."
            )
            raise

    def _validar_cnpj_duplicado(
        self,
        cnpj: str,
        *,
        titulo: str,
        empresa_ignorada: Empresa | None = None,
    ) -> None:
        """Valida se outra empresa já utiliza o CNPJ informado.

        Args:
            cnpj: CNPJ a ser validado.
            titulo: Título exibido quando o CNPJ estiver duplicado.
            empresa_ignorada: Empresa desconsiderada consulta durante a edição.

        Raises:
            EmpresaJaPossuiCNPJError: Se outra empresa utilizar o CNPJ.
        """
        if self.empresa_repository.existe_cnpj_duplicado(
            cnpj,
            empresa_ignorada=empresa_ignorada,
        ):
            raise EmpresaJaPossuiCNPJError(
                title=titulo,
                detail=EmpresaErrorMessages.CNPJ_JA_CADASTRADO_MENSAGEM.format(
                    cnpj=cnpj
                ),
            )
