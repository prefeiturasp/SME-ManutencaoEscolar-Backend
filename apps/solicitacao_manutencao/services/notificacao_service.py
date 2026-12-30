"""Notificações por e-mail das solicitações de manutenção."""

from typing import Any

from django.conf import settings
from django.utils import timezone
from sme_sidecar_sdk import get_logger

from apps.core.services.email_service import EmailService
from apps.notificacao.constants import EventoWebhook
from apps.notificacao.services.webhook_service import (
    WebhookNotificacaoService,
)
from apps.solicitacao_manutencao.constants import (
    ROTA_VISUALIZAR_SOLICITACAO,
    TipoAtendimento,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    SolicitacaoManutencaoBaseRepository,
)
from apps.usuarios.models import Usuario
from apps.usuarios.repository.usuario_repository import UsuarioRepository

logger = get_logger(__name__)

FORMATO_DATA = "%d/%m/%Y"


def _registro_funcional_do_usuario(usuario: Usuario) -> str:
    """Retorna o RF a exibir nas notificações do usuário.

    Usa o registro funcional e, se ele for nulo ou estiver em branco, o
    nome de usuário. Sem nenhum dos dois, retorna texto vazio.

    Args:
        usuario: Usuário responsável pela ação notificada.

    Returns:
        Registro funcional, nome de usuário ou texto vazio.
    """
    return (usuario.registro_funcional or "").strip() or (
        usuario.username or ""
    ).strip()


