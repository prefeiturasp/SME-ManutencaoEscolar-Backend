"""Repositórios do domínio de solicitações de manutenção."""

from collections.abc import Iterable
from functools import partial
from typing import Any, cast
from uuid import UUID

from django.db import transaction
from django.db.models import QuerySet

from apps.solicitacao_manutencao.models import (
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    ArquivoServicoManutencaoBaseRepository,
    ServicoManutencaoBaseRepository,
    SolicitacaoManutencaoBaseRepository,
)
from apps.usuarios.models import Usuario


class SolicitacaoManutencaoUeRepository(SolicitacaoManutencaoBaseRepository):
    """Gerencia a persistência de solicitações de manutenção."""

    def listar_por_usuario(
        self, usuario: Usuario | None
    ) -> QuerySet[SolicitacaoManutencao, dict[str, Any]]:
        """Lista solicitações visíveis ao usuário.

        Args:
            usuario: Usuário responsável pelas solicitações.
        Returns:
            Queryset de dicionários com dados resumidos.
        """
        filtros: dict[str, Any] = {}
        if usuario is None:
            queryset = self.model.objects.none()
        elif usuario.username:
            filtros.update(
                {
                    "unidade_educacional__historico_responsaveis__ativo": True,
                    "unidade_educacional__historico_responsaveis__responsavel__"
                    "registro_funcional": usuario.username,
                }
            )
            queryset = self.model.objects.filter(**filtros)
        else:
            queryset = self.model.objects.none()

        return cast(
            QuerySet[SolicitacaoManutencao, dict[str, Any]],
            queryset.values(*self.campos_listagem),
        )

    def criar(self, dados: dict[str, Any], usuario: Usuario) -> dict[str, Any]:
        """Cria uma solicitação de manutenção.

        Args:
            dados: Dados da solicitação.
            usuario: Usuário responsável pelo cadastro.

        Returns:
            Dicionário com os dados da solicitação criada.
        """
        solicitacao = self.model.objects.create(**dados, criado_por=usuario)
        self.registrar_situacao(solicitacao.id, solicitacao.situacao, usuario)
        return self._serializar(solicitacao)

    def atualizar(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Atualiza uma solicitação de manutenção.

        Args:
            solicitacao: Instância da solicitação a atualizar.
            dados: Campos da solicitação já validados.
            usuario: Usuário responsável pela atualização.

        Returns:
            Dados atualizados da solicitação.
        """
        self._atualizar_campos(solicitacao, dados, usuario)
        dados_atualizados = self.model.objects.get(pk=solicitacao["id"])
        if dados_atualizados.situacao != solicitacao.get("situacao"):
            self.registrar_situacao(
                solicitacao["id"], dados_atualizados.situacao, usuario
            )
        return self._serializar(dados_atualizados)

    @transaction.atomic
    def deletar(
        self, solicitacao_id: int, usuario: Usuario
    ) -> None:
        """Exclui logicamente a solicitação e seus registros associados.

        Args:
            solicitacao_id: Identificador da solicitação a excluir.
            usuario: Usuário responsável pela exclusão.
        """
        solicitacao = self.model.objects.get(pk=solicitacao_id)
        servicos = solicitacao.servicos_manutencao.all()

        for servico in servicos:
            fotos = servico.fotos.all()
            for foto in fotos:
                transaction.on_commit(partial(foto.arquivo.delete, save=False))
                foto.soft_delete(usuario=usuario)

            servico.soft_delete(usuario=usuario)

        for historico in solicitacao.analises_solicitacao.all():
            historico.soft_delete(usuario=usuario)

        solicitacao.soft_delete(usuario=usuario)

    def obter_ultimo_codigo(self) -> dict[str, str]:
        """Consulta o maior código de solicitação persistido.

        Returns:
            Dicionário com o maior código encontrado ou vazio quando não houver
            registros.
        """
        resultado = (
            self.model.dm_objects.order_by("-codigo").values("codigo").first()
        )
        return {"codigo": resultado["codigo"]} if resultado else {}

    def _serializar(
        self, solicitacao: SolicitacaoManutencao | dict[str, Any]
    ) -> dict[str, Any]:
        """Serializa uma solicitação de manutenção.

        Args:
            solicitacao: Instância ou dados da solicitação.

        Returns:
            Dicionário com os dados da solicitação.
        """
        if isinstance(solicitacao, dict):
            return {
                "id": solicitacao["id"],
                "uuid": str(solicitacao["uuid"]),
                "codigo": solicitacao["codigo"],
                "tipo_atendimento": solicitacao["tipo_atendimento"],
                "informacoes_adicionais": solicitacao[
                    "informacoes_adicionais"
                ],
                "unidade_educacional": solicitacao["unidade_educacional_id"],
                "situacao": solicitacao["situacao"],
                "data_envio": solicitacao["data_envio"],
                "fase": solicitacao["fase"],
                "criado_por": solicitacao["criado_por_id"],
                "criado_em": solicitacao["criado_em"],
            }
        return {
            "id": solicitacao.id,
            "uuid": str(solicitacao.uuid),
            "codigo": solicitacao.codigo,
            "tipo_atendimento": solicitacao.tipo_atendimento,
            "informacoes_adicionais": solicitacao.informacoes_adicionais,
            "unidade_educacional": solicitacao.unidade_educacional,
            "situacao": solicitacao.situacao,
            "data_envio": solicitacao.data_envio,
            "fase": solicitacao.fase,
            "criado_por": solicitacao.criado_por,
            "criado_em": solicitacao.criado_em,
        }


class ServicoManutencaoUeRepository(ServicoManutencaoBaseRepository):
    """Gerencia a persistência de serviços de manutenção."""

    def criar(
        self,
        dados: dict[str, Any],
        solicitacao_id: int,
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Cria um serviço associado a uma solicitação.

        Args:
            dados: Dados do serviço de manutenção.
            solicitacao_id: ID da solicitação à qual o serviço
                pertence.
            usuario: Usuário responsável pelo cadastro.

        Returns:
            Dicionário com os dados do serviço de manutenção criado.
        """
        servico = self.model(
            **dados,
            solicitacao_manutencao_id=solicitacao_id,
            criado_por=usuario,
        )
        servico.full_clean()
        servico.save()
        return self._serializar(servico)

    def atualizar(
        self,
        servico: dict[str, Any],
        dados: dict[str, Any],
    ) -> dict[str, Any]:
        """Atualiza um serviço e retorna seus dados serializados.

        Args:
            servico: Serviço serializado a atualizar.
            dados: Campos atualizados.

        Returns:
            Serviço atualizado em formato de dicionário.
        """
        instancia = self.model.objects.get(pk=servico["id"])
        for campo, valor in dados.items():
            setattr(instancia, campo, valor)
        instancia.full_clean()
        instancia.save()
        return self._serializar(instancia)

    def remover(self, servico_id: int, usuario: Usuario) -> None:
        """Remove logicamente um serviço de manutenção.

        Args:
            servico_id: ID do serviço a ser removido.
            usuario: Usuário responsável pela remoção.
        """
        instancia = self.model.objects.get(pk=servico_id)
        instancia.soft_delete(usuario=usuario)


class ArquivoServicoManutencaoUeRepository(
    ArquivoServicoManutencaoBaseRepository
):
    """Gerencia a persistência de arquivos de serviços de manutenção."""

    def criar(
        self,
        dados: dict[str, Any],
        servico_id: int,
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Cria um arquivo associado a um serviço de manutenção.

        Args:
            dados: Dados do arquivo.
            servico_id: Identificador do serviço ao qual o arquivo pertence.
            usuario: Usuário responsável pelo cadastro.

        Returns:
            Dicionário com os dados do arquivo do serviço criado.
        """
        arquivo = self.model.objects.create(
            servico_manutencao_id=servico_id,
            criado_por=usuario,
            **dados,
        )
        return self.serializar(arquivo)

    @transaction.atomic
    def excluir_nao_preservados(
        self,
        servico_id: int,
        uuids_preservados: Iterable[str | UUID],
    ) -> None:
        """Exclui os registros e remove os arquivos após o commit.

        Args:
            servico_id: ID do serviço dono dos arquivos.
            uuids_preservados: UUIDs dos arquivos que devem permanecer
                ativos.

        """
        arquivos_nao_preservados = self.model.objects.filter(
            servico_manutencao_id=servico_id
        ).exclude(uuid__in=uuids_preservados)

        for arquivo in arquivos_nao_preservados:
            transaction.on_commit(partial(arquivo.arquivo.delete, save=False))

        arquivos_nao_preservados.delete()
