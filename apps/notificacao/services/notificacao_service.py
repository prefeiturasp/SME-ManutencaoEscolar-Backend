"""Serviço de notificações internas do sistema."""

from typing import Any
from uuid import UUID

from django.db.models import QuerySet

from apps.notificacao.constants import (
    MSG_ACESSAR_SOLICITACAO,
    MSG_ACESSAR_SOLICITACAO_PARA_ANALISE,
    MSG_CONFERIR_SOLICITACAO,
    MSG_DETALHE_SOLICITACAO_DEVOLVIDA_PARA_REVISAO,
    MSG_DETALHE_SOLICITACAO_REVISAO_SOLICITADA_PELA_GME,
    MSG_SOLICITACAO_APROVADA_PELA_DRE,
    MSG_SOLICITACAO_APROVADA_PELA_GME,
    MSG_SOLICITACAO_DEVOLVIDA_PARA_REVISAO,
    MSG_SOLICITACAO_ENVIADA_PARA_ANALISE,
    MSG_SOLICITACAO_ENVIADA_PARA_GME,
    MSG_SOLICITACAO_ENVIADA_PARA_SUA_ANALISE,
    MSG_SOLICITACAO_REPROVADA_PELA_DRE,
    MSG_SOLICITACAO_REPROVADA_PELA_GME,
    MSG_SOLICITACAO_REVISAO_SOLICITADA_PELA_GME,
    CategoriaNotificacao,
    TipoNotificacao,
)
from apps.notificacao.models import Notificacao
from apps.notificacao.repository.notificacao_repository import (
    NotificacaoRepository,
)
from apps.usuarios.models import Usuario
from apps.usuarios.repository.usuario_repository import UsuarioRepository