class NotificacaoSolicitacaoService:
    """Envia e-mails sobre o andamento das solicitações de manutenção."""

    template_envio_dre = "solicitacao_manutencao/solicitacao_enviada_dre.html"
    template_envio_gme = "solicitacao_manutencao/solicitacao_enviada_gme.html"
    template_aprovacao_dre = (
        "solicitacao_manutencao/solicitacao_aprovada_dre.html"
    )
    template_reprovacao_dre = (
        "solicitacao_manutencao/solicitacao_reprovada_dre.html"
    )
    template_revisao_dre = (
        "solicitacao_manutencao/solicitacao_revisao_dre.html"
    )
    template_revisao_gme_sme = (
        "solicitacao_manutencao/solicitacao_revisao_gme_sme.html"
    )
    template_aprovacao_gme_sme = (
        "solicitacao_manutencao/solicitacao_aprovada_gme_sme.html"
    )
    template_reprovacao_gme_sme = (
        "solicitacao_manutencao/solicitacao_reprovada_gme_sme.html"
    )

    def __init__(
        self,
        usuario_repository: type[UsuarioRepository] | None = None,
        email_service: type[EmailService] | None = None,
        webhook_service: WebhookNotificacaoService | None = None,
        solicitacao_repository: (
            SolicitacaoManutencaoBaseRepository | None
        ) = None,
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            usuario_repository: Repositório de usuários.
            email_service: Serviço de envio de e-mails.
            webhook_service: Serviço que publica os eventos do webhook de
                notificações internas.
            solicitacao_repository: Repositório de solicitações.
        """
        self.usuario_repository = usuario_repository or UsuarioRepository
        self.email_service = email_service or EmailService
        self.webhook_service = webhook_service or WebhookNotificacaoService()
        self.solicitacao_repository = (
            solicitacao_repository or SolicitacaoManutencaoBaseRepository()
        )

    def notificar_aprovacao_dre(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        aprovador: Usuario,
    ) -> None:
        """Avisa os usuários da UE que a DRE aprovou a solicitação.

        O e-mail é enviado a todos os usuários UE da unidade da
        solicitação. Sem usuários com e-mail, apenas registra um aviso. Uma
        falha no envio é registrada e não interrompe o fluxo de quem aprovou.

        Args:
            solicitacao_id: Identificador da solicitação aprovada.
            analise: Dados da análise registrada pela DRE.
            aprovador: Usuário DRE responsável pela aprovação.
        """
        self._publicar_analise_dre(
            EventoWebhook.SOLICITACAO_APROVADA_PELA_DRE,
            solicitacao_id,
            aprovador,
        )
        self._notificar_analise_dre(
            solicitacao_id,
            analise,
            aprovador,
            template=self.template_aprovacao_dre,
            assunto="Solicitação de manutenção escolar {codigo} APROVADA!",
            descricao="aprovação",
        )

    def notificar_reprovacao_dre(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        reprovador: Usuario,
    ) -> None:
        """Avisa os usuários da UE que a DRE reprovou a solicitação.

        O e-mail é enviado a todos os usuários UE da unidade da
        solicitação. Sem usuários com e-mail, apenas registra um aviso. Uma
        falha no envio é registrada e não interrompe o fluxo de quem reprovou.

        Args:
            solicitacao_id: Identificador da solicitação reprovada.
            analise: Dados da análise registrada pela DRE.
            reprovador: Usuário DRE responsável pela reprovação.
        """
        self._publicar_analise_dre(
            EventoWebhook.SOLICITACAO_REPROVADA_PELA_DRE,
            solicitacao_id,
            reprovador,
        )
        self._notificar_analise_dre(
            solicitacao_id,
            analise,
            reprovador,
            template=self.template_reprovacao_dre,
            assunto="Solicitação de manutenção escolar nº {codigo} REPROVADA",
            descricao="reprovação",
        )

    def notificar_solicitacao_revisao(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        revisor: Usuario,
    ) -> None:
        """Avisa os usuários da UE que a DRE devolveu a solicitação.

        Publica o evento da notificação interna e envia o e-mail a todos os
        usuários UE da unidade da solicitação. Sem usuários com e-mail,
        apenas registra um aviso. Uma falha na publicação ou no envio é
        registrada e não interrompe o fluxo de quem solicitou a revisão.

        Args:
            solicitacao_id: Identificador da solicitação devolvida.
            analise: Dados da análise registrada pela DRE.
            revisor: Usuário DRE que solicitou a revisão.
        """
        self._publicar_analise_dre(
            EventoWebhook.SOLICITACAO_DEVOLVIDA_PARA_REVISAO,
            solicitacao_id,
            revisor,
        )
        self._notificar_analise_dre(
            solicitacao_id,
            analise,
            revisor,
            template=self.template_revisao_dre,
            assunto=(
                "Solicitação de manutenção escolar nº {codigo} "
                "com necessidade de REVISÃO"
            ),
            descricao="revisão",
        )

    def notificar_aprovacao_gme_sme(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        aprovador: Usuario,
    ) -> None:
        """Avisa a UE e a DRE que a GME/SME aprovou a solicitação.

        Publica o evento da notificação interna e envia o e-mail a todos os
        usuários UE da unidade da solicitação e a todos os usuários DRE da
        diretoria regional. Sem destinatários
        com e-mail, apenas registra um aviso. Uma falha no envio é
        registrada e não interrompe o fluxo de quem aprovou.

        Args:
            solicitacao_id: Identificador da solicitação aprovada.
            analise: Dados da análise registrada pela GME/SME.
            aprovador: Usuário GME/SME responsável pela aprovação.
        """
        self._publicar_analise_dre(
            EventoWebhook.SOLICITACAO_APROVADA_PELA_GME,
            solicitacao_id,
            aprovador,
            campos_destino=(
                "unidade_educacional_id",
                "diretoria_regional_id",
            ),
        )
        self._notificar_analise_dre(
            solicitacao_id,
            analise,
            aprovador,
            template=self.template_aprovacao_gme_sme,
            assunto=(
                "Solicitação de manutenção escolar {codigo} "
                "APROVADA por GME/SME!"
            ),
            descricao="aprovação pela GME/SME",
            incluir_dre=True,
        )

    def notificar_reprovacao_gme_sme(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        reprovador: Usuario,
    ) -> None:
        """Avisa a UE e a DRE que a GME/SME reprovou a solicitação.

        Publica o evento da notificação interna e envia o e-mail a todos os
        usuários UE da unidade da solicitação e a todos os usuários DRE da
        diretoria regional. Sem destinatários
        com e-mail, apenas registra um aviso. Uma falha no envio é
        registrada e não interrompe o fluxo de quem reprovou.

        Args:
            solicitacao_id: Identificador da solicitação reprovada.
            analise: Dados da análise registrada pela GME/SME.
            reprovador: Usuário GME/SME responsável pela reprovação.
        """
        self._publicar_analise_dre(
            EventoWebhook.SOLICITACAO_REPROVADA_PELA_GME,
            solicitacao_id,
            reprovador,
            campos_destino=(
                "unidade_educacional_id",
                "diretoria_regional_id",
            ),
        )
        self._notificar_analise_dre(
            solicitacao_id,
            analise,
            reprovador,
            template=self.template_reprovacao_gme_sme,
            assunto=(
                "Solicitação de manutenção escolar nº {codigo} "
                "REPROVADA por GME/SME"
            ),
            descricao="reprovação pela GME/SME",
            incluir_dre=True,
        )

    def notificar_revisao_gme_sme(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        revisor: Usuario,
    ) -> None:
        """Avisa a DRE que a GME/SME pediu a revisão da solicitação.

        O e-mail é enviado a todos os usuários DRE da diretoria regional da
        solicitação. Sem destinatários com e-mail, apenas registra um aviso.
        Uma falha no envio é registrada e não interrompe o fluxo de quem
        solicitou a revisão.

        Args:
            solicitacao_id: Identificador da solicitação a ser revisada.
            analise: Dados da análise registrada pela GME/SME.
            revisor: Usuário GME/SME que solicitou a revisão.
        """
        self._publicar_analise_dre(
            EventoWebhook.SOLICITACAO_REVISAO_SOLICITADA_PELA_GME,
            solicitacao_id,
            revisor,
            campos_destino=("diretoria_regional_id",),
        )
        self._notificar_analise_dre(
            solicitacao_id,
            analise,
            revisor,
            template=self.template_revisao_gme_sme,
            assunto=(
                "Solicitação de manutenção escolar nº {codigo} "
                "com necessidade de REVISÃO"
            ),
            descricao="revisão pela GME/SME",
            incluir_dre=True,
            incluir_ue=False,
        )

    def _publicar_analise_dre(
        self,
        evento: EventoWebhook,
        solicitacao_id: int,
        responsavel: Usuario,
        campos_destino: tuple[str, ...] = ("unidade_educacional_id",),
    ) -> None:
        """Publica o evento da análise para a notificação interna.

        Uma falha na publicação é registrada e não impede o envio dos
        e-mails nem interrompe o fluxo de quem analisou.

        Args:
            evento: Evento da análise.
            solicitacao_id: Identificador da solicitação analisada.
            responsavel: Usuário responsável pela análise.
            campos_destino: Campos de ``obter_dados_notificacao`` que
                identificam quem é notificado: a unidade (padrão), a
                diretoria regional ou ambas.
        """
        dados = self.solicitacao_repository.obter_dados_notificacao(
            solicitacao_id
        )
        if dados is None:
            return
        try:
            self.webhook_service.publicar(
                evento,
                {
                    "solicitacao_uuid": str(dados["uuid"]),
                    "codigo": dados["codigo"],
                    **{campo: dados[campo] for campo in campos_destino},
                    "usuario_id": responsavel.id,
                    "usuario_nome": responsavel.nome,
                    "usuario_rf": _registro_funcional_do_usuario(responsavel),
                },
            )
        except Exception:
            logger.exception(
                "Erro ao publicar o webhook da solicitação '%s'.",
                dados["codigo"],
            )

    def _notificar_analise_dre(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        responsavel: Usuario,
        template: str,
        assunto: str,
        descricao: str,
        incluir_dre: bool = False,
        incluir_ue: bool = True,
    ) -> None:
        """Envia aos usuários o e-mail sobre a análise feita da solicitação.

        Cada usuário UE vinculado à unidade da solicitação e com e-mail
        cadastrado recebe uma mensagem própria (quando `incluir_ue` é
        verdadeiro), assim como os usuários DRE quando `incluir_dre` é
        verdadeiro. Uma falha no envio para um usuário é registrada e não
        impede o envio aos demais.

        Args:
            solicitacao_id: Identificador da solicitação analisada.
            analise: Dados da análise registrada.
            responsavel: Usuário responsável pela análise.
            template: Template do corpo do e-mail.
            assunto: Assunto do e-mail com o marcador `{codigo}`.
            descricao: Descrição da análise usada nos registros de log.
            incluir_dre: Indica se os usuários DRE também são notificados.
            incluir_ue: Indica se os usuários UE são notificados.
        """
        try:
            dados = self.solicitacao_repository.obter_dados_notificacao(
                solicitacao_id
            )
            usuarios = (
                self._listar_destinatarios(dados, incluir_dre, incluir_ue)
                if dados is not None
                else []
            )
        except Exception:
            logger.exception(
                "Falha ao consultar os dados e destinatários da notificação "
                f"da solicitação {solicitacao_id}."
            )
            raise
        if dados is None or not usuarios:
            logger.warning(
                "Nenhum usuário da UE com e-mail para a solicitação '%s'.",
                solicitacao_id,
            )
            return

        data_alteracao = timezone.localtime(analise["data_alteracao"])
        contexto_base = {
            "numero": dados["codigo"],
            "data_registro": timezone.localtime(dados["criado_em"]).strftime(
                FORMATO_DATA
            ),
            "tipo": TipoAtendimento(dados["tipo_atendimento"]).label,
            "unidade": dados["unidade"],
            "solicitante": dados["nome_solicitante"],
            "rf_solicitante": dados["rf_solicitante"],
            "analisador": responsavel.nome,
            "rf_analisador": responsavel.username,
            "data": data_alteracao.strftime(FORMATO_DATA),
            "hora": data_alteracao.strftime("%H:%M"),
            "observacoes": analise.get("observacoes") or "",
            "url": self._montar_url(dados["uuid"]),
        }
        for usuario in usuarios:
            contexto = {
                **contexto_base,
                "nome_destinatario": usuario["nome"],
                "rf_destinatario": usuario["rf"],
            }
            try:
                self.email_service.enviar(
                    assunto=assunto.format(codigo=dados["codigo"]),
                    template=template,
                    contexto=contexto,
                    destinatarios=[usuario["email"]],
                )
            except Exception:
                logger.exception(
                    "Erro ao enviar e-mail de %s da solicitação '%s' "
                    "para '%s'.",
                    descricao,
                    dados["codigo"],
                    usuario["email"],
                )

    def _listar_destinatarios(
        self, dados: dict[str, Any], incluir_dre: bool, incluir_ue: bool
    ) -> list[dict[str, Any]]:
        """Lista os destinatários da notificação da análise da solicitação.

        Args:
            dados: Dados da solicitação usados nas notificações.
            incluir_dre: Indica se os usuários DRE são notificados.
            incluir_ue: Indica se os usuários UE são notificados.

        Returns:
            Destinatários com `nome`, `email` e `rf`: os usuários UE da
            unidade da solicitação e, se solicitado, os usuários DRE da
            diretoria regional.
        """
        destinatarios: list[dict[str, Any]] = []
        if incluir_ue and dados["unidade_educacional_id"] is not None:
            destinatarios.extend(
                {"nome": u["nome"], "email": u["email"], "rf": u["username"]}
                for u in self.usuario_repository.listar_usuarios_ue(
                    dados["unidade_educacional_id"]
                )
            )
        if incluir_dre and dados["diretoria_regional_id"] is not None:
            destinatarios.extend(
                {
                    "nome": u["nome"],
                    "email": u["email"],
                    "rf": u["registro_funcional"],
                }
                for u in self.usuario_repository.listar_gestores_dre(
                    dados["diretoria_regional_id"]
                )
            )
        return destinatarios

    def notificar_envio_para_dre(
        self, solicitacao: dict[str, Any], solicitante: Usuario
    ) -> None:
        """Avisa a DRE sobre uma solicitação enviada para análise.

        Cria a notificação interna de cada usuário DRE da diretoria e envia
        o e-mail aos gestores. Uma falha na notificação interna é registrada
        e não impede o envio dos e-mails.

        Cada gestor com e-mail cadastrado recebe uma mensagem própria. Uma
        falha no envio para um gestor é registrada e não impede o envio aos
        demais nem interrompe o fluxo de quem enviou a solicitação.

        Args:
            solicitacao: Dados da solicitação enviada.
            solicitante: Usuário da UE que enviou a solicitação.
        """
        try:
            self.webhook_service.publicar(
                EventoWebhook.SOLICITACAO_ENVIADA_PARA_DRE,
                {
                    "solicitacao_uuid": str(solicitacao["uuid"]),
                    "codigo": solicitacao["codigo"],
                    "diretoria_regional_id": (
                        solicitacao[
                            "unidade_educacional"
                        ].diretoria_regional_id
                    ),
                    "usuario_id": solicitante.id,
                    "usuario_nome": solicitante.nome,
                    "usuario_rf": _registro_funcional_do_usuario(solicitante),
                },
            )
        except Exception:
            logger.exception(
                "Erro ao publicar o webhook da solicitação '%s'.",
                solicitacao["codigo"],
            )
        unidade = solicitacao["unidade_educacional"]
        gestores = self.usuario_repository.listar_gestores_dre(
            unidade.diretoria_regional_id
        )
        if not gestores:
            logger.warning(
                "Nenhum gestor de DRE com e-mail para a solicitação '%s'.",
                solicitacao["codigo"],
            )
            return

        tipo = TipoAtendimento(solicitacao["tipo_atendimento"]).label
        assunto = (
            "Nova Solicitação de Manutenção Escolar "
            f"nº {solicitacao['codigo']} - {tipo}"
        )
        data_envio = timezone.localtime(solicitacao["data_envio"])
        for gestor in gestores:
            contexto = {
                "nome_responsavel": gestor["nome"],
                "rf_responsavel": gestor["registro_funcional"],
                "numero": solicitacao["codigo"],
                "tipo": tipo,
                "unidade": unidade.nome,
                "solicitante": solicitante.nome,
                "rf_solicitante": solicitante.registro_funcional,
                "data": data_envio.strftime(FORMATO_DATA),
                "hora": data_envio.strftime("%H:%M"),
                "url": self._montar_url(solicitacao["uuid"]),
            }
            try:
                self.email_service.enviar(
                    assunto=assunto,
                    template=self.template_envio_dre,
                    contexto=contexto,
                    destinatarios=[gestor["email"]],
                )
            except Exception:
                logger.exception(
                    "Erro ao enviar e-mail da solicitação '%s' para '%s'.",
                    solicitacao["codigo"],
                    gestor["email"],
                )

    def notificar_envio_para_gme(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        remetente: Usuario,
    ) -> None:
        """Avisa os usuários GME/SME sobre uma solicitação enviada à análise.

        Publica o evento da notificação interna e envia o e-mail. Uma falha
        na publicação é registrada e não impede o envio dos e-mails.

        Cada usuário GME/SME ativo com e-mail cadastrado recebe uma mensagem
        própria. Uma falha no envio para um usuário é registrada e não impede
        o envio aos demais nem interrompe o fluxo de quem aprovou.

        Args:
            solicitacao_id: Identificador da solicitação enviada à GME/SME.
            analise: Dados da análise registrada pela DRE.
            remetente: Usuário DRE que enviou a solicitação à GME/SME.
        """
        self._publicar_analise_dre(
            EventoWebhook.SOLICITACAO_ENVIADA_PARA_GME,
            solicitacao_id,
            remetente,
        )
        dados = self.solicitacao_repository.obter_dados_notificacao(
            solicitacao_id
        )
        usuarios = (
            self.usuario_repository.listar_usuarios_gme_sme()
            if dados is not None
            else []
        )
        if dados is None or not usuarios:
            logger.warning(
                "Nenhum usuário GME/SME com e-mail para a solicitação '%s'.",
                solicitacao_id,
            )
            return

        tipo = TipoAtendimento(dados["tipo_atendimento"]).label
        assunto = (
            "Nova Solicitação de Manutenção Escolar "
            f"nº {dados['codigo']} - {tipo}"
        )
        data_registro = timezone.localtime(dados["criado_em"])
        data_envio = timezone.localtime(analise["data_alteracao"])
        contexto_base = {
            "numero": dados["codigo"],
            "tipo": tipo,
            "dre": dados["dre"],
            "unidade": dados["unidade"],
            "solicitante": dados["nome_solicitante"],
            "rf_solicitante": dados["rf_solicitante"],
            "data_registro": data_registro.strftime(FORMATO_DATA),
            "hora_registro": data_registro.strftime("%H:%M"),
            "data_envio": data_envio.strftime(FORMATO_DATA),
            "hora_envio": data_envio.strftime("%H:%M"),
            "url": self._montar_url(dados["uuid"]),
        }
        for usuario in usuarios:
            contexto = {
                **contexto_base,
                "nome_destinatario": usuario["nome"],
                "rf_destinatario": usuario["registro_funcional"],
            }
            try:
                self.email_service.enviar(
                    assunto=assunto,
                    template=self.template_envio_gme,
                    contexto=contexto,
                    destinatarios=[usuario["email"]],
                )
            except Exception:
                logger.exception(
                    "Erro ao enviar e-mail de envio para GME da solicitação "
                    "'%s' para '%s'.",
                    dados["codigo"],
                    usuario["email"],
                )

    @staticmethod
    def _montar_url(uuid: object) -> str:
        """Monta o link de visualização da solicitação no frontend."""
        base = (settings.FRONTEND_URL or "").rstrip("/")
        return base + ROTA_VISUALIZAR_SOLICITACAO.format(uuid=uuid)
