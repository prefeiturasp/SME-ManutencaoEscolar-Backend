"""Fixtures para notificações."""

from collections.abc import Callable

import pytest
from rest_framework.test import APIClient

from apps.escola.models import DiretoriaRegional
from apps.notificacao.constants import CategoriaNotificacao, TipoNotificacao
from apps.notificacao.models import Notificacao
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import CargoEOL, Usuario
from apps.usuarios.models.historico_acesso_usuario import (
    HistoricoAcessoUsuario,
)


@pytest.fixture
def outra_dre() -> DiretoriaRegional:
    """Cria uma segunda diretoria regional."""
    return DiretoriaRegional.objects.create(
        codigo="DRE-OUTRA", nome="DRE OUTRA", abreviacao="DO"
    )


@pytest.fixture
def usuario_dre(diretoria_regional_centro: DiretoriaRegional) -> Usuario:
    """Cria um usuário DRE da diretoria regional de teste."""
    cargo = CargoEOL.objects.create(
        codigo="7001",
        nome="Gestor DRE",
        perfil=PerfilAcesso.DRE,
    )

    usuario = Usuario.objects.create(
        username="7654321",
        registro_funcional="7654321",
        nome="Ana Gestora",
        cargo=cargo,
    )

    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=diretoria_regional_centro,
    )

    return usuario


@pytest.fixture
def cliente_dre(usuario_dre: Usuario) -> APIClient:
    """Retorna um cliente autenticado como usuário DRE."""
    cliente = APIClient()
    cliente.force_authenticate(user=usuario_dre)
    return cliente


@pytest.fixture
def criar_notificacao(
    usuario_dre: Usuario,
) -> Callable[..., Notificacao]:
    """Fábrica de notificações do usuário DRE."""

    def _criar(**campos: object) -> Notificacao:
        dados: dict[str, object] = {
            "destinatario": usuario_dre,
            "tipo": TipoNotificacao.SOLICITACAO_MANUTENCAO,
            "categoria": CategoriaNotificacao.AVISO,
            "titulo": "Usuário João RF 1234567 alterou a manutenção.",
            "mensagem": "Mensagem completa.",
        }
        dados.update(campos)
        return Notificacao.objects.create(**dados)

    return _criar
