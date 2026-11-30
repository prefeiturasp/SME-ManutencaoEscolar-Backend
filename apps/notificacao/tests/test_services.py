"""Testes do serviço de notificações."""

from collections.abc import Callable
from typing import Any

import pytest

from apps.escola.models import DiretoriaRegional, Unidadeeducacional
from apps.notificacao.models import Notificacao
from apps.notificacao.services.notificacao_service import NotificacaoService
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import CargoEOL, Usuario

pytestmark = pytest.mark.django_db

service = NotificacaoService()


def _solicitacao(unidade: Unidadeeducacional) -> dict[str, Any]:
    return {
        "uuid": "0b0e4f8e-2d4b-4d6c-9c43-7f8a5f0a8f11",
        "codigo": "0000007",
        "unidade_educacional": unidade,
    }


def test_notifica_cada_usuario_dre_da_diretoria(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    outra_dre: DiretoriaRegional,
) -> None:
    """Notifica só usuários DRE ativos da diretoria, mesmo sem e-mail."""
    cargo = usuario_dre.cargo
    assert cargo is not None
    Usuario.objects.create(
        username="9990001",
        nome="Outra",
        cargo=cargo,
        diretoria_regional=outra_dre,
    )
    Usuario.objects.create(
        username="9990002",
        nome="Inativo",
        cargo=cargo,
        is_active=False,
        diretoria_regional=usuario_dre.diretoria_regional,
    )
    usuario_ue.registro_funcional = "1234567"
    usuario_ue.save()

    criadas = service.notificar_envio_para_dre(
        _solicitacao(unidade_educacional_emef), usuario_ue
    )

    assert [n.destinatario_id for n in criadas] == [usuario_dre.id]
    notificacao = Notificacao.objects.get(destinatario=usuario_dre)
    assert notificacao.tipo == "solicitacao_manutencao"
    assert notificacao.categoria == "aviso"
    assert notificacao.lida is False
    assert str(notificacao.solicitacao_manutencao_uuid) == (
        "0b0e4f8e-2d4b-4d6c-9c43-7f8a5f0a8f11"
    )
    assert notificacao.titulo == (
        f"Usuário {usuario_ue.nome} RF 1234567 registrou a solicitação de "
        "manutenção n° 0000007 para análise."
    )
    assert notificacao.mensagem == (
        "Clique AQUI para conferir todos os dados da solicitação realizada."
    )


def test_sem_usuarios_dre_nao_cria_notificacao(
    usuario_ue: Usuario, unidade_educacional_emef: Unidadeeducacional
) -> None:
    """Não cria nada quando a diretoria não tem usuários DRE."""
    CargoEOL.objects.create(codigo="1", nome="x", perfil=PerfilAcesso.DRE)

    assert (
        service.notificar_envio_para_dre(
            _solicitacao(unidade_educacional_emef), usuario_ue
        )
        == []
    )
    assert Notificacao.objects.count() == 0


def test_abrir_marca_como_lida_e_contagem_acompanha(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Abrir marca como lida e reduz a contagem; outro usuário não abre."""
    notificacao = criar_notificacao()
    assert service.contar_nao_lidas(usuario_dre) == 1
    assert service.abrir(usuario_ue, notificacao.uuid) is None

    aberta = service.abrir(usuario_dre, notificacao.uuid)

    assert aberta is not None
    assert aberta.lida is True
    assert service.contar_nao_lidas(usuario_dre) == 0
    assert (
        service.abrir(usuario_dre, "00000000-0000-0000-0000-000000000000")
        is None
    )
    assert service.listar_por_usuario(usuario_dre).count() == 1


def test_marca_como_lidas_e_exclui_em_lote(
    usuario_dre: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Delega ao repositório as ações em lote do usuário."""
    lida = criar_notificacao()
    excluida = criar_notificacao()

    assert service.marcar_como_lidas(usuario_dre, [lida.uuid]) == 1
    assert service.contar_nao_lidas(usuario_dre) == 1
    assert service.excluir(usuario_dre, [excluida.uuid]) == 1
    assert service.listar_por_usuario(usuario_dre).count() == 1
