"""Testes do serviço de notificações."""

from collections.abc import Callable
from typing import Any
from uuid import UUID

import pytest

from apps.escola.models import (
    DiretoriaRegional,
    HistoricoResponsavel,
    ResponsavelUnidade,
    Unidadeeducacional,
)
from apps.notificacao.models import Notificacao
from apps.notificacao.services.notificacao_service import NotificacaoService
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import CargoEOL, HistoricoAcessoUsuario, Usuario

pytestmark = pytest.mark.django_db

service = NotificacaoService()


EVENTO_ID = UUID("5d1d8f0e-5c47-4f5c-8f1e-0a8c3b6a9d10")
SOLICITACAO_UUID = "0b0e4f8e-2d4b-4d6c-9c43-7f8a5f0a8f11"


def _dados_envio(
    unidade: Unidadeeducacional, solicitante: Usuario
) -> dict[str, Any]:
    return {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "diretoria_regional_id": unidade.diretoria_regional_id,
        "usuario_id": solicitante.id,
        "usuario_nome": solicitante.nome,
        "usuario_rf": "1234567",
    }


def _dados_aprovacao(
    unidade: Unidadeeducacional, aprovador: Usuario
) -> dict[str, Any]:
    return {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "unidade_educacional_id": unidade.id,
        "usuario_id": aprovador.id,
        "usuario_nome": aprovador.nome,
        "usuario_rf": "7654321",
    }


def test_notifica_cada_usuario_dre_da_diretoria(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    outra_dre: DiretoriaRegional,
) -> None:
    """Notifica só usuários DRE ativos da diretoria, mesmo sem e-mail."""
    outro_usuario = Usuario.objects.create(
        username="9990001",
        nome="Outra",
    )

    HistoricoAcessoUsuario.objects.create(
        usuario=outro_usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=outra_dre,
    )

    usuario_inativo = Usuario.objects.create(
        username="9990002",
        nome="Inativo",
        is_active=False,
    )

    HistoricoAcessoUsuario.objects.create(
        usuario=usuario_inativo,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )

    criadas = service.notificar_envio_para_dre(
        EVENTO_ID, _dados_envio(unidade_educacional_emef, usuario_ue)
    )

    assert [n.destinatario_id for n in criadas] == [usuario_dre.id]
    notificacao = Notificacao.objects.get(destinatario=usuario_dre)
    assert notificacao.tipo == "solicitacao_manutencao"
    assert notificacao.categoria == "aviso"
    assert notificacao.lida is False
    assert notificacao.evento_uuid == EVENTO_ID
    assert notificacao.criado_por_id == usuario_ue.id
    assert str(notificacao.solicitacao_manutencao_uuid) == SOLICITACAO_UUID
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
    CargoEOL.objects.create(codigo="1", nome="x")

    assert (
        service.notificar_envio_para_dre(
            EVENTO_ID, _dados_envio(unidade_educacional_emef, usuario_ue)
        )
        == []
    )
    assert Notificacao.objects.count() == 0


CASOS_ANALISE_DRE = [
    (
        "notificar_aprovacao_dre",
        'alterou a manutenção n° 0000007 para a situação "Aprovada (DRE)".',
        'alterou a manutenção n° 0000007 para a situação "Aprovada (DRE)".',
        "Acesse AQUI a solicitação para acompanhamento.",
    ),
    (
        "notificar_reprovacao_dre",
        'alterou a manutenção n° 0000007 para a situação "Reprovada (DRE)".',
        'alterou a manutenção n° 0000007 para a situação "Reprovada (DRE)".',
        "Acesse AQUI a solicitação para análise.",
    ),
    (
        "notificar_devolucao_para_revisao",
        "alterou a solicitação de manutenção n° 0000007 para a situação "
        "Necessidade de revisão (UE).",
        "alterou a situação da solicitação de manutenção n° 0000007 para "
        "Necessidade de revisão (UE).",
        "Acesse AQUI a solicitação para análise.",
    ),
]


