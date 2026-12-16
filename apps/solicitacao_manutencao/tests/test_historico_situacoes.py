"""Testes do histórico de situações das solicitações."""

from typing import Any

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from rest_framework import status
from rest_framework.test import APIClient

from apps.escola.models import (
    DiretoriaRegional,
    HistoricoResponsavel,
    Unidadeeducacional,
)
from apps.solicitacao_manutencao.constants import SituacaoSolicitacao
from apps.solicitacao_manutencao.models import (
    HistoricoSituacaoSolicitacao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.dre_repository import (
    SolicitacaoManutencaoDreRepository,
)
from apps.solicitacao_manutencao.repositories.ue_repository import (
    SolicitacaoManutencaoUeRepository,
)
from apps.solicitacao_manutencao.services.solicitacao_service import (
    SolicitacaoManutencaoService,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import CargoEOL, HistoricoAcessoUsuario, Usuario

pytestmark = pytest.mark.django_db

URL_HISTORICO = "/api/v1/solicitacoes-manutencao/{}/historico/"


def _nova_solicitacao(
    unidade: Unidadeeducacional,
    usuario: Usuario,
    situacao: str = SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    codigo: str = "0000001",
) -> SolicitacaoManutencao:
    return SolicitacaoManutencao.objects.create(
        codigo=codigo,
        tipo_atendimento="comum",
        unidade_educacional=unidade,
        situacao=situacao,
        criado_por=usuario,
    )


def _registros(solicitacao: SolicitacaoManutencao) -> list[tuple[str, str]]:
    return [
        (item.situacao, item.fase)
        for item in HistoricoSituacaoSolicitacao.objects.filter(
            solicitacao_manutencao=solicitacao
        ).order_by("id")
    ]


def test_cadastro_grava_a_primeira_situacao(
    unidade_educacional_emef: Unidadeeducacional, usuario_ue: Usuario
) -> None:
    """Grava a situação inicial, com a fase e o usuário que cadastrou."""
    dados = {
        "codigo": "0000002",
        "tipo_atendimento": "comum",
        "unidade_educacional": unidade_educacional_emef,
        "situacao": SituacaoSolicitacao.NAO_ENVIADO_DRE,
    }

    criada = SolicitacaoManutencaoUeRepository().criar(dados, usuario_ue)

    registro = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao_id=criada["id"]
    )
    assert registro.situacao == SituacaoSolicitacao.NAO_ENVIADO_DRE
    assert registro.fase == "solicitacao"
    assert registro.usuario == usuario_ue
    assert registro.observacoes == ""


def test_edicao_grava_somente_quando_a_situacao_muda(
    unidade_educacional_emef: Unidadeeducacional, usuario_ue: Usuario
) -> None:
    """Salvar rascunho de novo não registra; enviar para a DRE registra."""
    repositorio = SolicitacaoManutencaoUeRepository()
    solicitacao = _nova_solicitacao(
        unidade_educacional_emef,
        usuario_ue,
        SituacaoSolicitacao.NAO_ENVIADO_DRE,
    )
    atual = {"id": solicitacao.id, "situacao": solicitacao.situacao}

    repositorio.atualizar(
        atual,
        {"situacao": SituacaoSolicitacao.NAO_ENVIADO_DRE},
        usuario_ue,
    )
    assert _registros(solicitacao) == []

    repositorio.atualizar(
        atual,
        {"situacao": SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE},
        usuario_ue,
    )
    assert _registros(solicitacao) == [
        (SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE, "solicitacao")
    ]


def test_aprovacao_da_dre_grava_decisao_com_texto_e_nova_situacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
) -> None:
    """Grava a decisão com o texto e a situação seguinte na GME/SME."""
    solicitacao = _nova_solicitacao(unidade_educacional_emef, usuario_ue)

    SolicitacaoManutencaoDreRepository().registrar_analise(
        {"id": solicitacao.id},
        {
            "decisao": SituacaoSolicitacao.APROVADA_DRE,
            "observacoes": "Serviço necessário.",
            "situacao": SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        },
        usuario_ativo,
    )

    assert _registros(solicitacao) == [
        (SituacaoSolicitacao.APROVADA_DRE, "solicitacao"),
        (SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME, "solicitacao"),
    ]
    decisao = HistoricoSituacaoSolicitacao.objects.get(
        situacao=SituacaoSolicitacao.APROVADA_DRE
    )
    assert decisao.observacoes == "Serviço necessário."
    assert decisao.usuario == usuario_ativo


