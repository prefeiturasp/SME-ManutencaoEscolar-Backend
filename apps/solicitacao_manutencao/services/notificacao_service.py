"""Notificações por e-mail das solicitações de manutenção."""

import logging
from typing import Any

from django.conf import settings
from django.utils import timezone

from apps.core.services.email_service import EmailService
from apps.solicitacao_manutencao.constants import (
    ROTA_VISUALIZAR_SOLICITACAO,
    TipoAtendimento,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    SolicitacaoManutencaoBaseRepository,
)
from apps.usuarios.models import Usuario
from apps.usuarios.repository.usuario_repository import UsuarioRepository

logger = logging.getLogger(__name__)

FORMATO_DATA = "%d/%m/%Y"


class NotificacaoSolicitacaoService:
    """Envia e-mails sobre o andamento das solicitações de manutenção."""

    template_envio_dre = "solicitacao_manutencao/solicitacao_enviada_dre.html"
    template_aprovacao_dre = (
        "solicitacao_manutencao/solicitacao_aprovada_dre.html"
    )

    def __init__(
        self,
        usuario_repository: type[UsuarioRepository] | None = None,
        email_service: type[EmailService] | None = None,
        solicitacao_repository: (
            SolicitacaoManutencaoBaseRepository | None
        ) = None,
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            usuario_repository: Repositório de usuários.
            email_service: Serviço de envio de e-mails.
            solicitacao_repository: Repositório de solicitações.
        """
        self.usuario_repository = usuario_repository or UsuarioRepository
        self.email_service = email_service or EmailService
        self.solicitacao_repository = (
            solicitacao_repository or SolicitacaoManutencaoBaseRepository()
        )

    def notificar_aprovacao_dre(
        self,
        solicitacao_id: int,
        analise: dict[str, Any],
        aprovador: Usuario,
    ) -> None:
        """Avisa o usuário UE que a DRE aprovou sua solicitação.

        O e-mail é enviado ao usuário que registrou a solicitação. Sem
        e-mail cadastrado, apenas registra um aviso. Uma falha no envio é
        registrada e não interrompe o fluxo de quem aprovou.

        Args:
            solicitacao_id: Identificador da solicitação aprovada.
            analise: Dados da análise registrada pela DRE.
            aprovador: Usuário DRE responsável pela aprovação.
        """
        dados = self.solicitacao_repository.obter_dados_notificacao(
            solicitacao_id
        )
        if dados is None or not (dados["email_solicitante"] or "").strip():
            logger.warning(
                "Solicitante sem e-mail para a solicitação '%s'.",
                solicitacao_id,
            )
            return

        data_alteracao = timezone.localtime(analise["data_alteracao"])
        contexto = {
            "nome_responsavel": dados["nome_solicitante"],
            "rf_responsavel": dados["rf_solicitante"],
            "numero": dados["codigo"],
            "data_registro": timezone.localtime(dados["criado_em"]).strftime(
                FORMATO_DATA
            ),
            "tipo": TipoAtendimento(dados["tipo_atendimento"]).label,
            "unidade": dados["unidade"],
            "solicitante": dados["nome_solicitante"],
            "rf_solicitante": dados["rf_solicitante"],
            "aprovador": aprovador.nome,
            "rf_aprovador": aprovador.username,
            "data": data_alteracao.strftime(FORMATO_DATA),
            "hora": data_alteracao.strftime("%H:%M"),
            "observacoes": analise.get("observacoes") or "",
            "url": self._montar_url(dados["uuid"]),
        }
        try:
            self.email_service.enviar(
                assunto=(
                    f"Solicitação de manutenção escolar {dados['codigo']} "
                    "APROVADA!"
                ),
                template=self.template_aprovacao_dre,
                contexto=contexto,
                destinatarios=[dados["email_solicitante"]],
            )
        except Exception:
            logger.exception(
                "Erro ao enviar e-mail de aprovação da solicitação '%s'.",
                dados["codigo"],
            )

    def notificar_envio_para_dre(
        self, solicitacao: dict[str, Any], solicitante: Usuario
    ) -> None:
        """Avisa os gestores da DRE sobre uma solicitação enviada para análise.

        Cada gestor com e-mail cadastrado recebe uma mensagem própria. Uma
        falha no envio para um gestor é registrada e não impede o envio aos
        demais nem interrompe o fluxo de quem enviou a solicitação.

        Args:
            solicitacao: Dados da solicitação enviada.
            solicitante: Usuário da UE que enviou a solicitação.
        """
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

    @staticmethod
    def _montar_url(uuid: object) -> str:
        """Monta o link de visualização da solicitação no frontend."""
        base = (settings.FRONTEND_URL or "").rstrip("/")
        return base + ROTA_VISUALIZAR_SOLICITACAO.format(uuid=uuid)
