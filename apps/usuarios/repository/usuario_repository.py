"""Repositorio do app usuarios."""

from typing import Any, cast

from django.core.exceptions import ObjectDoesNotExist
from django.db import transaction
from sme_sidecar_sdk import get_logger

from apps.escola.repository.diretoria_regional_repository import (
    DiretoriaRegionalRepository,
)
from apps.usuarios.constants import REGEX_EMAIL_VAZIO, PerfilAcesso
from apps.usuarios.exceptions import (
    UsuarioNaoEncontradoError,
)
from apps.usuarios.models import HistoricoAcessoUsuario, Usuario

logger = get_logger(__name__)


class UsuarioRepository:
    """Repository responsável pela persistência de usuários."""

    @classmethod
    @transaction.atomic
    def atualizar_ou_criar(
        cls,
        dados_usuario: dict[str, Any],
    ) -> dict[str, Any]:
        """Atualiza ou cria um usuário utilizando RF ou CPF."""
        filtros: dict[str, Any] = {}
        nome = dados_usuario["nome"]
        email = dados_usuario["email"]
        registro_funcional = dados_usuario["codigo_rf"]
        cpf = dados_usuario["cpf"]
        username = registro_funcional or cpf
        if username is None:
            logger.error(
                "Não foi possível sincronizar o usuário: RF e CPF ausentes."
            )
            raise ValueError("É necessário fornecer registro_funcional ou cpf")

        if registro_funcional and len(registro_funcional) == 7:
            filtros["registro_funcional"] = registro_funcional
        else:
            filtros["cpf"] = registro_funcional or cpf

        try:
            usuario, criado = Usuario.objects.get_or_create(
                defaults={
                    "nome": nome,
                    "email": email,
                    "username": username,
                },
                **filtros,
            )

            if not criado:
                usuario.nome = nome
                usuario.email = email

                usuario.save(
                    update_fields=[
                        "nome",
                        "email",
                    ]
                )

            return cls._retorna_usuario_em_dicionario(usuario)
        except Exception:
            logger.exception(
                "Erro ao criar ou atualizar usuário durante a sincronização."
            )
            raise

    @staticmethod
    def usuario_existe_por_id(usuario_id: int) -> bool:
        """Verifica se existe um usuário ativo com o identificador informado.

        Args:
            usuario_id (int): Identificador único do usuário.

        Returns:
            bool: ``True`` se existir um usuário ativo com o identificador
            informado; caso contrário, ``False``.
        """
        return Usuario.objects.filter(
            id=usuario_id,
            is_active=True,
        ).exists()

    @staticmethod
    def retorna_username_usuario(usuario_id: int) -> dict[str, str]:
        """Retorna o username de um usuário ativo.

        Args:
            usuario_id (int): Identificador único do usuário.

        Returns:
            dict[str, str]: Dicionário contendo o username do usuário.

        Raises:
            UsuarioNaoEncontradoError: Se não existir um usuário ativo com o
                identificador informado.
        """
        username = (
            Usuario.objects.filter(
                id=usuario_id,
                is_active=True,
            )
            .values_list("username", flat=True)
            .first()
        )

        if username is None:
            raise UsuarioNaoEncontradoError(
                title="Usuário não encontrado.",
                detail="Não foi encontrado um usuário ativo com o "
                "identificador informado.",
            )

        return {"username": username}

    @classmethod
    def _consulta_por_username(cls, username: str) -> Usuario:
        """Recupera um usuário pelo username.

        Args:
            username (str): Username do usuário (RF ou CPF).

        Raises:
            ObjectDoesNotExist: Caso não exista um usuário com o username
                informado.

        Returns:
            Usuario: Instância do usuário encontrado.
        """
        try:
            return Usuario.objects.get(username=username)
        except ObjectDoesNotExist:
            raise ObjectDoesNotExist from None

    @classmethod
    def busca_usuario_por_username(cls, username: str) -> dict:
        """Busca um usuário pelo nome de usuário.

        Recupera um usuário a partir do campo ``username`` e e retorna seus
        dados em formato de dicionário.

        Args:
            username (str): Username de usuário (RF ou CPF) utilizado para
                localizar.
        Raises:
            ObjectDoesNotExist: Caso não exista um usuário com o ``username``
            informado.

        Returns:
            dict: Dados do usuário e suas informações de perfil de acesso.
        """
        usuario = cls._consulta_por_username(username)
        return cls._retorna_usuario_em_dicionario(usuario)

    @staticmethod
    def _retorna_usuario_em_dicionario(usuario: Usuario) -> dict:
        """Transforma um objeto ``Usuario`` para um dicionário.

        Args:
            usuario (Usuario): Instância do usuário a ser convertida.

        Returns:
            dict: Dicionário contendo os seguintes dados:

            - ``id``: Identificador do usuário.
            - ``uuid``: UUID do usuário.
            - ``nome``: Nome completo.
            - ``email``: Endereço de e-mail.
            - ``registro_funcional``: Registro funcional.
            - ``cpf``: CPF do usuário.
            - ``username``: Nome de usuário.
            - ``perfil_acesso``: Informações do cargo e perfil de acesso.
            - ``funcionalidades``: Funcionalidades liberadas ao perfil.
        """
        perfil_codigo = usuario.perfil
        perfil = {}
        if usuario.cargo or perfil_codigo is not None:
            cargo = usuario.cargo.nome if usuario.cargo else None
            perfil = {
                "cargo": cargo,
                "perfil": {
                    "codigo": perfil_codigo,
                    "descricao": (
                        PerfilAcesso(perfil_codigo).label
                        if perfil_codigo is not None
                        else None
                    ),
                },
            }
        return {
            "id": usuario.id,
            "uuid": usuario.uuid,
            "nome": usuario.nome,
            "email": usuario.email,
            "registro_funcional": usuario.registro_funcional,
            "cpf": usuario.cpf,
            "username": usuario.username,
            "perfil_acesso": perfil,
            "funcionalidades": usuario.funcionalidades,
        }

    @classmethod
    def atualizar_senha_usuario(cls, username: str, senha: str) -> None:
        """Invalida o token de recuperação de senha do usuário.

        Atualiza a senha do usuário utilizando o mecanismo de hash do Django.
        A alteração do campo `password` faz com que tokens de recuperação
        previamente gerados pelo `PasswordResetTokenGenerator` deixem de ser
        válidos.

        Args:
            username (str): Nome de usuário utilizado para localizar o usuário.
            senha (str): Nova senha que será definida para o usuário.
        """
        try:
            usuario = cls._consulta_por_username(username)
            usuario.set_password(senha)
            usuario.save(update_fields=["password"])
        except ObjectDoesNotExist:
            raise
        except Exception:
            logger.exception("Erro ao atualizar a senha do usuário.")
            raise

    @classmethod
    def obter_diretoria_regional(cls, username: str) -> dict[str, Any] | None:
        """Retorna os dados da diretoria regional vinculada ao usuário.

        Args:
            username: Registro funcional ou CPF do usuário.

        Returns:
            Dados da diretoria regional ou ``None`` quando não possui vínculo.
        """
        acesso = cls.obter_acesso_ativo(username)

        if acesso is None or acesso.diretoria_regional is None:
            return None

        return DiretoriaRegionalRepository.serializar(
            acesso.diretoria_regional
        )

    @staticmethod
    def listar_gestores_dre(
        diretoria_regional_id: int,
    ) -> list[dict[str, Any]]:
        """Lista os usuários DRE ativos com e-mail de uma diretoria regional.

        Args:
            diretoria_regional_id: ID da diretoria regional.

        Returns:
            Lista com ``nome``, ``email`` e ``registro_funcional`` dos
            usuários com perfil DRE vinculados à diretoria regional.
        """
        gestores = (
            Usuario.objects.filter(
                is_active=True,
                historicos_acesso__perfil=PerfilAcesso.DRE,
                historicos_acesso__diretoria_regional_id=diretoria_regional_id,
                historicos_acesso__data_fim__isnull=True,
                historicos_acesso__deletado_em__isnull=True,
            )
            .exclude(email__regex=REGEX_EMAIL_VAZIO)
            .values("nome", "email", "registro_funcional")
        )
        return cast(list[dict[str, Any]], list(gestores))

    @staticmethod
    def listar_ids_usuarios_dre(diretoria_regional_id: int) -> list[int]:
        """Lista os IDs dos usuários DRE ativos de uma diretoria regional.

        Diferente de ``listar_gestores_dre``, não exige e-mail cadastrado.

        Args:
            diretoria_regional_id: ID da diretoria regional.

        Returns:
            IDs dos usuários com perfil DRE vinculados à diretoria.
        """
        return list(
            Usuario.objects.filter(
                is_active=True,
                historicos_acesso__perfil=PerfilAcesso.DRE,
                historicos_acesso__diretoria_regional_id=diretoria_regional_id,
                historicos_acesso__data_fim__isnull=True,
                historicos_acesso__deletado_em__isnull=True,
            ).values_list("id", flat=True)
        )

    @staticmethod
    def listar_ids_usuarios_gme_sme() -> list[int]:
        """Lista os IDs dos usuários GME/SME ativos.

        Diferente de ``listar_usuarios_gme_sme``, não exige e-mail cadastrado.

        Returns:
            IDs dos usuários ativos com perfil GME/SME.
        """
        return list(
            Usuario.objects.filter(
                is_active=True,
                historicos_acesso__perfil=PerfilAcesso.SME,
                historicos_acesso__data_fim__isnull=True,
                historicos_acesso__deletado_em__isnull=True,
            )
            .distinct()
            .values_list("id", flat=True)
        )

    @staticmethod
    def listar_usuarios_gme_sme() -> list[dict[str, Any]]:
        """Lista os usuários GME/SME ativos com e-mail cadastrado.

        Returns:
            Lista com ``nome``, ``email`` e ``registro_funcional`` dos
            usuários com perfil GME/SME, ordenada por nome.
        """
        usuarios = (
            Usuario.objects.filter(
                is_active=True,
                historicos_acesso__perfil=PerfilAcesso.SME,
                historicos_acesso__data_fim__isnull=True,
                historicos_acesso__deletado_em__isnull=True,
            )
            .exclude(email__regex=REGEX_EMAIL_VAZIO)
            .order_by("nome")
            .values("nome", "email", "registro_funcional")
            .distinct()
        )
        return cast(list[dict[str, Any]], list(usuarios))

    @staticmethod
    def listar_ids_usuarios_ue(unidade_educacional_id: int) -> list[int]:
        """Lista os IDs dos usuários UE ativos de uma unidade educacional.

        Diferente de ``listar_usuarios_ue``, não exige e-mail cadastrado. O
        vínculo com a unidade é obtido pelos históricos ativos dos
        responsáveis, cujo registro funcional corresponde ao ``username``.

        Args:
            unidade_educacional_id: ID da unidade educacional.

        Returns:
            IDs dos usuários com perfil UE vinculados à unidade.
        """
        return list(
            Usuario.objects.filter(
                is_active=True,
                historicos_acesso__perfil=PerfilAcesso.UE,
                historicos_acesso__unidade_educacional_id=(
                    unidade_educacional_id
                ),
                historicos_acesso__data_fim__isnull=True,
                historicos_acesso__deletado_em__isnull=True,
            )
            .distinct()
            .values_list("id", flat=True)
        )

    @staticmethod
    def listar_usuarios_ue(
        unidade_educacional_id: int,
    ) -> list[dict[str, Any]]:
        """Lista os usuários UE ativos com e-mail de uma unidade educacional.

        O vínculo com a unidade é obtido pelos históricos ativos dos
        responsáveis, cujo registro funcional corresponde ao ``username``
        do usuário.

        Args:
            unidade_educacional_id: ID da unidade educacional.

        Returns:
            Lista com ``nome``, ``email`` e ``username`` dos usuários com
            perfil UE vinculados à unidade educacional.
        """
        usuarios = (
            Usuario.objects.filter(
                is_active=True,
                historicos_acesso__perfil=PerfilAcesso.UE,
                historicos_acesso__unidade_educacional_id=(
                    unidade_educacional_id
                ),
                historicos_acesso__data_fim__isnull=True,
                historicos_acesso__deletado_em__isnull=True,
            )
            .exclude(email__regex=REGEX_EMAIL_VAZIO)
            .order_by("nome")
            .values("nome", "email", "username")
            .distinct()
        )
        return cast(list[dict[str, Any]], list(usuarios))

    @staticmethod
    def obter_acesso_ativo(username: str) -> HistoricoAcessoUsuario | None:
        """Retorna o histórico de acesso ativo do usuário."""
        return (
            HistoricoAcessoUsuario.objects.filter(
                usuario__username=username,
                data_fim__isnull=True,
                deletado_em__isnull=True,
            )
            .select_related(
                "unidade_educacional__diretoria_regional",
                "diretoria_regional__dados",
            )
            .first()
        )