def test_reprovacao_da_dre_grava_um_unico_registro(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
) -> None:
    """A decisão já é a nova situação, então não duplica o registro."""
    solicitacao = _nova_solicitacao(unidade_educacional_emef, usuario_ue)

    SolicitacaoManutencaoDreRepository().registrar_analise(
        {"id": solicitacao.id},
        {
            "decisao": SituacaoSolicitacao.REPROVADA_DRE,
            "observacoes": "Fora do escopo.",
            "situacao": SituacaoSolicitacao.REPROVADA_DRE,
        },
        usuario_ativo,
    )

    assert _registros(solicitacao) == [
        (SituacaoSolicitacao.REPROVADA_DRE, "solicitacao")
    ]


def test_decisao_sem_nova_situacao_grava_apenas_a_decisao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
) -> None:
    """Sem situação nos dados da solicitação, registra só a decisão."""
    solicitacao = _nova_solicitacao(unidade_educacional_emef, usuario_ue)

    SolicitacaoManutencaoDreRepository().registrar_analise(
        {"id": solicitacao.id},
        {"decisao": SituacaoSolicitacao.APROVADA_DRE},
        usuario_ativo,
    )

    assert _registros(solicitacao) == [
        (SituacaoSolicitacao.APROVADA_DRE, "solicitacao")
    ]


def test_lista_do_mais_recente_com_usuario_e_rf(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
) -> None:
    """Ordena do mais recente, com RF (ou usuário) e nome."""
    usuario_ativo.registro_funcional = "7654321"
    usuario_ativo.save()
    solicitacao = _nova_solicitacao(unidade_educacional_emef, usuario_ue)
    repositorio = SolicitacaoManutencaoUeRepository()
    repositorio.registrar_situacao(
        solicitacao.id, SituacaoSolicitacao.NAO_ENVIADO_DRE, usuario_ue
    )
    repositorio.registrar_situacao(
        solicitacao.id,
        SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
        usuario_ativo,
        "Revisar o serviço.",
    )
    repositorio.registrar_situacao(
        solicitacao.id, SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE, None
    )

    historico = list(repositorio.listar_historico_situacoes(solicitacao.id))

    assert [item["situacao"] for item in historico] == [
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
        SituacaoSolicitacao.NAO_ENVIADO_DRE,
    ]
    assert historico[0]["nome"] is None
    assert historico[0]["registro_funcional"] is None
    assert historico[1]["nome"] == usuario_ativo.nome
    assert historico[1]["registro_funcional"] == "7654321"
    assert historico[1]["observacoes"] == "Revisar o serviço."
    assert historico[2]["registro_funcional"] == usuario_ue.username
    assert historico[2]["data_hora"] is not None
    assert str(HistoricoSituacaoSolicitacao.objects.first()).endswith(
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
    )


