"""Testes das notificações por e-mail das solicitações."""

from collections.abc import Callable, Iterator
from typing import Any, NamedTuple
from unittest.mock import MagicMock, Mock
from uuid import uuid4

import pytest
from django.core import mail
from django.template.loader import render_to_string
from django.test import override_settings
from django.utils import timezone

from apps.escola.models import (
    DiretoriaRegional,
    Unidadeeducacional,
)
from apps.notificacao.constants import (
    MSG_SOLICITACAO_DEVOLVIDA_PARA_REVISAO,
    EventoWebhook,
)
from apps.notificacao.models import Notificacao
from apps.notificacao.services.webhook_service import (
    WebhookNotificacaoService,
)
from apps.solicitacao_manutencao.constants import (
    PerfisSolicitacao,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import SolicitacaoManutencao
from apps.solicitacao_manutencao.services import notificacao_service
from apps.solicitacao_manutencao.services.dre_services import (
    SolicitacaoManutencaoDreService,
)
from apps.solicitacao_manutencao.services.notificacao_service import (
    NotificacaoSolicitacaoService,
)
from apps.solicitacao_manutencao.services.ue_services import (
    SolicitacaoManutencaoUeService,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import CargoEOL, HistoricoAcessoUsuario, Usuario
from config.celery import app as celery_app

pytestmark = pytest.mark.django_db

TEMPLATE = "solicitacao_manutencao/solicitacao_enviada_dre.html"


def _service(email_service: MagicMock) -> NotificacaoSolicitacaoService:
    return NotificacaoSolicitacaoService(email_service=email_service)


@override_settings(FRONTEND_URL="https://comapre.exemplo.gov.br/")
def test_envia_e_mail_para_cada_gestor_da_dre(
    gestor_dre: Usuario,
    solicitacao: Callable[..., dict[str, Any]],
    usuario_ue: Usuario,
    email_service: MagicMock,
) -> None:
    """Envia a cada gestor um e-mail com os dados da solicitação."""
    dados = solicitacao()

    _service(email_service).notificar_envio_para_dre(dados, usuario_ue)

    email_service.enviar.assert_called_once()
    chamada = email_service.enviar.call_args.kwargs
    assert chamada["assunto"] == (
        "Nova Solicitação de Manutenção Escolar nº 0000007 - Comum"
    )
    assert chamada["template"] == TEMPLATE
    assert chamada["destinatarios"] == ["ana.gestora@dre.com"]
    data_envio = timezone.localtime(dados["data_envio"])
    assert chamada["contexto"] == {
        "nome_responsavel": "Ana Gestora",
        "rf_responsavel": "1234567",
        "numero": "0000007",
        "tipo": "Comum",
        "unidade": "EMEF ESCOLA TESTE",
        "solicitante": usuario_ue.nome,
        "rf_solicitante": usuario_ue.registro_funcional,
        "data": data_envio.strftime("%d/%m/%Y"),
        "hora": data_envio.strftime("%H:%M"),
        "url": (
            "https://comapre.exemplo.gov.br"
            f"/solicitacao_manutencao/visualizar/{dados['uuid']}"
        ),
    }


def test_assunto_acompanha_o_tipo_da_solicitacao(
    gestor_dre: Usuario,
    solicitacao: Callable[..., dict[str, Any]],
    usuario_ue: Usuario,
    email_service: MagicMock,
) -> None:
    """Informa o tipo Urgente no assunto do e-mail."""
    _service(email_service).notificar_envio_para_dre(
        solicitacao("urgente"), usuario_ue
    )

    assunto = email_service.enviar.call_args.kwargs["assunto"]
    assert assunto.endswith("nº 0000007 - Urgente")


def test_nao_envia_quando_a_dre_nao_tem_gestores(
    solicitacao: Callable[..., dict[str, Any]],
    usuario_ue: Usuario,
    email_service: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra um aviso e não envia nada sem gestores elegíveis."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)

    _service(email_service).notificar_envio_para_dre(solicitacao(), usuario_ue)

    email_service.enviar.assert_not_called()
    logger.warning.assert_called_once()


def test_falha_em_um_envio_nao_impede_os_demais(
    diretoria_regional_centro: DiretoriaRegional,
    gestor_dre: Usuario,
    solicitacao: Callable[..., dict[str, Any]],
    usuario_ue: Usuario,
    email_service: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Segue enviando aos outros gestores quando um envio falha."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)

    segundo_gestor = Usuario.objects.create(
        username="7654321",
        nome="Bia Gestora",
        email="bia.gestora@dre.com",
        is_active=True,
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=segundo_gestor,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=diretoria_regional_centro,
    )

    email_service.enviar.side_effect = [RuntimeError("broker fora"), None]

    _service(email_service).notificar_envio_para_dre(solicitacao(), usuario_ue)

    assert email_service.enviar.call_count == 2
    logger.exception.assert_called_once()


@override_settings(FRONTEND_URL="")
def test_url_sem_frontend_configurado_mantem_a_rota() -> None:
    """Gera apenas a rota quando FRONTEND_URL não está definida."""
    url = NotificacaoSolicitacaoService._montar_url("abc")

    assert url == "/solicitacao_manutencao/visualizar/abc"


def test_template_exibe_os_dados_e_o_botao() -> None:
    """Renderiza o corpo do e-mail conforme a história."""
    html = render_to_string(
        TEMPLATE,
        {
            "nome_responsavel": "Ana Gestora",
            "rf_responsavel": "1234567",
            "numero": "0000007",
            "tipo": "Urgente",
            "unidade": "EMEF ESCOLA TESTE",
            "solicitante": "Maria Diretora",
            "rf_solicitante": "7654321",
            "data": "06/11/2026",
            "hora": "09:15",
            "url": "https://exemplo.gov.br/visualizar/1",
        },
    )

    assert "Prezado(a) Ana Gestora - RF1234567," in html
    assert "Número da Solicitação:</strong> 0000007" in html
    assert "Grau de Urgência:</strong> Urgente" in html
    assert "Unidade Escolar (UE):</strong> EMEF ESCOLA TESTE" in html
    assert "Maria Diretora - RF 7654321" in html
    assert "Data de envio:</strong> 06/11/2026" in html
    assert "Hora:</strong> 09:15" in html
    assert 'href="https://exemplo.gov.br/visualizar/1"' in html
    assert ">AQUI</a>" in html
    assert "Sistema Manutenção Escolar" in html
    assert "Mensagem automática. Por favor, não responda" in html


def test_template_omite_rf_quando_nao_informado() -> None:
    """Não exibe o RF de quem não possui registro funcional."""
    html = render_to_string(
        TEMPLATE,
        {
            "nome_responsavel": "Ana Gestora",
            "rf_responsavel": None,
            "solicitante": "Maria Diretora",
            "rf_solicitante": None,
        },
    )

    assert "Prezado(a) Ana Gestora," in html
    assert "Maria Diretora</li>" in html
    assert "RF" not in html


def test_envio_da_solicitacao_notifica_apos_o_commit(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Dispara o aviso somente depois que a transação é confirmada."""
    notificacao = MagicMock()
    service = SolicitacaoManutencaoUeService(notificacao_service=notificacao)

    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        resultado = service.criar(
            {
                "tipo_atendimento": "comum",
                "unidade_educacional": unidade_educacional_emef,
                "servicos": [],
            },
            usuario_ue,
            enviar=True,
        )

    notificacao.notificar_envio_para_dre.assert_not_called()
    assert len(callbacks) == 1
    callbacks[0]()
    notificacao.notificar_envio_para_dre.assert_called_once_with(
        resultado, usuario_ue
    )


def test_rascunho_nao_notifica_a_dre(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Não avisa a DRE quando a solicitação não é enviada."""
    notificacao = MagicMock()
    service = SolicitacaoManutencaoUeService(notificacao_service=notificacao)

    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        service.criar(
            {
                "tipo_atendimento": "comum",
                "unidade_educacional": unidade_educacional_emef,
                "servicos": [],
            },
            usuario_ue,
        )

    assert callbacks == []
    notificacao.notificar_envio_para_dre.assert_not_called()


def test_envio_publica_o_evento_para_a_notificacao_interna_da_dre(
    gestor_dre: Usuario,
    solicitacao: Callable[..., dict[str, Any]],
    usuario_ue: Usuario,
    email_service: MagicMock,
) -> None:
    """Além do e-mail, publica o evento que origina a notificação interna."""
    webhook = MagicMock()
    dados = solicitacao()
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_envio_para_dre(dados, usuario_ue)

    webhook.publicar.assert_called_once_with(
        EventoWebhook.SOLICITACAO_ENVIADA_PARA_DRE,
        {
            "solicitacao_uuid": str(dados["uuid"]),
            "codigo": "0000007",
            "diretoria_regional_id": (
                gestor_dre.historicos_acesso.filter(
                    data_fim__isnull=True,
                    deletado_em__isnull=True,
                )
                .values_list("diretoria_regional_id", flat=True)
                .first()
            ),
            "usuario_id": usuario_ue.id,
            "usuario_nome": usuario_ue.nome,
            "usuario_rf": usuario_ue.username,
        },
    )
    email_service.enviar.assert_called_once()


def test_falha_ao_publicar_o_webhook_nao_impede_o_e_mail(
    gestor_dre: Usuario,
    solicitacao: Callable[..., dict[str, Any]],
    usuario_ue: Usuario,
    email_service: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro e segue com o envio dos e-mails."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    webhook = MagicMock()
    webhook.publicar.side_effect = RuntimeError("broker fora")
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_envio_para_dre(solicitacao(), usuario_ue)

    logger.exception.assert_called_once()
    email_service.enviar.assert_called_once()


@pytest.mark.parametrize(
    ("registro_funcional", "username", "esperado"),
    [
        ("1234567", "9999999", "1234567"),
        (None, "12345678901", "12345678901"),
        ("   ", "12345678901", "12345678901"),
        ("", "", ""),
        (None, "  ", ""),
    ],
)
def test_rf_da_notificacao_usa_o_username_na_falta_do_registro_funcional(
    registro_funcional: str | None, username: str, esperado: str
) -> None:
    """Usa o username quando o RF é nulo ou vazio, ou texto vazio."""
    usuario = Usuario(
        username=username,
        registro_funcional=registro_funcional,
    )

    assert notificacao_service._registro_funcional_do_usuario(usuario) == (
        esperado
    )


def test_aprovacao_publica_o_evento_para_a_notificacao_da_ue(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    email_service: MagicMock,
) -> None:
    """Publica o evento de aprovação com os dados da solicitação."""
    webhook = MagicMock()
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_aprovacao_dre(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": None},
        gestor_dre,
    )

    webhook.publicar.assert_called_once_with(
        EventoWebhook.SOLICITACAO_APROVADA_PELA_DRE,
        {
            "solicitacao_uuid": str(solicitacao_aguardando_dre.uuid),
            "codigo": "0000009",
            "unidade_educacional_id": (
                solicitacao_aguardando_dre.unidade_educacional_id
            ),
            "usuario_id": gestor_dre.id,
            "usuario_nome": gestor_dre.nome,
            "usuario_rf": gestor_dre.registro_funcional,
        },
    )


def test_aprovacao_de_solicitacao_inexistente_nao_publica_o_evento(
    gestor_dre: Usuario, email_service: MagicMock
) -> None:
    """Não publica nada quando a solicitação não é encontrada."""
    webhook = MagicMock()
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_aprovacao_dre(
        0, {"data_alteracao": timezone.now(), "observacoes": None}, gestor_dre
    )

    webhook.publicar.assert_not_called()


def test_falha_ao_publicar_a_aprovacao_nao_impede_o_e_mail(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    email_service: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro de publicação e ainda envia o e-mail aos usuários."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    webhook = MagicMock()
    webhook.publicar.side_effect = RuntimeError("broker fora")
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_aprovacao_dre(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": None},
        gestor_dre,
    )

    logger.exception.assert_called_once()
    email_service.enviar.assert_called_once()


def test_reprovacao_publica_o_evento_para_a_notificacao_da_ue(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    email_service: MagicMock,
) -> None:
    """Publica o evento de reprovação com os dados da solicitação."""
    webhook = MagicMock()
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_reprovacao_dre(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": "Sem verba."},
        gestor_dre,
    )

    webhook.publicar.assert_called_once_with(
        EventoWebhook.SOLICITACAO_REPROVADA_PELA_DRE,
        {
            "solicitacao_uuid": str(solicitacao_aguardando_dre.uuid),
            "codigo": "0000009",
            "unidade_educacional_id": (
                solicitacao_aguardando_dre.unidade_educacional_id
            ),
            "usuario_id": gestor_dre.id,
            "usuario_nome": gestor_dre.nome,
            "usuario_rf": gestor_dre.registro_funcional,
        },
    )


@pytest.mark.parametrize(
    ("metodo", "evento"),
    [
        (
            "notificar_aprovacao_gme_sme",
            EventoWebhook.SOLICITACAO_APROVADA_PELA_GME,
        ),
        (
            "notificar_reprovacao_gme_sme",
            EventoWebhook.SOLICITACAO_REPROVADA_PELA_GME,
        ),
    ],
)
def test_analise_da_gme_sme_publica_o_evento_para_ue_e_dre(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    usuario_gme: Usuario,
    email_service: MagicMock,
    metodo: str,
    evento: EventoWebhook,
) -> None:
    """Publica o evento com a unidade e a diretoria regional como destino."""
    webhook = MagicMock()
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    getattr(service, metodo)(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": "Motivo."},
        usuario_gme,
    )

    unidade = solicitacao_aguardando_dre.unidade_educacional
    webhook.publicar.assert_called_once_with(
        evento,
        {
            "solicitacao_uuid": str(solicitacao_aguardando_dre.uuid),
            "codigo": "0000009",
            "unidade_educacional_id": unidade.id,
            "diretoria_regional_id": unidade.diretoria_regional_id,
            "usuario_id": usuario_gme.id,
            "usuario_nome": usuario_gme.nome,
            "usuario_rf": usuario_gme.registro_funcional,
        },
    )


def test_revisao_pela_gme_sme_publica_o_evento_para_a_dre(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_gme: Usuario,
    email_service: MagicMock,
) -> None:
    """Publica o evento com a diretoria regional como destino."""
    webhook = MagicMock()
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_revisao_gme_sme(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": "Ajustar."},
        usuario_gme,
    )

    webhook.publicar.assert_called_once_with(
        EventoWebhook.SOLICITACAO_REVISAO_SOLICITADA_PELA_GME,
        {
            "solicitacao_uuid": str(solicitacao_aguardando_dre.uuid),
            "codigo": "0000009",
            "diretoria_regional_id": (
                solicitacao_aguardando_dre.unidade_educacional.diretoria_regional_id
            ),
            "usuario_id": usuario_gme.id,
            "usuario_nome": usuario_gme.nome,
            "usuario_rf": usuario_gme.registro_funcional,
        },
    )


def test_falha_ao_publicar_a_revisao_nao_impede_o_e_mail(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_gme: Usuario,
    email_service: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro de publicação e ainda envia o e-mail à DRE."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    webhook = MagicMock()
    webhook.publicar.side_effect = RuntimeError("broker fora")
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_revisao_gme_sme(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": None},
        usuario_gme,
    )

    logger.exception.assert_called_once()
    email_service.enviar.assert_called_once()


def test_falha_ao_publicar_a_reprovacao_nao_impede_o_e_mail(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    email_service: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro de publicação e ainda envia o e-mail aos usuários."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    webhook = MagicMock()
    webhook.publicar.side_effect = RuntimeError("broker fora")
    service = NotificacaoSolicitacaoService(
        email_service=email_service, webhook_service=webhook
    )

    service.notificar_reprovacao_dre(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": None},
        gestor_dre,
    )

    logger.exception.assert_called_once()
    email_service.enviar.assert_called_once()


class _WebhookEmProcesso(WebhookNotificacaoService):
    """Entrega o evento ao receptor no próprio processo, sem HTTP."""

    def publicar(  # type: ignore[override]
        self, evento: EventoWebhook, dados: dict[str, Any]
    ) -> str:
        """Processa o evento como o endpoint receptor faria.

        Args:
            evento: Tipo do evento publicado.
            dados: Dados do evento.

        Returns:
            Identificador único do evento publicado.
        """
        evento_id = uuid4()
        self.processar(evento_id, evento.value, dados)
        return str(evento_id)


def test_solicitacao_de_revisao_notifica_a_ue_apos_o_commit(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Cria a notificação interna da revisão para os usuários da UE."""
    service = SolicitacaoManutencaoUeService(
        notificacao_service=NotificacaoSolicitacaoService(
            webhook_service=_WebhookEmProcesso()
        )
    )

    with django_capture_on_commit_callbacks(execute=True):
        service.solicitar_revisao(
            {
                "id": solicitacao_aguardando_dre.id,
                "codigo": solicitacao_aguardando_dre.codigo,
                "situacao": solicitacao_aguardando_dre.situacao,
            },
            {
                "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
                "observacoes": "Corrigir as fotos.",
            },
            gestor_dre,
        )

    notificacao = Notificacao.objects.get(destinatario=usuario_ue)
    assert notificacao.solicitacao_manutencao_uuid == (
        solicitacao_aguardando_dre.uuid
    )
    assert notificacao.titulo == MSG_SOLICITACAO_DEVOLVIDA_PARA_REVISAO.format(
        nome=gestor_dre.nome,
        rf=gestor_dre.registro_funcional,
        codigo=solicitacao_aguardando_dre.codigo,
    )


TEMPLATE_APROVACAO = "solicitacao_manutencao/solicitacao_aprovada_dre.html"


@pytest.fixture
def celery_sincrono() -> Iterator[None]:
    """Executa as tasks do Celery de forma síncrona durante o teste."""
    celery_app.conf.task_always_eager = True
    yield
    celery_app.conf.task_always_eager = False


def _vincular_a_unidade(usuario: Usuario, unidade: Unidadeeducacional) -> None:
    """Vincula o usuário à unidade como responsável ativo."""
    HistoricoAcessoUsuario.objects.update_or_create(
        usuario=usuario,
        defaults={
            "perfil": PerfilAcesso.UE,
            "unidade_educacional": unidade,
            "diretoria_regional": None,
            "empresa": None,
            "data_fim": None,
            "deletado_em": None,
        },
    )


@pytest.fixture
def solicitacao_aguardando_dre(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    cargo_diretor_eol: CargoEOL,
) -> SolicitacaoManutencao:
    """Cria uma solicitação da UE aguardando a análise da DRE.

    O solicitante fica vinculado à unidade educacional da solicitação.
    """
    _vincular_a_unidade(usuario_ue, unidade_educacional_emef)
    return SolicitacaoManutencao.objects.create(
        codigo="0000009",
        tipo_atendimento="urgente",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        data_envio=timezone.now(),
        criado_por=usuario_ue,
    )


def _aprovar(
    solicitacao: SolicitacaoManutencao,
    aprovador: Usuario,
    capture: Any,
    observacoes: str = "Aprovada conforme vistoria.",
) -> dict[str, Any]:
    with capture(execute=True):
        return SolicitacaoManutencaoUeService().aprovar_pela_dre(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {
                "situacao": SituacaoSolicitacao.APROVADA_DRE,
                "observacoes": observacoes,
            },
            aprovador,
        )


@override_settings(
    FRONTEND_URL="https://comapre.exemplo.gov.br/",
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>",
)
def test_aprovacao_pela_dre_envia_e_mail_ao_solicitante_ue(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Envia ao usuário UE o e-mail de aprovação com os dados da história."""
    resultado = _aprovar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    assert len(mail.outbox) == 1
    email = mail.outbox[0]
    assert email.subject == (
        "Solicitação de manutenção escolar 0000009 APROVADA!"
    )
    assert email.to == [usuario_ue.email]
    html = str(email.alternatives[0][0])
    data_registro = timezone.localtime(solicitacao_aguardando_dre.criado_em)
    data_alteracao = timezone.localtime(resultado["analise"]["criado_em"])
    assert f"Prezado(a) Maria Diretora - RF{usuario_ue.username}," in html
    assert "foi <strong>APROVADA</strong> e encaminhada" in html
    assert "Número da Solicitação:</strong> 0000009" in html
    assert (
        "Data de registro da Solicitação:</strong> "
        f"{data_registro.strftime('%d/%m/%Y')}"
    ) in html
    assert "Grau de Urgência:</strong> Urgente" in html
    assert "Unidade Escolar (UE):</strong> EMEF ESCOLA TESTE" in html
    assert (
        f"Solicitante:</strong> Maria Diretora - RF {usuario_ue.username}"
    ) in html
    assert (
        "Usuário DRE responsável pela aprovação:</strong> "
        "Ana Gestora - RF 1234567"
    ) in html
    assert (
        "Data da alteração de situação:</strong> "
        f"{data_alteracao.strftime('%d/%m/%Y')}"
    ) in html
    assert f"Hora:</strong> {data_alteracao.strftime('%H:%M')}" in html
    assert (
        "Observações da situação de aprovação:</strong> "
        "Aprovada conforme vistoria."
    ) in html
    assert (
        'href="https://comapre.exemplo.gov.br/solicitacao_manutencao/'
        f'visualizar/{solicitacao_aguardando_dre.uuid}"'
    ) in html
    assert ">AQUI</a>" in html
    assert "Mensagem automática. Por favor, não responda" in html


def test_aprovacao_nao_envia_e_mail_sem_usuarios_da_ue_com_e_mail(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Não envia e-mail quando os usuários da UE não possuem e-mail."""
    usuario_ue.email = ""
    usuario_ue.save(update_fields=["email"])

    _aprovar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    assert mail.outbox == []


def test_aprovacao_nao_envia_e_mail_para_solicitacao_inexistente(
    gestor_dre: Usuario,
    celery_sincrono: None,
) -> None:
    """Não envia e-mail quando a solicitação não é encontrada."""
    NotificacaoSolicitacaoService().notificar_aprovacao_dre(
        0,
        {"data_alteracao": timezone.now(), "observacoes": None},
        gestor_dre,
    )

    assert mail.outbox == []


class _EmailServiceComFalha:
    """Serviço de e-mail que sempre falha ao enviar."""

    @staticmethod
    def enviar(**kwargs: Any) -> None:
        """Simula uma falha no envio do e-mail.

        Raises:
            RuntimeError: Sempre.
        """
        raise RuntimeError("falha no envio")


def test_falha_no_envio_da_aprovacao_e_registrada_sem_interromper(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro de envio sem propagar a exceção."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    service = NotificacaoSolicitacaoService(
        email_service=_EmailServiceComFalha  # type: ignore[arg-type]
    )

    service.notificar_aprovacao_dre(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": None},
        gestor_dre,
    )

    logger.exception.assert_called_once_with(
        "Erro ao enviar e-mail de %s da solicitação '%s' para '%s'.",
        "aprovação",
        "0000009",
        "maria@email.com",
    )


TEMPLATE_REPROVACAO = "solicitacao_manutencao/solicitacao_reprovada_dre.html"


def _reprovar(
    solicitacao: SolicitacaoManutencao,
    reprovador: Usuario,
    capture: Any,
    observacoes: str = "Fora do escopo.",
) -> dict[str, Any]:
    with capture(execute=True):
        return SolicitacaoManutencaoUeService().reprovar(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {
                "situacao": SituacaoSolicitacao.REPROVADA_DRE,
                "observacoes": observacoes,
            },
            reprovador,
        )


def _solicitar_revisao(
    solicitacao: SolicitacaoManutencao,
    revisor: Usuario,
    capture: Any,
    observacoes: str = "Anexar o orçamento.",
) -> dict[str, Any]:
    with capture(execute=True):
        return SolicitacaoManutencaoUeService().solicitar_revisao(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {
                "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
                "observacoes": observacoes,
            },
            revisor,
        )


@override_settings(
    FRONTEND_URL="https://comapre.exemplo.gov.br/",
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>",
)
def test_reprovacao_pela_dre_envia_e_mail_aos_usuarios_da_ue(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Envia ao usuário UE o e-mail de reprovação com os dados da história."""
    resultado = _reprovar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    assert len(mail.outbox) == 1
    email = mail.outbox[0]
    assert email.subject == (
        "Solicitação de manutenção escolar nº 0000009 REPROVADA"
    )
    assert email.to == [usuario_ue.email]
    html = str(email.alternatives[0][0])
    data_registro = timezone.localtime(solicitacao_aguardando_dre.criado_em)
    data_alteracao = timezone.localtime(resultado["analise"]["criado_em"])
    assert f"Prezado(a) Maria Diretora - RF{usuario_ue.username}," in html
    assert "foi <strong>REPROVADA</strong>." in html
    assert "APROVADA" not in html
    assert "Número da Solicitação:</strong> 0000009" in html
    assert (
        "Data de registro da Solicitação:</strong> "
        f"{data_registro.strftime('%d/%m/%Y')}"
    ) in html
    assert "Grau de Urgência:</strong> Urgente" in html
    assert "Unidade Escolar (UE):</strong> EMEF ESCOLA TESTE" in html
    assert (
        f"Solicitante:</strong> Maria Diretora - RF {usuario_ue.username}"
    ) in html
    assert (
        "Usuário DRE responsável pela reprovação:</strong> "
        "Ana Gestora - RF 1234567"
    ) in html
    assert (
        "Data da alteração de situação:</strong> "
        f"{data_alteracao.strftime('%d/%m/%Y')}"
    ) in html
    assert f"Hora:</strong> {data_alteracao.strftime('%H:%M')}" in html
    assert (
        "Observações da situação de reprovação:</strong> Fora do escopo."
    ) in html
    assert (
        'href="https://comapre.exemplo.gov.br/solicitacao_manutencao/'
        f'visualizar/{solicitacao_aguardando_dre.uuid}"'
    ) in html
    assert ">AQUI</a>" in html
    assert "Mensagem automática. Por favor, não responda" in html


@override_settings(
    FRONTEND_URL="https://comapre.exemplo.gov.br/",
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>",
)
def test_revisao_pela_dre_envia_e_mail_aos_usuarios_da_ue(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Envia ao usuário UE o e-mail de revisão com os dados da história."""
    resultado = _solicitar_revisao(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    assert len(mail.outbox) == 1
    email = mail.outbox[0]
    assert email.subject == (
        "Solicitação de manutenção escolar nº 0000009 "
        "com necessidade de REVISÃO"
    )
    assert email.to == [usuario_ue.email]
    html = str(email.alternatives[0][0])
    data_registro = timezone.localtime(solicitacao_aguardando_dre.criado_em)
    data_alteracao = timezone.localtime(resultado["analise"]["criado_em"])
    assert f"Prezado(a) Maria Diretora - RF{usuario_ue.username}," in html
    assert "necessita ser revisada:" in html
    assert "Dados da solicitação:" in html
    assert "Número da Solicitação:</strong> 0000009" in html
    assert (
        "Data de registro da Solicitação:</strong> "
        f"{data_registro.strftime('%d/%m/%Y')}"
    ) in html
    assert "Grau de Urgência:</strong> Urgente" in html
    assert "Unidade Escolar (UE):</strong> EMEF ESCOLA TESTE" in html
    assert (
        f"Solicitante:</strong> Maria Diretora - RF {usuario_ue.username}"
    ) in html
    assert (
        "Usuário DRE responsável pela solicitação da revisão:</strong> "
        "Ana Gestora - RF 1234567"
    ) in html
    assert (
        "Data da alteração de situação:</strong> "
        f"{data_alteracao.strftime('%d/%m/%Y')}"
    ) in html
    assert f"Hora:</strong> {data_alteracao.strftime('%H:%M')}" in html
    assert (
        "Observações da solicitação de revisão:</strong> Anexar o orçamento."
    ) in html
    assert (
        'href="https://comapre.exemplo.gov.br/solicitacao_manutencao/'
        f'visualizar/{solicitacao_aguardando_dre.uuid}"'
    ) in html
    assert ">AQUI</a>" in html
    assert "Mensagem automática. Por favor, não responda" in html


@override_settings(
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>"
)
@pytest.mark.parametrize(
    ("analisar", "assunto"),
    [
        (_aprovar, "Solicitação de manutenção escolar 0000009 APROVADA!"),
        (_reprovar, "Solicitação de manutenção escolar nº 0000009 REPROVADA"),
        (
            _solicitar_revisao,
            "Solicitação de manutenção escolar nº 0000009 "
            "com necessidade de REVISÃO",
        ),
    ],
)
def test_analise_da_dre_envia_e_mail_a_cada_usuario_da_ue(
    analisar: Callable[..., dict[str, Any]],
    assunto: str,
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    diretoria_regional_centro: DiretoriaRegional,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Envia um e-mail a cada usuário UE ativo, com e-mail, da unidade."""

    def _usuario(username: str, **campos: Any) -> Usuario:
        dados: dict[str, Any] = {
            "username": username,
            "nome": f"Usuário {username}",
            "email": f"{username}@ue.com",
        }
        dados.update(campos)
        return Usuario.objects.create(**dados)

    colega = _usuario("2000001", nome="João Assistente")
    _vincular_a_unidade(colega, unidade_educacional_emef)
    inativo = _usuario("2000002", is_active=False)
    _vincular_a_unidade(inativo, unidade_educacional_emef)
    sem_email = _usuario("2000003", email=" ")
    _vincular_a_unidade(sem_email, unidade_educacional_emef)
    _usuario("2000004")
    outra_unidade = Unidadeeducacional.objects.create(
        codigo_eol="100002",
        nome="EMEF OUTRA",
        diretoria_regional=diretoria_regional_centro,
        tipo_escola=unidade_educacional_emef.tipo_escola,
        subprefeitura=unidade_educacional_emef.subprefeitura,
        status=True,
    )
    de_outra_unidade = _usuario("2000005")
    _vincular_a_unidade(de_outra_unidade, outra_unidade)

    analisar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    destinatarios = sorted(email.to[0] for email in mail.outbox)
    assert destinatarios == ["2000001@ue.com", usuario_ue.email]
    assert all(len(email.to) == 1 for email in mail.outbox)
    assert all(email.subject == assunto for email in mail.outbox)
    html_colega = next(
        str(email.alternatives[0][0])
        for email in mail.outbox
        if email.to == ["2000001@ue.com"]
    )
    assert "Prezado(a) João Assistente - RF2000001," in html_colega
    assert (
        f"Solicitante:</strong> Maria Diretora - RF {usuario_ue.username}"
    ) in html_colega


@pytest.mark.parametrize("analisar", [_reprovar, _solicitar_revisao])
def test_analise_da_dre_nao_envia_e_mail_sem_usuarios_da_ue_com_e_mail(
    analisar: Callable[..., dict[str, Any]],
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Não envia e-mail sem usuários da UE com e-mail cadastrado."""
    usuario_ue.email = ""
    usuario_ue.save(update_fields=["email"])

    analisar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    assert mail.outbox == []


@pytest.mark.parametrize(
    ("metodo", "descricao"),
    [
        ("notificar_reprovacao_dre", "reprovação"),
        ("notificar_solicitacao_revisao", "revisão"),
    ],
)
def test_falha_no_envio_da_analise_e_registrada_sem_interromper(
    metodo: str,
    descricao: str,
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro de envio da análise sem propagar a exceção."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    service = NotificacaoSolicitacaoService(
        email_service=_EmailServiceComFalha  # type: ignore[arg-type]
    )

    getattr(service, metodo)(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": None},
        gestor_dre,
    )

    logger.exception.assert_called_once_with(
        "Erro ao enviar e-mail de %s da solicitação '%s' para '%s'.",
        descricao,
        "0000009",
        "maria@email.com",
    )


def test_template_de_reprovacao_exibe_rf_dos_usuarios() -> None:
    """Exibe o RF do solicitante e do responsável DRE quando informados."""
    html = render_to_string(
        TEMPLATE_REPROVACAO,
        {
            "nome_destinatario": "João Assistente",
            "rf_destinatario": "1112223",
            "solicitante": "Maria Diretora",
            "rf_solicitante": "7654321",
            "analisador": "Ana Gestora",
            "rf_analisador": "1234567",
        },
    )

    assert "Prezado(a) João Assistente - RF1112223," in html
    assert "Solicitante:</strong> Maria Diretora - RF 7654321" in html
    assert "reprovação:</strong> Ana Gestora - RF 1234567" in html


def test_template_de_revisao_exibe_rf_e_rotulos_proprios() -> None:
    """Exibe os RFs e os rótulos específicos da solicitação de revisão."""
    html = render_to_string(
        "solicitacao_manutencao/solicitacao_revisao_dre.html",
        {
            "nome_destinatario": "João Assistente",
            "rf_destinatario": "1112223",
            "solicitante": "Maria Diretora",
            "rf_solicitante": "7654321",
            "analisador": "Ana Gestora",
            "rf_analisador": "1234567",
            "observacoes": "Anexar o orçamento.",
        },
    )

    assert "Prezado(a) João Assistente - RF1112223," in html
    assert "Solicitante:</strong> Maria Diretora - RF 7654321" in html
    assert (
        "Usuário DRE responsável pela solicitação da revisão:</strong> "
        "Ana Gestora - RF 1234567"
    ) in html
    assert (
        "Observações da solicitação de revisão:</strong> Anexar o orçamento."
    ) in html


def test_template_de_aprovacao_exibe_rf_dos_usuarios() -> None:
    """Exibe o RF do solicitante e do aprovador quando informados."""
    html = render_to_string(
        TEMPLATE_APROVACAO,
        {
            "nome_destinatario": "João Assistente",
            "rf_destinatario": "1112223",
            "solicitante": "Maria Diretora",
            "rf_solicitante": "7654321",
            "analisador": "Ana Gestora",
            "rf_analisador": "1234567",
        },
    )

    assert "Prezado(a) João Assistente - RF1112223," in html
    assert "Solicitante:</strong> Maria Diretora - RF 7654321" in html
    assert "aprovação:</strong> Ana Gestora - RF 1234567" in html


TEMPLATE_ENVIO_GME = "solicitacao_manutencao/solicitacao_enviada_gme.html"


@pytest.fixture
def usuario_gme() -> Usuario:
    """Cria um usuário GME/SME ativo com e-mail cadastrado."""
    usuario = Usuario.objects.create(
        username="5550001",
        registro_funcional="5550001",
        nome="Carla GME",
        email="carla.gme@sme.com",
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=PerfilAcesso.SME,
    )

    return usuario


@override_settings(
    FRONTEND_URL="https://comapre.exemplo.gov.br/",
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>",
)
def test_aprovacao_pela_dre_envia_e_mail_aos_usuarios_gme(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    usuario_gme: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Envia ao usuário GME/SME o e-mail com os dados da história."""
    resultado = _aprovar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    emails_gme = [
        email for email in mail.outbox if email.to == [usuario_gme.email]
    ]
    assert len(emails_gme) == 1
    email = emails_gme[0]
    assert email.subject == (
        "Nova Solicitação de Manutenção Escolar nº 0000009 - Urgente"
    )
    html = str(email.alternatives[0][0])
    data_registro = timezone.localtime(solicitacao_aguardando_dre.criado_em)
    data_envio = timezone.localtime(resultado["analise"]["data_alteracao"])
    assert "Prezado(a) Carla GME - RF5550001," in html
    assert "foi criada e encaminhada para sua análise." in html
    assert "Número da Solicitação:</strong> 0000009" in html
    assert "Grau de Urgência:</strong> Urgente" in html
    assert "DRE:</strong> DIRETORIA REGIONAL DE EDUCACAO CENTRO" in html
    assert "Unidade Escolar (UE):</strong> EMEF ESCOLA TESTE" in html
    assert (
        f"Solicitante:</strong> Maria Diretora - RF {usuario_ue.username}"
    ) in html
    assert (
        "Data de registro da solicitação (UE):</strong> "
        f"{data_registro.strftime('%d/%m/%Y')} - Hora: "
        f"{data_registro.strftime('%H:%M')}"
    ) in html
    assert (
        "Data de envio para análise GME:</strong> "
        f"{data_envio.strftime('%d/%m/%Y')} - Hora: "
        f"{data_envio.strftime('%H:%M')}"
    ) in html
    assert (
        'href="https://comapre.exemplo.gov.br/solicitacao_manutencao/'
        f'visualizar/{solicitacao_aguardando_dre.uuid}"'
    ) in html
    assert ">AQUI</a>" in html
    assert "Sistema Manutenção Escolar" in html
    assert "Mensagem automática. Por favor, não responda" in html


@override_settings(
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>"
)
def test_aprovacao_envia_e_mail_a_cada_usuario_gme_elegivel(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_gme: Usuario,
    cargo_sme_eol: CargoEOL,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Envia um e-mail individual a cada usuário GME/SME ativo com e-mail."""
    usuario = Usuario.objects.create(
        username="5550002",
        nome="Davi GME",
        email="davi@sme.com",
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=PerfilAcesso.SME,
    )
    usuario_inativo = Usuario.objects.create(
        username="5550003",
        nome="Inativo",
        email="inativo@sme.com",
        is_active=False,
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario_inativo,
        perfil=PerfilAcesso.SME,
    )
    usuario_sem_email = Usuario.objects.create(
        username="5550004",
        nome="Sem e-mail",
        email="",
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario_sem_email,
        perfil=PerfilAcesso.SME,
    )

    _aprovar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    emails_gme = [
        email
        for email in mail.outbox
        if email.subject.startswith("Nova Solicitação")
    ]
    assert sorted(email.to[0] for email in emails_gme) == [
        "carla.gme@sme.com",
        "davi@sme.com",
    ]
    assert all(len(email.to) == 1 for email in emails_gme)


def test_reprovacao_pela_dre_nao_notifica_usuarios_gme(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_gme: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Não envia e-mail à GME/SME quando a DRE reprova a solicitação."""
    _reprovar(
        solicitacao_aguardando_dre,
        gestor_dre,
        django_capture_on_commit_callbacks,
    )

    assert all(email.to != [usuario_gme.email] for email in mail.outbox)


def test_envio_para_gme_nao_envia_para_solicitacao_inexistente(
    usuario_gme: Usuario,
    gestor_dre: Usuario,
    celery_sincrono: None,
) -> None:
    """Não envia e-mail quando a solicitação não é encontrada."""
    NotificacaoSolicitacaoService().notificar_envio_para_gme(
        0, {"data_alteracao": timezone.now()}, gestor_dre
    )

    assert mail.outbox == []


def test_envio_para_gme_sem_usuarios_nao_envia_e_mail(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    celery_sincrono: None,
) -> None:
    """Não envia e-mail quando não há usuários GME/SME com e-mail."""
    NotificacaoSolicitacaoService().notificar_envio_para_gme(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now()},
        gestor_dre,
    )

    assert mail.outbox == []


def test_falha_no_envio_para_gme_e_registrada_sem_interromper(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_gme: Usuario,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro de envio para a GME/SME sem propagar a exceção."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    service = NotificacaoSolicitacaoService(
        email_service=_EmailServiceComFalha  # type: ignore[arg-type]
    )

    service.notificar_envio_para_gme(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now()},
        gestor_dre,
    )

    logger.exception.assert_called_once_with(
        "Erro ao enviar e-mail de envio para GME da solicitação '%s' para "
        "'%s'.",
        "0000009",
        "carla.gme@sme.com",
    )


def test_envio_para_gme_publica_o_evento_antes_do_e_mail(
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
) -> None:
    """Publica o evento mesmo quando não há usuários GME/SME com e-mail."""
    webhook = MagicMock()
    service = NotificacaoSolicitacaoService(webhook_service=webhook)

    service.notificar_envio_para_gme(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now()},
        gestor_dre,
    )

    webhook.publicar.assert_called_once()
    evento, dados = webhook.publicar.call_args.args
    assert evento == EventoWebhook.SOLICITACAO_ENVIADA_PARA_GME
    assert dados["solicitacao_uuid"] == str(solicitacao_aguardando_dre.uuid)
    assert dados["usuario_id"] == gestor_dre.id
    assert dados["usuario_rf"] == gestor_dre.registro_funcional


def test_template_de_envio_para_gme_omite_rf_quando_nao_informado() -> None:
    """Não exibe o RF de quem não possui registro funcional."""
    html = render_to_string(
        TEMPLATE_ENVIO_GME,
        {
            "nome_destinatario": "Carla GME",
            "rf_destinatario": None,
            "solicitante": "Maria Diretora",
            "rf_solicitante": None,
        },
    )

    assert "Prezado(a) Carla GME," in html
    assert "Maria Diretora</li>" in html
    assert "RF" not in html


def test_falha_na_consulta_dos_destinatarios_e_registrada(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra e propaga falhas ao consultar dados da notificação."""
    erro = RuntimeError("falha na consulta")
    repository = Mock()
    repository.obter_dados_notificacao.side_effect = erro

    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.notificacao_service.logger",
        logger_mock,
    )

    service = NotificacaoSolicitacaoService(solicitacao_repository=repository)

    with pytest.raises(RuntimeError, match="falha na consulta"):
        service._notificar_analise_dre(
            solicitacao_id=123,
            analise={},
            responsavel=Mock(),
            template="template.html",
            assunto="Assunto {codigo}",
            descricao="aprovação",
        )

    logger_mock.exception.assert_called_once_with(
        "Falha ao consultar os dados e destinatários da notificação "
        "da solicitação 123."
    )


class AnaliseGmeSme(NamedTuple):
    """Dados de uma análise da GME/SME e do e-mail esperado."""

    metodo: str
    situacao: str
    template: str
    assunto: str
    mensagem: str
    rotulo: str
    observacoes: str
    notifica_ue: bool


ANALISES_GME_SME = [
    pytest.param(
        AnaliseGmeSme(
            "aprovar_pela_sme",
            SituacaoSolicitacao.APROVADA_GME_SME,
            "solicitacao_manutencao/solicitacao_aprovada_gme_sme.html",
            "Solicitação de manutenção escolar 0000009 APROVADA por GME/SME!",
            "foi <strong>APROVADA</strong> por GME/SME.",
            "Usuário GME/SME responsável pela aprovação",
            "situação de aprovação",
            True,
        ),
        id="aprovacao",
    ),
    pytest.param(
        AnaliseGmeSme(
            "reprovar_pela_sme",
            SituacaoSolicitacao.REPROVADA_GME_SME,
            "solicitacao_manutencao/solicitacao_reprovada_gme_sme.html",
            "Solicitação de manutenção escolar nº 0000009 "
            "REPROVADA por GME/SME",
            "foi <strong>REPROVADA</strong> por GME/SME.",
            "Usuário GME/SME responsável pela reprovação",
            "situação de reprovação",
            True,
        ),
        id="reprovacao",
    ),
    pytest.param(
        AnaliseGmeSme(
            "solicitar_revisao_pela_sme",
            SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
            "solicitacao_manutencao/solicitacao_revisao_gme_sme.html",
            "Solicitação de manutenção escolar nº 0000009 "
            "com necessidade de REVISÃO",
            "necessita ser revisada:",
            "Usuário GME/SME responsável pela solicitação da revisão",
            "solicitação de revisão",
            False,
        ),
        id="revisao",
    ),
]


def _analisar_pela_sme(
    solicitacao: SolicitacaoManutencao,
    usuario: Usuario,
    capture: Any,
    analise: AnaliseGmeSme,
) -> dict[str, Any]:
    """Analisa a solicitação pela GME/SME executando os callbacks."""
    situacao = SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    SolicitacaoManutencao.objects.filter(pk=solicitacao.pk).update(
        situacao=situacao
    )
    with capture(execute=True):
        return getattr(SolicitacaoManutencaoDreService(), analise.metodo)(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": situacao,
            },
            {
                "situacao": analise.situacao,
                "observacoes": "Observação da GME.",
            },
            usuario,
        )


@override_settings(
    FRONTEND_URL="https://comapre.exemplo.gov.br/",
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>",
)
@pytest.mark.parametrize("analise", ANALISES_GME_SME)
def test_analise_da_gme_sme_envia_e_mail_aos_usuarios_ue_e_dre(
    analise: AnaliseGmeSme,
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    usuario_ue: Usuario,
    usuario_gme: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Envia o e-mail da análise da GME/SME à UE e à DRE."""
    resultado = _analisar_pela_sme(
        solicitacao_aguardando_dre,
        usuario_gme,
        django_capture_on_commit_callbacks,
        analise,
    )

    htmls = {
        email.to[0]: str(email.alternatives[0][0]) for email in mail.outbox
    }
    esperados = {gestor_dre.email}
    if analise.notifica_ue:
        esperados.add(usuario_ue.email)
        assert (
            f"Prezado(a) Maria Diretora - RF{usuario_ue.username},"
            in htmls[usuario_ue.email]
        )
    assert len(mail.outbox) == len(esperados)
    assert all(email.subject == analise.assunto for email in mail.outbox)
    assert set(htmls) == esperados
    assert "Prezado(a) Ana Gestora - RF1234567," in htmls[gestor_dre.email]
    data_registro = timezone.localtime(solicitacao_aguardando_dre.criado_em)
    data_alteracao = timezone.localtime(resultado["analise"]["criado_em"])
    for html in htmls.values():
        assert analise.mensagem in html
        assert "Número da Solicitação:</strong> 0000009" in html
        assert (
            "Data de registro da Solicitação:</strong> "
            f"{data_registro.strftime('%d/%m/%Y')}"
        ) in html
        assert "Grau de Urgência:</strong> Urgente" in html
        assert "Unidade Escolar (UE):</strong> EMEF ESCOLA TESTE" in html
        assert (
            f"Solicitante:</strong> Maria Diretora - RF {usuario_ue.username}"
        ) in html
        assert (f"{analise.rotulo}:</strong> Carla GME - RF 5550001") in html
        assert (
            "Data da alteração de situação:</strong> "
            f"{data_alteracao.strftime('%d/%m/%Y')}"
        ) in html
        assert f"Hora:</strong> {data_alteracao.strftime('%H:%M')}" in html
        assert (
            f"Observações da {analise.observacoes}:</strong> "
            "Observação da GME."
        ) in html
        assert (
            'href="https://comapre.exemplo.gov.br/solicitacao_manutencao/'
            f'visualizar/{solicitacao_aguardando_dre.uuid}"'
        ) in html
        assert ">AQUI</a>" in html


@override_settings(
    DEFAULT_FROM_EMAIL="Manutenção Escolar <noreply@exemplo.gov.br>"
)
@pytest.mark.parametrize("analise", ANALISES_GME_SME)
@pytest.mark.parametrize(
    ("com_dre", "destinatarios"),
    [(True, ["ana.gestora@dre.com"]), (False, [])],
)
def test_analise_da_gme_sme_de_solicitacao_da_dre_sem_unidade(
    com_dre: bool,
    destinatarios: list[str],
    analise: AnaliseGmeSme,
    gestor_dre: Usuario,
    usuario_gme: Usuario,
    celery_sincrono: None,
    django_capture_on_commit_callbacks: Any,
) -> None:
    """Notifica só a DRE quando a solicitação não tem unidade vinculada."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000009",
        tipo_atendimento="comum",
        solicitante=PerfisSolicitacao.DRE,
        diretoria_regional=(
            gestor_dre.historicos_acesso.get().diretoria_regional
            if com_dre
            else None
        ),
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        criado_por=gestor_dre,
    )

    _analisar_pela_sme(
        solicitacao,
        usuario_gme,
        django_capture_on_commit_callbacks,
        analise,
    )

    assert [email.to[0] for email in mail.outbox] == destinatarios


@pytest.mark.parametrize(
    ("metodo", "descricao", "falhas"),
    [
        ("notificar_aprovacao_gme_sme", "aprovação pela GME/SME", 2),
        ("notificar_reprovacao_gme_sme", "reprovação pela GME/SME", 2),
        ("notificar_revisao_gme_sme", "revisão pela GME/SME", 1),
    ],
)
def test_falha_no_envio_da_analise_da_gme_sme_e_registrada(
    metodo: str,
    descricao: str,
    falhas: int,
    solicitacao_aguardando_dre: SolicitacaoManutencao,
    gestor_dre: Usuario,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Registra o erro de envio sem interromper quem analisou."""
    logger = MagicMock()
    monkeypatch.setattr(notificacao_service, "logger", logger)
    service = NotificacaoSolicitacaoService(
        email_service=_EmailServiceComFalha  # type: ignore[arg-type]
    )

    getattr(service, metodo)(
        solicitacao_aguardando_dre.id,
        {"data_alteracao": timezone.now(), "observacoes": None},
        gestor_dre,
    )

    assert logger.exception.call_count == falhas
    logger.exception.assert_called_with(
        "Erro ao enviar e-mail de %s da solicitação '%s' para '%s'.",
        descricao,
        "0000009",
        "ana.gestora@dre.com",
    )


@pytest.mark.parametrize("analise", ANALISES_GME_SME)
def test_template_da_analise_da_gme_sme_exibe_rotulos_proprios(
    analise: AnaliseGmeSme,
) -> None:
    """Exibe a mensagem e os rótulos da análise pela GME/SME."""
    html = render_to_string(
        analise.template,
        {
            "nome_destinatario": "Ana Gestora",
            "rf_destinatario": "1234567",
            "analisador": "Carla GME",
            "rf_analisador": "5550001",
            "observacoes": "Tudo certo.",
        },
    )

    assert "Prezado(a) Ana Gestora - RF1234567," in html
    assert analise.mensagem in html
    assert (f"{analise.rotulo}:</strong> Carla GME - RF 5550001") in html
    assert (
        f"Observações da {analise.observacoes}:</strong> Tudo certo."
    ) in html
