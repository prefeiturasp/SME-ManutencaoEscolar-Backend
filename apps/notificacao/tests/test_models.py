"""Testes do modelo de notificação."""

from collections.abc import Callable

import pytest

from apps.notificacao.models import Notificacao

pytestmark = pytest.mark.django_db


def test_codigo_sequencial_com_sete_digitos(
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """O código é o número sequencial preenchido com zeros."""
    notificacao = criar_notificacao()

    assert notificacao.codigo == f"{notificacao.pk:07d}"
    assert len(notificacao.codigo) == 7


def test_situacao_e_representacao(
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """A situação acompanha o campo ``lida`` e o texto traz o título."""
    notificacao = criar_notificacao()
    assert notificacao.situacao == "nao_lida"
    assert str(notificacao) == f"{notificacao.codigo} - {notificacao.titulo}"

    notificacao.lida = True
    assert notificacao.situacao == "lida"
