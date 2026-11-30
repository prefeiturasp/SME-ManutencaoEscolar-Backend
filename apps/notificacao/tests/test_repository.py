"""Testes do repositório de notificações."""

import uuid
from collections.abc import Callable

import pytest

from apps.notificacao.models import Notificacao
from apps.notificacao.repository.notificacao_repository import (
    NotificacaoRepository,
)
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

repository = NotificacaoRepository()


def test_lista_somente_notificacoes_do_usuario(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Não expõe notificações de outros usuários e ordena das novas."""
    antiga = criar_notificacao()
    nova = criar_notificacao()
    criar_notificacao(destinatario=usuario_ue)

    assert list(repository.listar_por_usuario(usuario_dre)) == [nova, antiga]
    assert not repository.listar_por_usuario(None).exists()


def test_obtem_por_uuid_apenas_do_destinatario(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Retorna ``None`` para outro usuário, UUID desconhecido ou inválido."""
    notificacao = criar_notificacao()

    assert repository.obter_por_uuid(usuario_dre, notificacao.uuid) == (
        notificacao
    )
    assert repository.obter_por_uuid(usuario_ue, notificacao.uuid) is None
    assert repository.obter_por_uuid(usuario_dre, uuid.uuid4()) is None
    assert repository.obter_por_uuid(usuario_dre, "invalido") is None


def test_conta_nao_lidas(
    usuario_dre: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Conta apenas as notificações ainda não lidas."""
    criar_notificacao()
    criar_notificacao(lida=True)

    assert repository.contar_nao_lidas(usuario_dre) == 1


def test_marca_como_lida_preservando_primeira_leitura(
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """A segunda abertura não altera a data da primeira leitura."""
    notificacao = criar_notificacao()

    repository.marcar_como_lida(notificacao)
    primeira_leitura = notificacao.lida_em
    repository.marcar_como_lida(notificacao)

    notificacao.refresh_from_db()
    assert notificacao.lida is True
    assert notificacao.lida_em == primeira_leitura
    assert primeira_leitura is not None


def test_marca_varias_como_lidas_apenas_do_usuario(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Atualiza só as não lidas do usuário e ignora as alheias."""
    primeira = criar_notificacao()
    segunda = criar_notificacao()
    ja_lida = criar_notificacao(lida=True)
    alheia = criar_notificacao(destinatario=usuario_ue)

    quantidade = repository.marcar_varias_como_lidas(
        usuario_dre,
        [primeira.uuid, ja_lida.uuid, alheia.uuid, uuid.uuid4()],
    )

    assert quantidade == 1
    for notificacao in (primeira, segunda, ja_lida, alheia):
        notificacao.refresh_from_db()
    assert primeira.lida is True
    assert primeira.lida_em is not None
    assert primeira.atualizado_por == usuario_dre
    assert segunda.lida is False
    assert alheia.lida is False
    assert repository.marcar_varias_como_lidas(None, [segunda.uuid]) == 0


def test_exclui_varias_logicamente_apenas_do_usuario(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Exclui logicamente as selecionadas do usuário e preserva as demais."""
    excluida = criar_notificacao()
    mantida = criar_notificacao()
    alheia = criar_notificacao(destinatario=usuario_ue)

    quantidade = repository.excluir_varias(
        usuario_dre, [excluida.uuid, alheia.uuid]
    )

    assert quantidade == 1
    assert list(repository.listar_por_usuario(usuario_dre)) == [mantida]
    assert repository.contar_nao_lidas(usuario_dre) == 1
    registro = Notificacao.dm_objects.get(pk=excluida.pk)
    assert registro.deletado_em is not None
    assert registro.deletado_por == usuario_dre
    assert Notificacao.objects.filter(pk=alheia.pk).exists()