@pytest.fixture
def solicitacao_da_ue(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> SolicitacaoManutencao:
    """Cria a solicitação visível ao usuário UE e registra sua situação."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = _nova_solicitacao(unidade_educacional_emef, usuario_ue)
    SolicitacaoManutencaoUeRepository().registrar_situacao(
        solicitacao.id,
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        usuario_ue,
    )
    return solicitacao


def test_servico_retorna_none_para_solicitacao_invisivel(
    usuario_ue: Usuario,
) -> None:
    """Não expõe o histórico de solicitação que o usuário não enxerga."""
    resultado = SolicitacaoManutencaoService().listar_historico_situacoes(
        usuario_ue, "00000000-0000-0000-0000-000000000000"
    )

    assert resultado is None


def test_ue_visualiza_o_historico_da_solicitacao(
    api_cliente_ue: APIClient,
    solicitacao_da_ue: SolicitacaoManutencao,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
) -> None:
    """Retorna os cards do mais recente ao mais antigo."""
    SolicitacaoManutencaoDreRepository().registrar_analise(
        {"id": solicitacao_da_ue.id},
        {
            "decisao": SituacaoSolicitacao.REPROVADA_DRE,
            "observacoes": "Fora do escopo.",
            "situacao": SituacaoSolicitacao.REPROVADA_DRE,
        },
        usuario_ativo,
    )

    resposta = api_cliente_ue.get(URL_HISTORICO.format(solicitacao_da_ue.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    dados: list[dict[str, Any]] = resposta.json()
    assert [item["situacao"] for item in dados] == [
        SituacaoSolicitacao.REPROVADA_DRE,
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    ]
    assert dados[0]["observacoes"] == "Fora do escopo."
    assert dados[0]["nome"] == usuario_ativo.nome
    assert dados[0]["fase"] == "solicitacao"
    assert set(dados[0]) == {
        "uuid",
        "situacao",
        "fase",
        "data_hora",
        "nome",
        "registro_funcional",
        "observacoes",
    }
    assert dados[1]["nome"] == usuario_ue.nome


def test_historico_de_solicitacao_invisivel_retorna_404(
    api_cliente_ue: APIClient,
    unidade_educacional_cemei: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 404 para solicitação de outra unidade ou inexistente."""
    alheia = _nova_solicitacao(
        unidade_educacional_cemei,
        usuario_ativo,
    )

    assert (
        api_cliente_ue.get(URL_HISTORICO.format(alheia.uuid)).status_code
        == status.HTTP_404_NOT_FOUND
    )
    assert (
        api_cliente_ue.get(
            URL_HISTORICO.format("00000000-0000-0000-0000-000000000000")
        ).status_code
        == status.HTTP_404_NOT_FOUND
    )


def test_historico_exige_autenticacao(
    solicitacao_da_ue: SolicitacaoManutencao,
) -> None:
    """Rejeita consulta sem autenticação."""
    resposta = APIClient().get(URL_HISTORICO.format(solicitacao_da_ue.uuid))

    assert resposta.status_code == status.HTTP_401_UNAUTHORIZED


def test_dre_visualiza_o_historico_da_sua_diretoria(
    unidade_educacional_emef: Unidadeeducacional,
    diretoria_regional_centro: DiretoriaRegional,
    usuario_ue: Usuario,
) -> None:
    """A DRE consulta o histórico das solicitações da própria diretoria."""
    cargo = CargoEOL.objects.create(
        codigo="7001", nome="Gestor DRE", perfil=PerfilAcesso.DRE
    )
    gestor = Usuario.objects.create(
        username="7777777",
        registro_funcional="7777777",
        nome="Ana Gestora",
        cargo=cargo,
        diretoria_regional=diretoria_regional_centro,
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=gestor,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=diretoria_regional_centro,
    )
    solicitacao = _nova_solicitacao(unidade_educacional_emef, usuario_ue)
    SolicitacaoManutencaoUeRepository().registrar_situacao(
        solicitacao.id,
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        usuario_ue,
    )
    cliente = APIClient()
    cliente.force_authenticate(user=gestor)

    resposta = cliente.get(URL_HISTORICO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    assert len(resposta.json()) == 1


ANTES = [
    ("solicitacao_manutencao", "0006_historicoanalisesolicitacao_and_more")
]
DEPOIS = [("solicitacao_manutencao", "0007_historicosituacaosolicitacao")]


@pytest.mark.django_db(transaction=True)
def test_migracao_grava_a_situacao_atual_das_solicitacoes_existentes() -> None:
    """Cria o primeiro registro das solicitações já cadastradas."""
    from django.utils import timezone

    executor = MigrationExecutor(connection)
    executor.migrate(ANTES)
    executor.loader.build_graph()
    antigos = executor.loader.project_state(ANTES).apps
    regional = antigos.get_model("escola", "DiretoriaRegional").objects.create(
        codigo="DRE-M", nome="DRE M", abreviacao="DM"
    )
    tipo_escola = antigos.get_model("escola", "TipoEscola").objects.create(
        codigo_eol=1, sigla="EMEF"
    )
    unidade = antigos.get_model("escola", "Unidadeeducacional").objects.create(
        codigo_eol="999991",
        nome="EMEF M",
        diretoria_regional=regional,
        tipo_escola=tipo_escola,
    )
    modelo = antigos.get_model(
        "solicitacao_manutencao", "SolicitacaoManutencao"
    )
    enviada_em = timezone.now() - timezone.timedelta(days=3)
    enviada = modelo.objects.create(
        codigo="M1",
        tipo_atendimento="comum",
        unidade_educacional=unidade,
        situacao="aguardando_analise_dre",
        data_envio=enviada_em,
    )
    rascunho = modelo.objects.create(
        codigo="M2",
        tipo_atendimento="comum",
        unidade_educacional=unidade,
        situacao="nao_enviado_dre",
    )

    executor = MigrationExecutor(connection)
    executor.migrate(DEPOIS)
    executor.loader.build_graph()
    novos = executor.loader.project_state(DEPOIS).apps
    historico = novos.get_model(
        "solicitacao_manutencao", "HistoricoSituacaoSolicitacao"
    )

    primeiro = historico.objects.get(solicitacao_manutencao_id=enviada.pk)
    assert primeiro.situacao == "aguardando_analise_dre"
    assert primeiro.fase == "solicitacao"
    assert primeiro.criado_em == enviada_em
    segundo = historico.objects.get(solicitacao_manutencao_id=rascunho.pk)
    assert segundo.situacao == "nao_enviado_dre"
    assert segundo.criado_em == rascunho.criado_em

    executor = MigrationExecutor(connection)
    executor.migrate(
        [
            (
                "solicitacao_manutencao",
                "0006_historicoanalisesolicitacao_and_more",
            )
        ]
    )
    executor.migrate(executor.loader.graph.leaf_nodes())
