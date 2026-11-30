"""Testes da API de notificações."""

from collections.abc import Callable

import pytest
from rest_framework.test import APIClient

from apps.notificacao.models import Notificacao
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

URL = "/api/v1/notificacoes/"


def test_exige_autenticacao() -> None:
    """Rejeita requisições sem autenticação."""
    assert APIClient().get(URL).status_code == 401


def test_lista_somente_do_usuario_com_filtros(
    cliente_dre: APIClient,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Lista paginada, apenas do usuário, com todos os filtros da história."""
    lida = criar_notificacao(lida=True, titulo="Primeira")
    nao_lida = criar_notificacao(titulo="Segunda")
    criar_notificacao(destinatario=usuario_ue)

    resposta = cliente_dre.get(URL)
    assert resposta.status_code == 200
    assert resposta.data["count"] == 2
    primeiro = resposta.data["results"][0]
    assert primeiro["uuid"] == str(nao_lida.uuid)
    assert primeiro["codigo"] == nao_lida.codigo
    assert primeiro["situacao"] == "nao_lida"
    assert "mensagem" not in primeiro

    def uuids(**parametros: str) -> list[str]:
        dados = cliente_dre.get(URL, parametros).data["results"]
        return [item["uuid"] for item in dados]

    assert uuids(situacao="lida") == [str(lida.uuid)]
    assert uuids(situacao="nao_lida") == [str(nao_lida.uuid)]
    assert uuids(titulo="prim") == [str(lida.uuid)]
    assert uuids(tipo="solicitacao_manutencao", categoria="aviso") == [
        str(nao_lida.uuid),
        str(lida.uuid),
    ]
    assert uuids(codigo=str(lida.pk)) == [str(lida.uuid)]
    assert uuids(codigo=lida.codigo) == [str(lida.uuid)]
    assert len(uuids(codigo="000")) == 2
    assert uuids(codigo="9999999") == []


def test_detalhe_marca_como_lida(
    cliente_dre: APIClient,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Abrir a notificação retorna os detalhes e a marca como lida."""
    notificacao = criar_notificacao()

    resposta = cliente_dre.get(f"{URL}{notificacao.uuid}/")

    assert resposta.status_code == 200
    assert resposta.data["mensagem"] == "Mensagem completa."
    assert resposta.data["situacao"] == "lida"
    assert resposta.data["solicitacao_manutencao_uuid"] is None
    notificacao.refresh_from_db()
    assert notificacao.lida is True


def test_detalhe_de_outro_usuario_ou_inexistente_retorna_404(
    cliente_dre: APIClient,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Não revela nem marca notificações de outro usuário."""
    alheia = criar_notificacao(destinatario=usuario_ue)

    assert cliente_dre.get(f"{URL}{alheia.uuid}/").status_code == 404
    assert (
        cliente_dre.get(
            f"{URL}00000000-0000-0000-0000-000000000000/"
        ).status_code
        == 404
    )
    alheia.refresh_from_db()
    assert alheia.lida is False


def test_conta_nao_lidas(
    cliente_dre: APIClient,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Retorna a quantidade para o indicador do ícone."""
    criar_notificacao()
    criar_notificacao()
    criar_notificacao(lida=True)

    resposta = cliente_dre.get(f"{URL}nao-lidas/")

    assert resposta.status_code == 200
    assert resposta.data == {"quantidade": 2}


def test_opcoes_dos_filtros(cliente_dre: APIClient) -> None:
    """Retorna tipos, categorias e situações com rótulos."""
    resposta = cliente_dre.get(f"{URL}opcoes/")

    assert resposta.status_code == 200
    assert resposta.data["tipos"] == [
        {
            "value": "solicitacao_manutencao",
            "label": "Solicitação de Manutenção",
        }
    ]
    assert resposta.data["categorias"] == [
        {"value": "aviso", "label": "Aviso"}
    ]
    assert resposta.data["situacoes"] == [
        {"value": "nao_lida", "label": "Não lida"},
        {"value": "lida", "label": "Lida"},
    ]


def test_marca_selecionadas_como_lidas(
    cliente_dre: APIClient,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Marca só as selecionadas do usuário e atualiza o contador."""
    selecionada = criar_notificacao()
    outra = criar_notificacao()
    alheia = criar_notificacao(destinatario=usuario_ue)

    resposta = cliente_dre.post(
        f"{URL}marcar-como-lidas/",
        {"uuids": [str(selecionada.uuid), str(alheia.uuid)]},
        format="json",
    )

    assert resposta.status_code == 200
    assert resposta.data == {"quantidade": 1}
    selecionada.refresh_from_db()
    outra.refresh_from_db()
    alheia.refresh_from_db()
    assert (selecionada.lida, outra.lida, alheia.lida) == (True, False, False)
    assert cliente_dre.get(f"{URL}nao-lidas/").data == {"quantidade": 1}


def test_exclui_selecionadas(
    cliente_dre: APIClient,
    usuario_ue: Usuario,
    criar_notificacao: Callable[..., Notificacao],
) -> None:
    """Exclui só as selecionadas; elas somem da lista e do detalhe."""
    excluida = criar_notificacao()
    mantida = criar_notificacao()
    alheia = criar_notificacao(destinatario=usuario_ue)

    resposta = cliente_dre.post(
        f"{URL}excluir/",
        {"uuids": [str(excluida.uuid), str(alheia.uuid)]},
        format="json",
    )

    assert resposta.status_code == 200
    assert resposta.data == {"quantidade": 1}
    lista = cliente_dre.get(URL).data["results"]
    assert [item["uuid"] for item in lista] == [str(mantida.uuid)]
    assert cliente_dre.get(f"{URL}{excluida.uuid}/").status_code == 404
    assert Notificacao.objects.filter(pk=alheia.pk).exists()


@pytest.mark.parametrize("acao", ["marcar-como-lidas", "excluir"])
@pytest.mark.parametrize(
    "corpo",
    [{}, {"uuids": []}, {"uuids": ["invalido"]}, {"uuids": ["x"] * 2}],
)
def test_acoes_em_lote_validam_a_selecao(
    cliente_dre: APIClient, acao: str, corpo: dict[str, object]
) -> None:
    """Rejeita seleção ausente, vazia ou com UUID inválido."""
    resposta = cliente_dre.post(f"{URL}{acao}/", corpo, format="json")

    assert resposta.status_code == 400


@pytest.mark.parametrize("acao", ["marcar-como-lidas", "excluir"])
def test_acoes_em_lote_exigem_autenticacao(acao: str) -> None:
    """Rejeita ações em lote sem autenticação."""
    resposta = APIClient().post(f"{URL}{acao}/", {"uuids": []}, format="json")

    assert resposta.status_code == 401