def test_revisao_pela_gme_sme_notifica_os_usuarios_dre_da_diretoria(
    usuario_dre: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    outra_dre: DiretoriaRegional,
) -> None:
    """Notifica só os usuários DRE ativos da diretoria, mesmo sem e-mail."""
    usuario_dre.email = ""
    usuario_dre.save(update_fields=["email"])
    outro_usuario = Usuario.objects.create(username="9990003", nome="Outra")
    HistoricoAcessoUsuario.objects.create(
        usuario=outro_usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=outra_dre,
    )
    gme = Usuario.objects.create(username="5550009", nome="Carla GME")
    dados = {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "diretoria_regional_id": (
            unidade_educacional_emef.diretoria_regional_id
        ),
        "usuario_id": gme.id,
        "usuario_nome": gme.nome,
        "usuario_rf": "5550009",
    }

    criadas = service.notificar_revisao_pela_gme_sme(EVENTO_ID, dados)

    assert [n.destinatario_id for n in criadas] == [usuario_dre.id]
    notificacao = Notificacao.objects.get(destinatario=usuario_dre)
    assert notificacao.titulo == (
        "Usuário Carla GME RF 5550009 alterou a solicitação de manutenção "
        "n° 0000007 para a situação Necessidade de revisão (DRE)."
    )
    assert notificacao.mensagem == (
        "Usuário Carla GME RF 5550009 alterou a situação da solicitação "
        "de manutenção n° 0000007 para Necessidade de revisão (DRE). "
        "Acesse AQUI a solicitação para análise."
    )
    assert notificacao.tipo == "solicitacao_manutencao"
    assert notificacao.categoria == "aviso"
    assert notificacao.lida is False
    assert notificacao.criado_por_id == gme.id
    assert str(notificacao.solicitacao_manutencao_uuid) == SOLICITACAO_UUID


def _dados_reprovacao_gme(
    unidade_id: int | None, dre_id: int | None, gme: Usuario
) -> dict[str, Any]:
    return {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "unidade_educacional_id": unidade_id,
        "diretoria_regional_id": dre_id,
        "usuario_id": gme.id,
        "usuario_nome": gme.nome,
        "usuario_rf": "5550009",
    }


@pytest.mark.parametrize(
    ("metodo", "verbo"),
    [
        ("notificar_aprovacao_pela_gme_sme", "aprovou"),
        ("notificar_reprovacao_pela_gme_sme", "reprovou"),
    ],
)
@pytest.mark.parametrize(
    ("com_unidade", "com_dre", "esperados"),
    [
        (True, True, {"ue", "dre"}),
        (True, False, {"ue"}),
        (False, True, {"dre"}),
        (False, False, set()),
    ],
)
def test_analise_da_gme_sme_notifica_usuarios_ue_e_dre(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    com_unidade: bool,
    com_dre: bool,
    esperados: set[str],
    metodo: str,
    verbo: str,
) -> None:
    """Notifica UE e DRE vinculados, mesmo sem e-mail, e ignora os nulos."""
    usuario_ue.email = ""
    usuario_ue.save(update_fields=["email"])
    gme = Usuario.objects.create(username="5550009", nome="Carla GME")
    dados = _dados_reprovacao_gme(
        unidade_educacional_emef.id if com_unidade else None,
        unidade_educacional_emef.diretoria_regional_id if com_dre else None,
        gme,
    )

    criadas = getattr(service, metodo)(EVENTO_ID, dados)

    por_perfil = {"ue": usuario_ue.id, "dre": usuario_dre.id}
    assert {n.destinatario_id for n in criadas} == {
        por_perfil[perfil] for perfil in esperados
    }
    for notificacao in criadas:
        mensagem = (
            f"Usuário Carla GME RF 5550009 {verbo} a solicitação de "
            "manutenção n° 0000007."
        )
        assert notificacao.titulo == mensagem
        assert notificacao.mensagem == (
            f"{mensagem} Acesse AQUI a solicitação para análise."
        )
        assert notificacao.tipo == "solicitacao_manutencao"
        assert notificacao.categoria == "aviso"
        assert notificacao.criado_por_id == gme.id


def test_revisao_pela_gme_sme_sem_usuarios_dre_nao_cria_notificacao(
    outra_dre: DiretoriaRegional,
) -> None:
    """Não cria nada quando a diretoria não tem usuários DRE."""
    gme = Usuario.objects.create(username="5550009", nome="Carla GME")
    dados = {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "diretoria_regional_id": outra_dre.id,
        "usuario_id": gme.id,
        "usuario_nome": gme.nome,
        "usuario_rf": "5550009",
    }

    assert service.notificar_revisao_pela_gme_sme(EVENTO_ID, dados) == []
    assert Notificacao.objects.count() == 0


