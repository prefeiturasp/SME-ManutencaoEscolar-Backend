"""Repositório base do domínio de solicitações de manutenção."""

from collections.abc import Iterable
from functools import partial
from typing import Any, cast
from uuid import UUID

from django.db import transaction
from django.db.models import F, OuterRef, QuerySet, Subquery
from django.db.models.functions import Coalesce

from apps.solicitacao_manutencao.models import (
    FotoLocalReparo,
    HistoricoAnaliseSolicitacao,
    HistoricoSituacaoSolicitacao,
    ServicoManutencao,
    SolicitacaoManutencao,
)
from apps.usuarios.models import HistoricoAcessoUsuario, Usuario


class SolicitacaoManutencaoBaseRepository:
    """Operações de consulta comuns aos repositórios de solicitações."""

    model = SolicitacaoManutencao
    campos_listagem = (
        "uuid",
        "codigo",
        "tipo_atendimento",
        "solicitante",
        "situacao",
        "data_envio",
        "fase",
    )
    campos_detalhes = (
        *campos_listagem,
        "id",
        "informacoes_adicionais",
        "unidade_educacional_id",
        "diretoria_regional_id",
        "servidor_responsavel_ue_id",
        "criado_em",
        "atualizado_em",
    )

    def listar_por_usuario(
        self, usuario: Usuario | None
    ) -> QuerySet[SolicitacaoManutencao, dict[str, Any]]:
        """Lista solicitações visíveis ao usuário.

        Args:
            usuario: Usuário para o qual as solicitações serão listadas.

        Returns:
            Queryset de dicionários com dados resumidos.

        Raises:
            NotImplementedError: Deve ser implementado pelas subclasses.
        """
        raise NotImplementedError

    def get_detalhes_solicitacao(
        self, usuario: Usuario | None, uuid: str
    ) -> dict[str, Any] | None:
        """Busca os detalhes de uma solicitação visível ao usuário.

        Args:
            usuario: Usuário responsável pela solicitação.
            uuid: UUID da solicitação.

        Returns:
            Dicionário com os detalhes ou ``None`` se não for encontrada.
        """
        return cast(
            dict[str, Any] | None,
            self.listar_por_usuario(usuario)
            .filter(uuid=uuid)
            .values(
                *self.campos_detalhes,
                criado_por_nome=F("criado_por__nome"),
                criado_por_username=F("criado_por__username"),
                criado_por_perfil=Subquery(
                    HistoricoAcessoUsuario.objects.filter(
                        usuario_id=OuterRef("criado_por_id"),
                        data_fim__isnull=True,
                        deletado_em__isnull=True,
                    )
                    .order_by("-data_inicio", "-id")
                    .values("perfil")[:1]
                ),
                atualizado_por_nome=F("atualizado_por__nome"),
                atualizado_por_username=F("atualizado_por__username"),
            )
            .first(),
        )

    def obter_ultima_analise(self, solicitacao_id: int) -> dict[str, Any]:
        """Consulta a análise mais recente registrada para a solicitação.

        Args:
            solicitacao_id: Identificador da solicitação.

        Returns:
            Dicionário com nome e username do usuário responsável pela
            análise e as observações da análise. Os valores são ``None``
            quando não houver análise registrada.
        """
        analise = (
            HistoricoAnaliseSolicitacao.objects.filter(
                solicitacao_manutencao_id=solicitacao_id
            )
            .order_by("-criado_em", "-id")
            .values("usuario__nome", "usuario__username", "observacoes")
            .first()
        )
        if analise is None:
            return {
                "nome_usuario": None,
                "username": None,
                "observacoes_ultima_analise": None,
            }
        return {
            "nome_usuario": analise["usuario__nome"],
            "username": analise["usuario__username"],
            "observacoes_ultima_analise": analise["observacoes"],
        }

    def criar_historico_analise(
        self,
        solicitacao: dict[str, Any],
        dados_analise: dict[str, Any],
        usuario: Usuario,
    ) -> dict[str, Any]:
        """Cria o histórico de análise da solicitação.

        Args:
            solicitacao: Dados da solicitação.
            dados_analise: Dados da análise.
            usuario: Usuário responsável pela criação do histórico.

        Returns:
            Dados do histórico de análise criado.
        """
        historico = HistoricoAnaliseSolicitacao.objects.create(
            solicitacao_manutencao_id=solicitacao["id"],
            **dados_analise,
            usuario=usuario,
            criado_por=usuario,
        )
        return self._serializar_analise(historico)

    def _serializar_analise(
        self, analise: HistoricoAnaliseSolicitacao
    ) -> dict[str, Any]:
        """Serializa uma análise de solicitação.

        Args:
            analise: Instância da análise.

        Returns:
            Dicionário com os dados da análise.
        """
        return {
            "id": analise.id,
            "uuid": str(analise.uuid),
            "usuario": analise.usuario_id,
            "decisao": analise.decisao,
            "observacoes": analise.observacoes,
            "data_alteracao": analise.data_alteracao,
            "criado_em": analise.criado_em,
        }

    def registrar_situacao(
        self,
        solicitacao_id: int,
        situacao: str,
        usuario: Usuario | None,
        observacoes: str = "",
    ) -> None:
        """Registra no histórico a situação assumida pela solicitação.

        A fase gravada é a que a solicitação tem no momento do registro.

        Args:
            solicitacao_id: Identificador da solicitação.
            situacao: Situação registrada.
            usuario: Usuário responsável pela alteração.
            observacoes: Texto gravado junto com a situação.
        """
        fase = self.model.objects.values_list("fase", flat=True).get(
            pk=solicitacao_id
        )
        HistoricoSituacaoSolicitacao.objects.create(
            solicitacao_manutencao_id=solicitacao_id,
            situacao=situacao,
            fase=fase,
            usuario=usuario,
            criado_por=usuario,
            observacoes=observacoes,
        )

    def listar_historico_situacoes(
        self, solicitacao_id: int
    ) -> QuerySet[HistoricoSituacaoSolicitacao, dict[str, Any]]:
        """Lista o histórico de situações, do mais recente ao mais antigo.

        Args:
            solicitacao_id: Identificador da solicitação.

        Returns:
            Queryset de dicionários com situação, fase, data e hora,
            usuário (nome e registro funcional) e observações.
        """
        return cast(
            QuerySet[HistoricoSituacaoSolicitacao, dict[str, Any]],
            HistoricoSituacaoSolicitacao.objects.filter(
                solicitacao_manutencao_id=solicitacao_id
            )
            .order_by("-criado_em", "-id")
            .values(
                "uuid",
                "situacao",
                "fase",
                "observacoes",
                data_hora=F("criado_em"),
                nome=F("usuario__nome"),
                registro_funcional=Coalesce(
                    "usuario__registro_funcional", "usuario__username"
                ),
            ),
        )

    def obter_dados_notificacao(
        self, solicitacao_id: int
    ) -> dict[str, Any] | None:
        """Consulta os dados da solicitação usados nas notificações.

        Args:
            solicitacao_id: Identificador da solicitação.

        Returns:
            Dicionário com dados da solicitação, da unidade, da DRE (da
            unidade ou, na falta dela, da própria solicitação) e do
            usuário que a registrou, ou ``None`` se a solicitação não
            existir.
        """
        dados = (
            self.model.objects.filter(pk=solicitacao_id)
            .values(
                "uuid",
                "codigo",
                "tipo_atendimento",
                "criado_em",
                "unidade_educacional_id",
                "unidade_educacional__nome",
                "unidade_educacional__diretoria_regional_id",
                "unidade_educacional__diretoria_regional__nome",
                "diretoria_regional_id",
                "criado_por__nome",
                "criado_por__username",
            )
            .first()
        )
        if dados is None:
            return None
        return {
            "uuid": dados["uuid"],
            "codigo": dados["codigo"],
            "tipo_atendimento": dados["tipo_atendimento"],
            "criado_em": dados["criado_em"],
            "unidade_educacional_id": dados["unidade_educacional_id"],
            "diretoria_regional_id": (
                dados["unidade_educacional__diretoria_regional_id"]
                or dados["diretoria_regional_id"]
            ),
            "unidade": dados["unidade_educacional__nome"],
            "dre": dados["unidade_educacional__diretoria_regional__nome"],
            "nome_solicitante": dados["criado_por__nome"],
            "rf_solicitante": dados["criado_por__username"],
        }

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
                "diretoria_regional": solicitacao.get("diretoria_regional_id"),
                "servidor_responsavel_ue": solicitacao.get(
                    "servidor_responsavel_ue_id"
                ),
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
            "diretoria_regional": solicitacao.diretoria_regional,
            "servidor_responsavel_ue": solicitacao.servidor_responsavel_ue,
            "situacao": solicitacao.situacao,
            "data_envio": solicitacao.data_envio,
            "fase": solicitacao.fase,
            "criado_por": solicitacao.criado_por,
            "criado_em": solicitacao.criado_em,
        }

    def _atualizar_campos(
        self,
        solicitacao: dict[str, Any],
        dados: dict[str, Any],
        usuario: Usuario,
    ) -> None:
        """Atualiza os campos de uma solicitação registrando o responsável.

        Args:
            solicitacao: Dados da solicitação a atualizar.
            dados: Campos da solicitação já validados.
            usuario: Usuário responsável pela atualização.
        """
        self.model.objects.filter(pk=solicitacao["id"]).update(
            **{**dados, "atualizado_por": usuario}
        )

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
        observacoes = dados.pop("devolutiva", "")
        self._atualizar_campos(solicitacao, dados, usuario)
        dados_atualizados = self.model.objects.get(pk=solicitacao["id"])
        if dados_atualizados.situacao != solicitacao.get("situacao"):
            self.registrar_situacao(
                solicitacao["id"],
                dados_atualizados.situacao,
                usuario,
                observacoes,
            )
        return self._serializar(dados_atualizados)

    @transaction.atomic
    def deletar(self, solicitacao_id: int, usuario: Usuario) -> None:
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


