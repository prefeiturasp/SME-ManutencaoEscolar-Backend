"""Serviço de notificações internas do sistema."""

from typing import Any
from uuid import UUID

from django.db.models import QuerySet

from apps.notificacao.constants import (
    MSG_CONFERIR_SOLICITACAO,
    MSG_SOLICITACAO_ENVIADA_PARA_ANALISE,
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
        self, solicitacao: dict[str, Any], solicitante: Usuario
    ) -> list[Notificacao]:
        """Avisa os usuários da DRE sobre uma solicitação enviada para análise.

        Todo usuário DRE ativo da diretoria regional da unidade recebe a
        notificação, mesmo sem e-mail cadastrado.

        Args:
            solicitacao: Dados da solicitação enviada.
            solicitante: Usuário da UE que enviou a solicitação.

        Returns:
            As notificações criadas.
        """
        unidade = solicitacao["unidade_educacional"]
        destinatarios = self.usuario_repository.listar_ids_usuarios_dre(
            unidade.diretoria_regional_id
        )
        titulo = MSG_SOLICITACAO_ENVIADA_PARA_ANALISE.format(
            nome=solicitante.nome,
            rf=solicitante.registro_funcional or "",
            codigo=solicitacao["codigo"],
        )
        return self.repository.criar_varias(
            [
                {
                    "destinatario_id": destinatario_id,
                    "tipo": TipoNotificacao.SOLICITACAO_MANUTENCAO,
                    "categoria": CategoriaNotificacao.AVISO,
                    "titulo": titulo,
                    "mensagem": MSG_CONFERIR_SOLICITACAO,
                    "solicitacao_manutencao_uuid": solicitacao["uuid"],
                    "criado_por": solicitante,
                }
                for destinatario_id in destinatarios
            ]
        )