class NotificacaoService:
    """Cria e consulta as notificações internas dos usuários."""

    def __init__(
        self,
        repository: NotificacaoRepository | None = None,
        usuario_repository: type[UsuarioRepository] | None = None,
    ) -> None:
        """Inicializa o serviço com suas dependências.

        Args:
            repository: Repositório de notificações.
            usuario_repository: Repositório de usuários.
        """
        self.repository = repository or NotificacaoRepository()
        self.usuario_repository = usuario_repository or UsuarioRepository

    def listar_por_usuario(self, usuario: Usuario | None) -> QuerySet:
        """Lista as notificações do usuário.

        Args:
            usuario: Destinatário das notificações.

        Returns:
            Queryset com as notificações do usuário.
        """
        return self.repository.listar_por_usuario(usuario)

    def abrir(
        self, usuario: Usuario | None, uuid: UUID | str
    ) -> Notificacao | None:
        """Busca a notificação do usuário e a marca como lida.

        Args:
            usuario: Destinatário da notificação.
            uuid: UUID da notificação.

        Returns:
            A notificação lida ou ``None`` se não existir para o usuário.
        """
        notificacao = self.repository.obter_por_uuid(usuario, uuid)
        if notificacao is None:
            return None
        return self.repository.marcar_como_lida(notificacao)

    def contar_nao_lidas(self, usuario: Usuario | None) -> int:
        """Conta as notificações não lidas do usuário.

        Args:
            usuario: Destinatário das notificações.

        Returns:
            Quantidade de notificações não lidas.
        """
        return self.repository.contar_nao_lidas(usuario)

    def marcar_como_lidas(
        self, usuario: Usuario | None, uuids: list[UUID]
    ) -> int:
        """Marca como lidas as notificações selecionadas pelo usuário.

        Args:
            usuario: Destinatário das notificações.
            uuids: UUIDs das notificações selecionadas.

        Returns:
            Quantidade de notificações que passaram a ser lidas.
        """
        return self.repository.marcar_varias_como_lidas(usuario, uuids)

    def excluir(self, usuario: Usuario | None, uuids: list[UUID]) -> int:
        """Exclui as notificações selecionadas pelo usuário.

        Args:
            usuario: Destinatário das notificações.
            uuids: UUIDs das notificações selecionadas.

        Returns:
            Quantidade de notificações excluídas.
        """
        return self.repository.excluir_varias(usuario, uuids)

    def notificar_envio_para_dre(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários da DRE sobre uma solicitação enviada para análise.

        Todo usuário DRE ativo da diretoria regional da unidade recebe a
        notificação, mesmo sem e-mail cadastrado.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo``,
                ``diretoria_regional_id`` e o usuário (``usuario_id``,
                ``usuario_nome`` e ``usuario_rf``) que enviou a solicitação.

        Returns:
            As notificações criadas.
        """
        destinatarios = self.usuario_repository.listar_ids_usuarios_dre(
            dados["diretoria_regional_id"]
        )
        titulo = MSG_SOLICITACAO_ENVIADA_PARA_ANALISE.format(
            nome=dados["usuario_nome"],
            rf=dados["usuario_rf"],
            codigo=dados["codigo"],
        )
        return self._criar_para(
            destinatarios, evento_id, dados, titulo, MSG_CONFERIR_SOLICITACAO
        )

    def notificar_aprovacao_dre(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários da UE que a DRE aprovou a solicitação.

        Todo usuário UE ativo vinculado à unidade da solicitação recebe a
        notificação, mesmo sem e-mail cadastrado.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo``,
                ``unidade_educacional_id`` e o usuário DRE (``usuario_id``,
                ``usuario_nome`` e ``usuario_rf``) que aprovou.

        Returns:
            As notificações criadas.
        """
        return self._notificar_ue(
            evento_id,
            dados,
            MSG_SOLICITACAO_APROVADA_PELA_DRE,
            MSG_ACESSAR_SOLICITACAO,
        )

    def notificar_reprovacao_dre(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários da UE que a DRE reprovou a solicitação.

        Todo usuário UE ativo vinculado à unidade da solicitação recebe a
        notificação, mesmo sem e-mail cadastrado.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo``,
                ``unidade_educacional_id`` e o usuário DRE (``usuario_id``,
                ``usuario_nome`` e ``usuario_rf``) que reprovou.

        Returns:
            As notificações criadas.
        """
        return self._notificar_ue(
            evento_id,
            dados,
            MSG_SOLICITACAO_REPROVADA_PELA_DRE,
            MSG_ACESSAR_SOLICITACAO_PARA_ANALISE,
        )

    def notificar_devolucao_para_revisao(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários da UE que a DRE devolveu a solicitação.

        Todo usuário UE ativo vinculado à unidade da solicitação recebe a
        notificação, mesmo sem e-mail cadastrado.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo``,
                ``unidade_educacional_id`` e o usuário DRE (``usuario_id``,
                ``usuario_nome`` e ``usuario_rf``) que pediu a revisão.

        Returns:
            As notificações criadas.
        """
        return self._notificar_ue(
            evento_id,
            dados,
            MSG_SOLICITACAO_DEVOLVIDA_PARA_REVISAO,
            MSG_ACESSAR_SOLICITACAO_PARA_ANALISE,
            MSG_DETALHE_SOLICITACAO_DEVOLVIDA_PARA_REVISAO,
        )

    def _notificar_ue(
        self,
        evento_id: UUID,
        dados: dict[str, Any],
        modelo_titulo: str,
        complemento: str,
        modelo_mensagem: str | None = None,
    ) -> list[Notificacao]:
        """Notifica os usuários UE da unidade sobre uma análise da DRE.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento da análise.
            modelo_titulo: Título com os marcadores ``{nome}``, ``{rf}`` e
                ``{codigo}``.
            complemento: Texto com o link AQUI, que segue o texto da
                mensagem.
            modelo_mensagem: Texto da mensagem, com os mesmos marcadores do
                título. Sem ele, a mensagem repete o título.

        Returns:
            As notificações criadas.
        """
        destinatarios = self.usuario_repository.listar_ids_usuarios_ue(
            dados["unidade_educacional_id"]
        )
        valores = {
            "nome": dados["usuario_nome"],
            "rf": dados["usuario_rf"],
            "codigo": dados["codigo"],
        }
        titulo = modelo_titulo.format(**valores)
        mensagem = (modelo_mensagem or modelo_titulo).format(**valores)
        return self._criar_para(
            destinatarios,
            evento_id,
            dados,
            titulo,
            f"{mensagem} {complemento}",
        )

    def notificar_aprovacao_pela_gme_sme(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários UE e DRE que a GME/SME aprovou a solicitação.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo``,
                ``unidade_educacional_id``, ``diretoria_regional_id`` (os
                dois podem ser nulos) e o usuário GME/SME (``usuario_id``,
                ``usuario_nome`` e ``usuario_rf``) que aprovou.

        Returns:
            As notificações criadas.
        """
        return self._notificar_ue_e_dre(
            evento_id, dados, MSG_SOLICITACAO_APROVADA_PELA_GME
        )

    def notificar_reprovacao_pela_gme_sme(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários UE e DRE que a GME/SME reprovou a solicitação.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo``,
                ``unidade_educacional_id``, ``diretoria_regional_id`` (os
                dois podem ser nulos) e o usuário GME/SME (``usuario_id``,
                ``usuario_nome`` e ``usuario_rf``) que reprovou.

        Returns:
            As notificações criadas.
        """
        return self._notificar_ue_e_dre(
            evento_id, dados, MSG_SOLICITACAO_REPROVADA_PELA_GME
        )

    def _notificar_ue_e_dre(
        self, evento_id: UUID, dados: dict[str, Any], modelo: str
    ) -> list[Notificacao]:
        """Notifica os usuários UE e DRE sobre uma análise da GME/SME.

        Todo usuário ativo da unidade e da diretoria regional da solicitação
        recebe a notificação, mesmo sem e-mail cadastrado. Quando a
        solicitação não tem unidade (ou diretoria), só o outro lado é
        notificado.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento da análise.
            modelo: Texto com os marcadores ``{nome}``, ``{rf}`` e
                ``{codigo}``, usado no título e na mensagem.

        Returns:
            As notificações criadas.
        """
        destinatarios: list[int] = []
        if dados["unidade_educacional_id"] is not None:
            destinatarios += self.usuario_repository.listar_ids_usuarios_ue(
                dados["unidade_educacional_id"]
            )
        if dados["diretoria_regional_id"] is not None:
            destinatarios += self.usuario_repository.listar_ids_usuarios_dre(
                dados["diretoria_regional_id"]
            )
        mensagem = modelo.format(
            nome=dados["usuario_nome"],
            rf=dados["usuario_rf"],
            codigo=dados["codigo"],
        )
        return self._criar_para(
            destinatarios,
            evento_id,
            dados,
            mensagem,
            f"{mensagem} {MSG_ACESSAR_SOLICITACAO_PARA_ANALISE}",
        )

    def notificar_revisao_pela_gme_sme(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários da DRE que a GME/SME pediu a revisão.

        Todo usuário DRE ativo da diretoria regional da solicitação recebe a
        notificação, mesmo sem e-mail cadastrado.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo``,
                ``diretoria_regional_id`` e o usuário GME/SME
                (``usuario_id``, ``usuario_nome`` e ``usuario_rf``) que
                pediu a revisão.

        Returns:
            As notificações criadas.
        """
        campos = {
            "nome": dados["usuario_nome"],
            "rf": dados["usuario_rf"],
            "codigo": dados["codigo"],
        }
        mensagem = MSG_DETALHE_SOLICITACAO_REVISAO_SOLICITADA_PELA_GME.format(
            **campos
        )
        return self._criar_para(
            self.usuario_repository.listar_ids_usuarios_dre(
                dados["diretoria_regional_id"]
            ),
            evento_id,
            dados,
            MSG_SOLICITACAO_REVISAO_SOLICITADA_PELA_GME.format(**campos),
            f"{mensagem} {MSG_ACESSAR_SOLICITACAO_PARA_ANALISE}",
        )

    def notificar_envio_para_gme_sme(
        self, evento_id: UUID, dados: dict[str, Any]
    ) -> list[Notificacao]:
        """Avisa os usuários GME/SME sobre uma solicitação enviada pela DRE.

        Todo usuário GME/SME ativo recebe a notificação, mesmo sem e-mail
        cadastrado.

        Args:
            evento_id: Identificador do evento que originou a notificação.
            dados: Dados do evento: ``solicitacao_uuid``, ``codigo`` e o
                usuário DRE (``usuario_id``, ``usuario_nome`` e
                ``usuario_rf``) que enviou a solicitação.

        Returns:
            As notificações criadas.
        """
        campos = {
            "nome": dados["usuario_nome"],
            "rf": dados["usuario_rf"],
            "codigo": dados["codigo"],
        }
        mensagem = MSG_SOLICITACAO_ENVIADA_PARA_SUA_ANALISE.format(**campos)
        return self._criar_para(
            self.usuario_repository.listar_ids_usuarios_gme_sme(),
            evento_id,
            dados,
            MSG_SOLICITACAO_ENVIADA_PARA_GME.format(**campos),
            f"{mensagem} {MSG_ACESSAR_SOLICITACAO_PARA_ANALISE}",
        )

    def _criar_para(
        self,
        destinatarios: list[int],
        evento_id: UUID,
        dados: dict[str, Any],
        titulo: str,
        mensagem: str,
    ) -> list[Notificacao]:
        """Cria a notificação de um evento para cada destinatário.

        Args:
            destinatarios: IDs dos usuários que serão notificados.
            evento_id: Identificador do evento, usado para não duplicar.
            dados: Dados do evento.
            titulo: Título da notificação.
            mensagem: Mensagem exibida nos detalhes da notificação.

        Returns:
            As notificações criadas.
        """
        return self.repository.criar_varias(
            [
                {
                    "destinatario_id": destinatario_id,
                    "tipo": TipoNotificacao.SOLICITACAO_MANUTENCAO,
                    "categoria": CategoriaNotificacao.AVISO,
                    "titulo": titulo,
                    "mensagem": mensagem,
                    "solicitacao_manutencao_uuid": dados["solicitacao_uuid"],
                    "criado_por_id": dados.get("usuario_id"),
                    "evento_uuid": evento_id,
                }
                for destinatario_id in destinatarios
            ],
            ignorar_duplicadas=True,
        )