class ServicoManutencaoBaseRepository:
    """Operações comuns aos repositórios de serviços de manutenção."""

    model = ServicoManutencao

    def listar_servicos_por_solicitacao(
        self, solicitacao_id: int
    ) -> list[dict[str, Any]]:
        """Lista serviços ativos de uma solicitação.

        Args:
            solicitacao_id: Identificador da solicitação.

        Returns:
            Serviços serializados da solicitação.
        """
        return [
            self._serializar(servico)
            for servico in self.model.objects.filter(
                solicitacao_manutencao_id=solicitacao_id
            )
        ]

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

    def _serializar(self, servico: ServicoManutencao) -> dict[str, Any]:
        """Serializa um serviço de manutenção.

        Args:
            servico: Instância do serviço a ser serializado.

        Returns:
            Dicionário com os dados do serviço.
        """
        return {
            "id": servico.id,
            "uuid": str(servico.uuid),
            "solicitacao_manutencao": servico.solicitacao_manutencao,
            "servico": servico.servico,
            "servico_especifico": servico.servico_especifico,
            "local_reparo": servico.local_reparo,
            "descricao": servico.descricao,
            "criado_por": servico.criado_por,
            "criado_em": servico.criado_em,
        }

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


class ArquivoServicoManutencaoBaseRepository:
    """Operações comuns aos repositórios de arquivos de serviços."""

    model = FotoLocalReparo

    def listar_anexos_por_servico(
        self, servico_id: int
    ) -> list[dict[str, Any]]:
        """Lista anexos de um serviço de manutenção.

        Args:
            servico_id: Identificador do serviço.

        Returns:
            Anexos serializados do serviço.
        """
        return [
            self.serializar(arquivo)
            for arquivo in self.model.objects.filter(
                servico_manutencao_id=servico_id
            )
        ]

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

    def serializar(self, arquivo: FotoLocalReparo) -> dict[str, Any]:
        """Serializa um arquivo de serviço de manutenção.

        Args:
            arquivo: Instância do arquivo a ser serializado.

        Returns:
            Dicionário com os dados do arquivo.
        """
        return {
            "id": arquivo.id,
            "uuid": str(arquivo.uuid),
            "servico_manutencao": arquivo.servico_manutencao,
            "nome_original": arquivo.nome_original,
            "arquivo": arquivo.arquivo,
            "tipo": arquivo.tipo,
            "tipo_mime": arquivo.tipo_mime,
            "tamanho_bytes": arquivo.tamanho_bytes,
            "criado_por": arquivo.criado_por,
            "criado_em": arquivo.criado_em,
        }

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