@pytest.mark.parametrize(
    ("metodo", "trecho", "trecho_mensagem", "complemento"), CASOS_ANALISE_DRE
)
def test_analise_da_dre_notifica_os_usuarios_ue_da_unidade(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    cargo_diretor_eol: CargoEOL,
    metodo: str,
    trecho: str,
    trecho_mensagem: str,
    complemento: str,
) -> None:
    """Notifica o usuário UE vinculado à unidade, mesmo sem e-mail."""
    usuario_ue.email = ""
    usuario_ue.save(update_fields=["email"])
    responsavel = ResponsavelUnidade.objects.create(
        registro_funcional=usuario_ue.username, nome=usuario_ue.nome
    )
    HistoricoResponsavel.objects.create(
        responsavel=responsavel,
        unidade_educacional=unidade_educacional_emef,
        cargo=cargo_diretor_eol,
        ativo=True,
    )

    criadas = getattr(service, metodo)(
        EVENTO_ID, _dados_aprovacao(unidade_educacional_emef, usuario_dre)
    )

    assert [n.destinatario_id for n in criadas] == [usuario_ue.id]
    notificacao = Notificacao.objects.get(destinatario=usuario_ue)
    usuario = f"Usuário {usuario_dre.nome} RF 7654321"
    assert notificacao.titulo == f"{usuario} {trecho}"
    assert notificacao.mensagem == f"{usuario} {trecho_mensagem} {complemento}"
    assert notificacao.tipo == "solicitacao_manutencao"
    assert notificacao.categoria == "aviso"
    assert str(notificacao.solicitacao_manutencao_uuid) == SOLICITACAO_UUID
    assert notificacao.criado_por_id == usuario_dre.id


@pytest.mark.parametrize(
    ("metodo", "trecho", "trecho_mensagem", "complemento"), CASOS_ANALISE_DRE
)
def test_analise_da_dre_sem_usuarios_ue_nao_cria_notificacao(
    usuario_dre: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    metodo: str,
    trecho: str,
    trecho_mensagem: str,
    complemento: str,
) -> None:
    """Não cria nada quando a unidade não tem usuários UE vinculados."""
    dados = _dados_aprovacao(unidade_educacional_emef, usuario_dre)

    assert getattr(service, metodo)(EVENTO_ID, dados) == []


def test_envio_para_gme_notifica_os_usuarios_sme_ativos(
    usuario_dre: Usuario,
) -> None:
    """Notifica todo usuário GME/SME ativo, mesmo sem e-mail."""
    gme = Usuario.objects.create(username="5550001", nome="Carla GME")
    HistoricoAcessoUsuario.objects.create(
        usuario=gme,
        perfil=PerfilAcesso.SME,
    )
    Usuario.objects.create(
        username="5550002",
        nome="Inativo",
        is_active=False,
    )
    Usuario.objects.create(username="5550003", nome="Diretor")
    dados = {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "usuario_id": usuario_dre.id,
        "usuario_nome": usuario_dre.nome,
        "usuario_rf": "7654321",
    }

    criadas = service.notificar_envio_para_gme_sme(EVENTO_ID, dados)

    assert [n.destinatario_id for n in criadas] == [gme.id]
    notificacao = Notificacao.objects.get(destinatario=gme)
    assert notificacao.titulo == (
        f"Usuário {usuario_dre.nome} RF 7654321 enviou para análise a "
        "solicitação de manutenção n° 0000007."
    )
    assert notificacao.mensagem == (
        f"Usuário {usuario_dre.nome} RF 7654321 enviou para sua análise a "
        "solicitação de manutenção n° 0000007. "
        "Acesse AQUI a solicitação para análise."
    )
    assert notificacao.tipo == "solicitacao_manutencao"
    assert notificacao.categoria == "aviso"
    assert str(notificacao.solicitacao_manutencao_uuid) == SOLICITACAO_UUID
    assert notificacao.criado_por_id == usuario_dre.id


def test_envio_para_gme_sem_usuarios_sme_nao_cria_notificacao() -> None:
    """Não cria nada quando não há usuários GME/SME ativos."""
    dados = {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "usuario_id": None,
        "usuario_nome": "Ana",
        "usuario_rf": "1",
    }

    assert service.notificar_envio_para_gme_sme(EVENTO_ID, dados) == []


def test_reprocessar_o_mesmo_evento_nao_duplica_notificacoes(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
) -> None:
    """Uma reentrega do mesmo evento é ignorada."""
    dados = _dados_envio(unidade_educacional_emef, usuario_ue)

    service.notificar_envio_para_dre(EVENTO_ID, dados)
    service.notificar_envio_para_dre(EVENTO_ID, dados)
    service.notificar_envio_para_dre(
        UUID("00000000-0000-0000-0000-000000000001"), dados
    )

    assert Notificacao.objects.filter(destinatario=usuario_dre).count() == 2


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
