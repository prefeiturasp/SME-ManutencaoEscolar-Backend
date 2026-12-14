"""Repositório de notificações."""

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError
from django.db.models import QuerySet
from django.utils import timezone

from apps.notificacao.models import Notificacao
from apps.usuarios.models import Usuario


class NotificacaoRepository:
    """Gerencia a persistência das notificações."""

    model = Notificacao

    def listar_por_usuario(self, usuario: Usuario | None) -> QuerySet:
        """Lista as notificações do usuário, das mais recentes às antigas.

        Args:
            usuario: Destinatário das notificações.

        Returns:
            Queryset com as notificações do usuário, vazio se ele não
            estiver identificado.
        """
        if usuario is None:
            return self.model.objects.none()
        return self.model.objects.filter(destinatario=usuario)

    def obter_por_uuid(
        self, usuario: Usuario | None, uuid: UUID | str
    ) -> Notificacao | None:
        """Busca uma notificação do usuário pelo UUID.

        Args:
            usuario: Destinatário da notificação.
            uuid: UUID da notificação.

        Returns:
            A notificação ou ``None`` se não existir para o usuário.
        """
        try:
            return self.listar_por_usuario(usuario).filter(uuid=uuid).first()
        except (ValueError, ValidationError):
            return None

    def contar_nao_lidas(self, usuario: Usuario | None) -> int:
        """Conta as notificações ainda não lidas do usuário.

        Args:
            usuario: Destinatário das notificações.

        Returns:
            Quantidade de notificações não lidas.
        """
        return self.listar_por_usuario(usuario).filter(lida=False).count()

    def marcar_como_lida(self, notificacao: Notificacao) -> Notificacao:
        """Marca a notificação como lida, preservando a primeira leitura.

        Args:
            notificacao: Notificação aberta pelo destinatário.

        Returns:
            A notificação atualizada.
        """
        if notificacao.lida:
            return notificacao
        notificacao.lida = True
        notificacao.lida_em = timezone.now()
        notificacao.save(update_fields=["lida", "lida_em", "atualizado_em"])
        return notificacao

    def marcar_varias_como_lidas(
        self, usuario: Usuario | None, uuids: list[UUID]
    ) -> int:
        """Marca como lidas as notificações do usuário ainda não lidas.

        Notificações de outros usuários e UUIDs desconhecidos são ignorados.

        Args:
            usuario: Destinatário das notificações.
            uuids: UUIDs das notificações selecionadas.

        Returns:
            Quantidade de notificações que passaram a ser lidas.
        """
        agora = timezone.now()
        return (
            self.listar_por_usuario(usuario)
            .filter(uuid__in=uuids, lida=False)
            .update(
                lida=True,
                lida_em=agora,
                atualizado_em=agora,
                atualizado_por=usuario,
            )
        )

    def excluir_varias(
        self, usuario: Usuario | None, uuids: list[UUID]
    ) -> int:
        """Exclui logicamente as notificações selecionadas do usuário.

        Notificações de outros usuários e UUIDs desconhecidos são ignorados.

        Args:
            usuario: Destinatário das notificações.
            uuids: UUIDs das notificações selecionadas.

        Returns:
            Quantidade de notificações excluídas.
        """
        agora = timezone.now()
        return (
            self.listar_por_usuario(usuario)
            .filter(uuid__in=uuids)
            .update(deletado_em=agora, deletado_por=usuario)
        )

    def criar_varias(
        self,
        dados: list[dict[str, Any]],
        ignorar_duplicadas: bool = False,
    ) -> list[Notificacao]:
        """Cria várias notificações de uma só vez.

        Args:
            dados: Campos de cada notificação a criar.
            ignorar_duplicadas: Quando verdadeiro, ignora as notificações
                que violam a unicidade de destinatário e evento, o que torna
                idempotente o reprocessamento de um mesmo evento.

        Returns:
            As notificações enviadas para criação. Quando duplicadas são
            ignoradas, o banco pode não preencher o identificador delas.
        """
        return self.model.objects.bulk_create(
            [self.model(**item) for item in dados],
            ignore_conflicts=ignorar_duplicadas,
        )
