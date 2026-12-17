"""Modelo referentes aos usuarios do sistema."""

import uuid

from django.contrib.auth.models import AbstractUser
from django.core.validators import MinLengthValidator
from django.db import models

from apps.escola.models.diretoria_regional import DiretoriaRegional
from apps.escola.models.unidade_educacional import Unidadeeducacional
from apps.usuarios.constants import FUNCIONALIDADES_POR_PERFIL
from apps.usuarios.models.cargo_eol import CargoEOL
from apps.usuarios.models.historico_acesso_usuario import (
    HistoricoAcessoUsuario,
)


class Usuario(AbstractUser):
    """Modelo responsável por representar os usuários do sistema."""

    uuid = models.UUIDField(
        default=uuid.uuid4, editable=False, unique=True, null=True
    )
    nome = models.CharField("Nome", max_length=255)
    registro_funcional = models.CharField(
        max_length=7,
        blank=True,
        null=True,
        unique=True,
        validators=[MinLengthValidator(7)],
    )
    cpf = models.CharField(
        max_length=11,
        blank=True,
        null=True,
        unique=True,
        validators=[MinLengthValidator(11)],
    )
    cargo = models.ForeignKey(
        CargoEOL,
        on_delete=models.PROTECT,
        related_name="usuarios",
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = "Usuário"
        verbose_name_plural = "Usuários"

    def __str__(self) -> str:
        return self.nome

    @property
    def acesso_ativo(self) -> HistoricoAcessoUsuario | None:
        """Retorna o histórico de acesso ativo do usuário.

        Considera como ativo o histórico sem data de encerramento
        e que não tenha sido excluído logicamente.

        Returns:
            HistoricoAcessoUsuario | None: Histórico de acesso ativo
                ou None caso o usuário não possua acesso ativo.
        """
        return (
            self.historicos_acesso.select_related(
                "diretoria_regional",
                "unidade_educacional",
            )
            .filter(
                data_fim__isnull=True,
                deletado_em__isnull=True,
            )
            .first()
        )

    @property
    def perfil(self) -> str | None:
        """Retorna o perfil de acesso atual do usuário.

        Returns:
            str | None: Código do perfil de acesso ativo ou None
            caso o usuário não possua acesso ativo.

        """
        acesso = self.acesso_ativo
        return acesso.perfil if acesso else None

    @property
    def diretoria_regional(self) -> DiretoriaRegional | None:
        """Retorna a diretoria regional vinculada ao acesso ativo.

        Returns:
            DiretoriaRegional | None: Diretoria regional do usuário
                ou None caso não exista acesso ativo ou DRE vinculada.
        """
        acesso = self.acesso_ativo
        return acesso.diretoria_regional if acesso else None

    @property
    def unidade_educacional(self) -> Unidadeeducacional | None:
        """Retorna a unidade educacional vinculada ao acesso ativo.

        Returns:
            UnidadeEducacional | None: Unidade educacional do usuário
                ou None caso não exista acesso ativo ou unidade vinculada.
        """
        acesso = self.acesso_ativo
        return acesso.unidade_educacional if acesso else None

    @property
    def funcionalidades(self) -> list[str]:
        """Retorna as funcionalidades liberadas para o perfil do usuário.

        Usuários sem histórico de acesso ativo não têm, não têm
        nenhuma funcionalidade liberada.

        Returns:
            list[str]: Lista ordenada com os códigos das funcionalidades
                disponíveis para o perfil do usuário.
        """
        liberadas: frozenset[str] = FUNCIONALIDADES_POR_PERFIL.get(
            self.perfil or "", frozenset()
        )
        return sorted(str(funcionalidade) for funcionalidade in liberadas)

    def tem_acesso(self, funcionalidade: str) -> bool:
        """Indica se o perfil do usuário permite usar a funcionalidade.

        Args:
            funcionalidade (str): Código da funcionalidade que será verificada.

        Returns:
            bool: True se a funcionalidade estiver liberada para o usuário;
                False caso contrário.
        """
        return funcionalidade in self.funcionalidades
