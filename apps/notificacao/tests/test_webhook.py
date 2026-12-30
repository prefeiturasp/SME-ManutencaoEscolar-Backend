"""Testes do webhook de notificações."""

import json
from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
import requests
from django.test import Client, override_settings
from django.utils import timezone

from apps.escola.models import (
    Unidadeeducacional,
)
from apps.notificacao import tasks
from apps.notificacao.constants import EventoWebhook
from apps.notificacao.models import Notificacao
from apps.notificacao.services.webhook_service import (
    WebhookNotificacaoService,
)
from apps.notificacao.tasks import (
    CABECALHO_ASSINATURA,
    CABECALHO_EVENTO,
    CABECALHO_ID,
    CABECALHO_TIMESTAMP,
    enviar_webhook_notificacao_task,
)
from apps.notificacao.webhook.assinatura import (
    TOLERANCIA_SEGUNDOS,
    assinatura_valida,
    gerar_assinatura,
)
from apps.solicitacao_manutencao.constants import SituacaoSolicitacao
from apps.solicitacao_manutencao.models import SolicitacaoManutencao
from apps.solicitacao_manutencao.services.ue_services import (
    SolicitacaoManutencaoUeService,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import HistoricoAcessoUsuario, Usuario

SEGREDO = "segredo-de-teste"
URL = "/api/v1/webhooks/notificacoes/"
EVENTO_ID = "5d1d8f0e-5c47-4f5c-8f1e-0a8c3b6a9d10"
SOLICITACAO_UUID = "0b0e4f8e-2d4b-4d6c-9c43-7f8a5f0a8f11"


def _envelope(evento: str, dados: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": EVENTO_ID,
        "evento": evento,
        "criado_em": "2026-12-03T10:00:00-03:00",
        "dados": dados,
    }


def _dados_envio(diretoria_id: int, usuario_id: int) -> dict[str, Any]:
    return {
        "solicitacao_uuid": SOLICITACAO_UUID,
        "codigo": "0000007",
        "diretoria_regional_id": diretoria_id,
        "usuario_id": usuario_id,
        "usuario_nome": "Maria Diretora",
        "usuario_rf": "1234567",
    }


def _diretoria_regional_id(usuario: Usuario) -> int:
    """Retorna a diretoria regional do histórico de acesso ativo."""
    return usuario.historicos_acesso.get(
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).diretoria_regional_id


def _envelope_envio(diretoria_id: int, usuario_id: int) -> dict[str, Any]:
    return _envelope(
        "solicitacao.enviada_para_dre", _dados_envio(diretoria_id, usuario_id)
    )


def _post(
    cliente: Client,
    envelope: dict[str, Any],
    *,
    segredo: str = SEGREDO,
    timestamp: str | None = None,
    assinatura: str | None = None,
) -> Any:
    corpo = json.dumps(envelope).encode()
    timestamp = timestamp or str(int(timezone.now().timestamp()))
    return cliente.post(
        URL,
        data=corpo,
        content_type="application/json",
        HTTP_X_WEBHOOK_TIMESTAMP=timestamp,
        HTTP_X_WEBHOOK_SIGNATURE=assinatura
        or gerar_assinatura(segredo, timestamp, corpo),
    )


# --- assinatura -----------------------------------------------------------


def test_assinatura_valida_aceita_requisicao_integra() -> None:
    """Aceita a assinatura gerada com o mesmo segredo, timestamp e corpo."""
    assinatura = gerar_assinatura(SEGREDO, "1000", b"{}")

    assert assinatura.startswith("sha256=")
    assert assinatura_valida(SEGREDO, "1000", b"{}", assinatura, agora=1001)


@pytest.mark.parametrize(
    ("segredo", "timestamp", "corpo", "agora"),
    [
        ("outro", "1000", b"{}", 1000),
        (SEGREDO, "1000", b'{"a":1}', 1000),
        (SEGREDO, "1001", b"{}", 1001),
        (SEGREDO, "1000", b"{}", 1000 + TOLERANCIA_SEGUNDOS + 1),
    ],
)
def test_assinatura_valida_rejeita_adulteracao_e_expiracao(
    segredo: str, timestamp: str, corpo: bytes, agora: float
) -> None:
    """Rejeita segredo, corpo ou timestamp diferentes e requisição antiga."""
    assinatura = gerar_assinatura(SEGREDO, "1000", b"{}")

    assert not assinatura_valida(
        segredo, timestamp, corpo, assinatura, agora=agora
    )


def test_assinatura_valida_rejeita_timestamp_invalido() -> None:
    """Rejeita um timestamp que não é numérico."""
    assert not assinatura_valida(SEGREDO, "abc", b"{}", "sha256=x")


def test_assinatura_valida_usa_o_relogio_atual_por_padrao() -> None:
    """Aceita uma requisição recém-assinada sem informar o instante."""
    timestamp = str(int(timezone.now().timestamp()))
    assinatura = gerar_assinatura(SEGREDO, timestamp, b"{}")

    assert assinatura_valida(SEGREDO, timestamp, b"{}", assinatura)


# --- task de envio --------------------------------------------------------


@override_settings(
    WEBHOOK_NOTIFICACOES_URL="https://backend/webhook/",
    WEBHOOK_NOTIFICACOES_SECRET=SEGREDO,
    WEBHOOK_NOTIFICACOES_TIMEOUT=7,
)
def test_task_envia_o_evento_assinado(
    webhook_http: list[dict[str, Any]],
) -> None:
    """Envia o corpo JSON com os cabeçalhos e a assinatura corretos."""
    envelope = _envelope("solicitacao.enviada_para_dre", {"codigo": "1"})

    enviar_webhook_notificacao_task(envelope)

    (chamada,) = webhook_http
    assert chamada["url"] == "https://backend/webhook/"
    assert chamada["timeout"] == 7
    assert json.loads(chamada["data"]) == envelope
    cabecalhos = chamada["headers"]
    assert cabecalhos[CABECALHO_EVENTO] == "solicitacao.enviada_para_dre"
    assert cabecalhos[CABECALHO_ID] == EVENTO_ID
    assert assinatura_valida(
        SEGREDO,
        cabecalhos[CABECALHO_TIMESTAMP],
        chamada["data"],
        cabecalhos[CABECALHO_ASSINATURA],
    )


def _responder(
    monkeypatch: pytest.MonkeyPatch, codigo: int, texto: str = ""
) -> None:
    resposta = requests.Response()
    resposta.status_code = codigo
    resposta._content = texto.encode()
    monkeypatch.setattr(requests, "post", lambda *a, **k: resposta)


def test_task_repete_quando_o_receptor_falha_com_5xx(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Propaga o erro 5xx para que o Celery agende nova tentativa."""
    _responder(monkeypatch, 503)

    with pytest.raises(requests.HTTPError):
        enviar_webhook_notificacao_task.run(_envelope("x", {}))


def test_task_nao_repete_quando_o_receptor_rejeita_com_4xx(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro 4xx e não propaga a exceção."""
    _responder(monkeypatch, 400, "evento inválido")
    logger = MagicMock()
    monkeypatch.setattr(tasks, "logger", logger)

    enviar_webhook_notificacao_task.run(_envelope("x", {}))

    logger.error.assert_called_once()


# --- publicação -----------------------------------------------------------


@pytest.mark.parametrize(
    ("evento", "nome"),
    [
        (
            EventoWebhook.SOLICITACAO_APROVADA_PELA_DRE,
            "solicitacao.aprovada_pela_dre",
        ),
        (
            EventoWebhook.SOLICITACAO_REPROVADA_PELA_DRE,
            "solicitacao.reprovada_pela_dre",
        ),
        (
            EventoWebhook.SOLICITACAO_DEVOLVIDA_PARA_REVISAO,
            "solicitacao.devolvida_para_revisao",
        ),
        (
            EventoWebhook.SOLICITACAO_ENVIADA_PARA_GME,
            "solicitacao.enviada_para_gme_sme",
        ),
        (
            EventoWebhook.SOLICITACAO_REVISAO_SOLICITADA_PELA_GME,
            "solicitacao.revisao_solicitada_pela_gme_sme",
        ),
        (
            EventoWebhook.SOLICITACAO_APROVADA_PELA_GME,
            "solicitacao.aprovada_pela_gme_sme",
        ),
        (
            EventoWebhook.SOLICITACAO_REPROVADA_PELA_GME,
            "solicitacao.reprovada_pela_gme_sme",
        ),
    ],
)
def test_publicar_agenda_o_envio_do_evento(
    monkeypatch: pytest.MonkeyPatch, evento: EventoWebhook, nome: str
) -> None:
    """Agenda a task com o envelope e devolve o ID do evento."""
    delay = MagicMock()
    monkeypatch.setattr(enviar_webhook_notificacao_task, "delay", delay)

    evento_id = WebhookNotificacaoService.publicar(evento, {"codigo": "1"})

    envelope = delay.call_args.args[0]
    assert envelope["id"] == evento_id
    assert envelope["evento"] == nome
    assert envelope["dados"] == {"codigo": "1"}
    assert envelope["criado_em"]


@pytest.mark.parametrize(
    ("evento", "metodo"),
    [
        ("solicitacao.enviada_para_dre", "notificar_envio_para_dre"),
        ("solicitacao.aprovada_pela_dre", "notificar_aprovacao_dre"),
        ("solicitacao.reprovada_pela_dre", "notificar_reprovacao_dre"),
        (
            "solicitacao.devolvida_para_revisao",
            "notificar_devolucao_para_revisao",
        ),
        ("solicitacao.enviada_para_gme_sme", "notificar_envio_para_gme_sme"),
        (
            "solicitacao.revisao_solicitada_pela_gme_sme",
            "notificar_revisao_pela_gme_sme",
        ),
        (
            "solicitacao.aprovada_pela_gme_sme",
            "notificar_aprovacao_pela_gme_sme",
        ),
        (
            "solicitacao.reprovada_pela_gme_sme",
            "notificar_reprovacao_pela_gme_sme",
        ),
    ],
)
def test_processar_encaminha_o_evento_ao_servico_de_notificacoes(
    evento: str, metodo: str
) -> None:
    """Delega cada evento para o método correspondente do serviço."""
    notificacoes = MagicMock()
    getattr(notificacoes, metodo).return_value = [object(), object()]

    total = WebhookNotificacaoService(notificacoes).processar(
        EVENTO_ID, evento, {"codigo": "1"}
    )

    assert total == 2
    getattr(notificacoes, metodo).assert_called_once_with(
        EVENTO_ID, {"codigo": "1"}
    )


def test_processar_rejeita_evento_desconhecido() -> None:
    """Levanta erro para um evento que não possui tratamento."""
    with pytest.raises(ValueError, match="desconhecido"):
        WebhookNotificacaoService().processar(
            EVENTO_ID, "solicitacao.inexistente", {}
        )


# --- endpoint receptor ----------------------------------------------------


@pytest.mark.django_db
@override_settings(WEBHOOK_NOTIFICACOES_SECRET=SEGREDO)
def test_endpoint_cria_notificacao_para_os_usuarios_dre(
    usuario_dre: Usuario, usuario_ue: Usuario
) -> None:
    """Valida a assinatura, processa o evento e responde 202."""
    envelope = _envelope_envio(
        _diretoria_regional_id(usuario_dre), usuario_ue.id
    )

    resposta = _post(Client(), envelope)

    assert resposta.status_code == 202
    assert resposta.json() == {"notificacoes": 1}
    notificacao = Notificacao.objects.get(destinatario=usuario_dre)
    assert str(notificacao.evento_uuid) == EVENTO_ID


@pytest.mark.django_db
@override_settings(WEBHOOK_NOTIFICACOES_SECRET=SEGREDO)
def test_endpoint_nao_duplica_a_reentrega_do_evento(
    usuario_dre: Usuario, usuario_ue: Usuario
) -> None:
    """Reentregas do mesmo evento não criam outra notificação."""
    envelope = _envelope_envio(
        _diretoria_regional_id(usuario_dre), usuario_ue.id
    )

    assert _post(Client(), envelope).status_code == 202
    assert _post(Client(), envelope).status_code == 202

    assert Notificacao.objects.filter(destinatario=usuario_dre).count() == 1


@pytest.mark.django_db
@override_settings(WEBHOOK_NOTIFICACOES_SECRET=SEGREDO)
@pytest.mark.parametrize(
    "ajuste",
    [
        {"segredo": "outro-segredo"},
        {"timestamp": "1"},
        {"assinatura": "sha256=invalida"},
    ],
)
def test_endpoint_rejeita_assinatura_invalida(
    usuario_dre: Usuario, ajuste: dict[str, str]
) -> None:
    """Responde 401 e não cria notificações sem assinatura válida."""
    envelope = _envelope_envio(
        _diretoria_regional_id(usuario_dre), usuario_dre.id
    )

    resposta = _post(Client(), envelope, **ajuste)

    assert resposta.status_code == 401
    assert Notificacao.objects.count() == 0


@pytest.mark.django_db
def test_endpoint_rejeita_requisicao_sem_cabecalhos() -> None:
    """Responde 401 quando a requisição não traz assinatura."""
    resposta = Client().post(URL, data="{}", content_type="application/json")

    assert resposta.status_code == 401


@pytest.mark.django_db
@override_settings(WEBHOOK_NOTIFICACOES_SECRET=SEGREDO)
@pytest.mark.parametrize(
    "envelope",
    [
        _envelope("solicitacao.inexistente", {}),
        _envelope("solicitacao.enviada_para_dre", {"codigo": "1"}),
        {"evento": "solicitacao.enviada_para_dre"},
    ],
)
def test_endpoint_rejeita_evento_invalido(envelope: dict[str, Any]) -> None:
    """Responde 400 para evento desconhecido ou com dados incompletos."""
    resposta = _post(Client(), envelope)

    assert resposta.status_code == 400
    assert Notificacao.objects.count() == 0


# --- ponta a ponta --------------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("acao", "situacao", "eventos", "trecho", "avisa_gme"),
    [
        (
            "aprovar_pela_dre",
            SituacaoSolicitacao.APROVADA_DRE,
            [
                "solicitacao.aprovada_pela_dre",
                "solicitacao.enviada_para_gme_sme",
            ],
            "alterou a manutenção n° 0000009 para a situação "
            '"Aprovada (DRE)".',
            True,
        ),
        (
            "reprovar",
            SituacaoSolicitacao.REPROVADA_DRE,
            ["solicitacao.reprovada_pela_dre"],
            "alterou a manutenção n° 0000009 para a situação "
            '"Reprovada (DRE)".',
            False,
        ),
        (
            "solicitar_revisao",
            SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
            ["solicitacao.devolvida_para_revisao"],
            "alterou a solicitação de manutenção n° 0000009 para a situação "
            "Necessidade de revisão (UE).",
            False,
        ),
    ],
)
def test_analise_da_dre_notifica_o_usuario_ue_pelo_webhook(
    monkeypatch: pytest.MonkeyPatch,
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_dre: Usuario,
    django_capture_on_commit_callbacks: Callable[..., Any],
    webhook_http: list[dict[str, Any]],
    acao: str,
    situacao: str,
    eventos: list[str],
    trecho: str,
    avisa_gme: bool,
) -> None:
    """A análise publica os eventos e o receptor cria as notificações."""
    usuario_sme = Usuario.objects.create(
        username="5550001",
        registro_funcional="5550001",
        nome="Carla GME",
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario_sme,
        perfil=PerfilAcesso.SME,
    )
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000009",
        tipo_atendimento="urgente",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        data_envio=timezone.now(),
        criado_por=usuario_ue,
    )
    cliente = Client()

    def _encaminhar(url: str, **kwargs: Any) -> requests.Response:
        webhook_http.append({"url": url, **kwargs})
        cabecalhos = kwargs["headers"]
        resposta = cliente.post(
            URL,
            data=kwargs["data"],
            content_type="application/json",
            HTTP_X_WEBHOOK_TIMESTAMP=cabecalhos[CABECALHO_TIMESTAMP],
            HTTP_X_WEBHOOK_SIGNATURE=cabecalhos[CABECALHO_ASSINATURA],
        )
        retorno = requests.Response()
        retorno.status_code = resposta.status_code
        return retorno

    monkeypatch.setattr(requests, "post", _encaminhar)

    with django_capture_on_commit_callbacks(execute=True):
        getattr(SolicitacaoManutencaoUeService(), acao)(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {"situacao": situacao, "observacoes": "Ok."},
            usuario_dre,
        )

    publicados = [
        json.loads(chamada["data"])["evento"] for chamada in webhook_http
    ]
    assert publicados == eventos
    notificacao = Notificacao.objects.get(destinatario=usuario_ue)
    assert notificacao.titulo == (
        f"Usuário {usuario_dre.nome} RF {usuario_dre.registro_funcional} "
        f"{trecho}"
    )
    assert str(notificacao.solicitacao_manutencao_uuid) == str(
        solicitacao.uuid
    )
    notificacoes_sme = Notificacao.objects.filter(destinatario=usuario_sme)
    assert notificacoes_sme.exists() is avisa_gme
    if avisa_gme:
        assert notificacoes_sme.get().titulo == (
            f"Usuário {usuario_dre.nome} RF {usuario_dre.registro_funcional} "
            "enviou para análise a solicitação de manutenção n° 0000009."
        )
