"""Permissões de acesso por perfil do app usuarios."""

from typing import Any

from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.usuarios.constants import Funcionalidade, PerfilAcesso


class PermissaoFuncionalidade(BasePermission):
    """Libera o acesso conforme a funcionalidade permitida ao perfil.

    As subclasses definem a ``funcionalidade`` exigida. Usuários não
    autenticados, sem histórico de acesso ou com perfil sem acesso recebem
    ``403``.
    """

    funcionalidade: str = ""
    message = "Você não tem permissão para acessar este recurso."

    def has_permission(self, request: Request, view: Any) -> bool:
        """Verifica se o usuário autenticado pode usar a funcionalidade."""
        usuario = request.user
        return bool(
            usuario
            and usuario.is_authenticated
            and usuario.tem_acesso(self.funcionalidade)
        )


class PermissaoCadastros(PermissaoFuncionalidade):
    """Libera o acesso aos cadastros (apenas perfil GME/SME)."""

    funcionalidade = Funcionalidade.CADASTROS


class PermissaoSolicitacoes(PermissaoFuncionalidade):
    """Libera acesso às solicitações conforme a funcionalidade do perfil."""

    funcionalidade = Funcionalidade.SOLICITACAO_MANUTENCAO


class PermissaoPerfilUE(BasePermission):
    """Libera o acesso exclusivamente a usuários do perfil UE."""

    message = "Acesso permitido somente para usuários do perfil UE."

    def has_permission(self, request: Request, view: Any) -> bool:
        """Verifica se o usuário autenticado pertence ao perfil UE."""
        usuario = request.user

        return bool(
            usuario
            and usuario.is_authenticated
            and usuario.perfil == PerfilAcesso.UE
        )


class PermissaoPerfilDRE(BasePermission):
    """Libera o acesso exclusivamente a usuários do perfil DRE."""

    message = "Acesso permitido somente para usuários do perfil DRE."

    def has_permission(self, request: Request, view: Any) -> bool:
        """Verifica se o usuário autenticado pertence ao perfil DRE."""
        usuario = request.user

        return bool(
            usuario
            and usuario.is_authenticated
            and usuario.perfil == PerfilAcesso.DRE
        )


class PermissaoPerfilSME(BasePermission):
    """Libera o acesso exclusivamente a usuários do perfil GME/SME."""

    message = "Acesso permitido somente para usuários do perfil GME/SME."

    def has_permission(self, request: Request, view: Any) -> bool:
        """Verifica se o usuário autenticado pertence ao perfil GME/SME."""
        usuario = request.user

        return bool(
            usuario
            and usuario.is_authenticated
            and usuario.perfil == PerfilAcesso.SME
        )
