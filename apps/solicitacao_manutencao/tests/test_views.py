"""Testes do endpoint de criação de solicitações."""

from datetime import datetime
from typing import Any

import pytest
from django.contrib.auth.models import AnonymousUser
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotAuthenticated
from rest_framework.fields import DateTimeField
from rest_framework.request import Request
from rest_framework.test import (
    APIClient,
    APIRequestFactory,
    force_authenticate,
)

from apps.escola.models import (
    DiretoriaRegional,
    HistoricoResponsavel,
    ResponsavelUnidade,
    Unidadeeducacional,
)
from apps.solicitacao_manutencao.api.views import (
    SolicitacaoManutencaoDreViewSet,
    SolicitacaoManutencaoUeViewSet,
    SolicitacaoManutencaoViewSet,
)
from apps.solicitacao_manutencao.api.views.solicitacao_views import (
    SolicitacaoManutencaoBaseViewSet,
)
from apps.solicitacao_manutencao.constants import (
    MSG_DRE_DIFERENTE_DO_USUARIO,
    MSG_SERVIDOR_RESPONSAVEL_UE_OBRIGATORIO,
    MSG_SERVIDOR_RESPONSAVEL_UE_SEM_UNIDADE,
    MSG_SITUACAO_DRE_DEVE_SER_APROVADA,
    MSG_SITUACAO_DRE_DEVE_SER_REPROVADA,
    MSG_SITUACAO_DRE_DEVE_SER_REVISAO,
    MSG_SITUACAO_GME_SME_DEVE_SER_APROVADA,
    MSG_SITUACAO_GME_SME_DEVE_SER_REPROVADA,
    MSG_SITUACAO_GME_SME_DEVE_SER_REVISAO,
    MSG_SOLICITACAO_APROVADA_DRE,
    MSG_SOLICITACAO_APROVADA_GME_SME,
    MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_DRE,
    MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME,
    MSG_SOLICITACAO_REPROVADA_DRE,
    MSG_SOLICITACAO_REPROVADA_GME_SME,
    MSG_SOLICITACAO_REVISAO_DRE,
    MSG_SOLICITACAO_REVISAO_GME_SME,
    MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO,
    FaseExecucao,
    FaseSolicitacao,
    FaseVistoria,
    PerfisSolicitacao,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.filters import SolicitacaoManutencaoFilter
from apps.solicitacao_manutencao.models import (
    HistoricoSituacaoSolicitacao,
    ServicoManutencao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.serializers.base_serializer import (
    SolicitacaoManutencaoListSerializer,
)
from apps.solicitacao_manutencao.serializers.dre_serializer import (
    HistoricoAprovacaoSolicitacaoSerializer,
    HistoricoReprovacaoSolicitacaoSerializer,
    HistoricoRevisaoSolicitacaoSerializer,
    SolicitacaoManutencaoDetalheDreSerializer,
    SolicitacaoManutencaoDreCriarSerializer,
)
from apps.solicitacao_manutencao.serializers.ue_serializer import (
    SolicitacaoManutencaoDetalheUeSerializer,
    SolicitacaoManutencaoUeCriarEditarSerializer,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import HistoricoAcessoUsuario, Usuario

pytestmark = pytest.mark.django_db

URL_SOLICITACAO_UE = "/api/v1/solicitacoes-manutencao/solicitacao-ue/"
URL_SOLICITACAO_DRE = "/api/v1/solicitacoes-manutencao/solicitacao-dre/"
URL_EDITAR_SOLICITACAO_UE = (
    "/api/v1/solicitacoes-manutencao/editar-solicitacao-ue/{}/"
)
URL_EDITAR_SOLICITACAO_DRE = (
    "/api/v1/solicitacoes-manutencao/editar-solicitacao-dre/{}/"
)
URL_DELETE_SOLICITACAO_UE = (
    "/api/v1/solicitacoes-manutencao/deletar-solicitacao-ue/{}/"
)
URL_DELETE_SOLICITACAO_DRE = (
    "/api/v1/solicitacoes-manutencao/deletar-solicitacao-dre/{}/"
)
URL_APROVAR_SOLICITACAO_PELA_DRE = (
    "/api/v1/solicitacoes-manutencao/aprovar-solicitacao-pela-dre/{}/"
)
URL_REPROVAR_SOLICITACAO_PELA_DRE = (
    "/api/v1/solicitacoes-manutencao/reprovar-solicitacao-pela-dre/{}/"
)
URL_SOLICITAR_REVISAO_PELA_DRE = (
    "/api/v1/solicitacoes-manutencao/solicitar-revisao-pela-dre/{}/"
)
URL_APROVAR_SOLICITACAO_PELA_SME = (
    "/api/v1/solicitacoes-manutencao/aprovar-solicitacao-pela-sme/{}/"
)
URL_REPROVAR_SOLICITACAO_PELA_SME = (
    "/api/v1/solicitacoes-manutencao/reprovar-solicitacao-pela-sme/{}/"
)
URL_SOLICITAR_REVISAO_PELA_SME = (
    "/api/v1/solicitacoes-manutencao/solicitar-revisao-pela-sme/{}/"
)
URL_SOLICITACOES = "/api/v1/solicitacoes-manutencao/"
UUID_INEXISTENTE = "00000000-0000-0000-0000-000000000000"
URL_SOLICITACAO = "/api/v1/solicitacoes-manutencao/{}/"
URL_SITUACOES = "/api/v1/solicitacoes-manutencao/situacoes/"
URL_FASES = "/api/v1/solicitacoes-manutencao/fases/"
URL_TIPOS_ATENDIMENTO = "/api/v1/solicitacoes-manutencao/tipos-atendimento/"


def _postar_solicitacao(
    cliente: APIClient,
    url: str,
    payload: dict[str, Any],
    metodo: str = "post",
) -> Any:
    """Envia uma solicitação com seus arquivos em formato multipart."""
    dados = {
        chave: valor for chave, valor in payload.items() if chave != "servicos"
    }
    for indice_servico, servico in enumerate(payload["servicos"]):
        for chave, valor in servico.items():
            if chave != "arquivos":
                dados[f"servicos[{indice_servico}]{chave}"] = valor
        for indice_arquivo, arquivo in enumerate(servico.get("arquivos", [])):
            for chave, valor in arquivo.items():
                if hasattr(valor, "seek"):
                    valor.seek(0)
                dados[
                    "servicos"
                    f"[{indice_servico}]arquivos[{indice_arquivo}]{chave}"
                ] = valor

    return getattr(cliente, metodo)(url, dados, format="multipart")


def test_seleciona_serializer_conforme_acao(usuario_ue: Usuario) -> None:
    """Usa um serializer resumido somente na listagem."""
    requisicao = APIRequestFactory().get(URL_SOLICITACOES)
    force_authenticate(requisicao, user=usuario_ue)
    view = SolicitacaoManutencaoViewSet()
    view.request = Request(requisicao)
    view.action = "list"
    assert view.get_serializer_class() is SolicitacaoManutencaoListSerializer

    view_ue = SolicitacaoManutencaoUeViewSet()
    view_ue.request = Request(requisicao)
    view_ue.action = "criar_solicitacao_ue"
    assert (
        view_ue.get_serializer_class()
        is SolicitacaoManutencaoUeCriarEditarSerializer
    )

    view_ue.action = "editar_solicitacao_ue"
    assert (
        view_ue.get_serializer_class()
        is SolicitacaoManutencaoUeCriarEditarSerializer
    )

    view.action = "retrieve"
    assert (
        view.get_serializer_class() is SolicitacaoManutencaoDetalheUeSerializer
    )


def test_seleciona_serializer_de_analise_para_perfil_dre(
    diretoria_regional_centro,
) -> None:
    """Seleciona o serializer pela ação, independentemente do perfil."""
    usuario = Usuario.objects.create(
        username="usuario-dre", nome="Usuário DRE", is_active=True
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=diretoria_regional_centro,
    )
    requisicao = APIRequestFactory().put(URL_SOLICITACOES)
    force_authenticate(requisicao, user=usuario)
    view_dre = SolicitacaoManutencaoDreViewSet()
    view_dre.request = Request(requisicao)

    view_dre.action = "aprovar_solicitacao_pela_dre"
    assert (
        view_dre.get_serializer_class()
        is HistoricoAprovacaoSolicitacaoSerializer
    )

    view_dre.action = "reprovar_solicitacao_pela_dre"
    assert (
        view_dre.get_serializer_class()
        is HistoricoReprovacaoSolicitacaoSerializer
    )

    view_dre.action = "solicitar_revisao_pela_dre"
    assert (
        view_dre.get_serializer_class()
        is HistoricoRevisaoSolicitacaoSerializer
    )

    view_dre.action = "criar_solicitacao_dre"
    assert (
        view_dre.get_serializer_class()
        is SolicitacaoManutencaoDreCriarSerializer
    )

    view_dre.action = "editar_solicitacao_dre"
    assert (
        view_dre.get_serializer_class()
        is SolicitacaoManutencaoDreCriarSerializer
    )

    view = SolicitacaoManutencaoViewSet()
    view.request = Request(requisicao)
    view.action = "list"
    assert view.get_serializer_class() is SolicitacaoManutencaoListSerializer

    view.action = "retrieve"
    assert (
        view.get_serializer_class()
        is SolicitacaoManutencaoDetalheDreSerializer
    )

    requisicao_dre = APIRequestFactory().get(URL_SOLICITACOES)
    force_authenticate(requisicao_dre, user=usuario)
    view.request = Request(requisicao_dre)
    view.action = "retrieve"
    assert (
        view.get_serializer_class()
        is SolicitacaoManutencaoDetalheDreSerializer
    )


def test_sem_serializer_configurado_usa_o_padrao_do_drf(
    usuario_ue: Usuario,
) -> None:
    """Recorre ao ``serializer_class`` do DRF sem serializer para a ação."""
    requisicao = APIRequestFactory().get(URL_SOLICITACOES)
    force_authenticate(requisicao, user=usuario_ue)
    view = SolicitacaoManutencaoBaseViewSet()
    view.request = Request(requisicao)
    view.action = "acao_sem_serializer"

    with pytest.raises(AssertionError, match="serializer_class"):
        view.get_serializer_class()


def test_get_queryset_retorna_queryset_para_listagem(
    api_cliente_ue: APIClient,
) -> None:
    """Mantém queryset no contrato usado pela listagem e seus filtros."""
    requisicao = APIRequestFactory().get(URL_SOLICITACOES)
    view = SolicitacaoManutencaoViewSet()
    view.request = Request(requisicao)
    view.action = "list"

    assert isinstance(
        view.get_queryset(), type(SolicitacaoManutencao.objects.all())
    )


def test_lista_situacoes_da_solicitacao(api_cliente_perfil) -> None:
    """Retorna as choices agrupadas nas três fases da solicitação."""
    resposta = api_cliente_perfil(PerfilAcesso.DRE).get(URL_SITUACOES)

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json() == {
        "solicitacao": [
            {"value": choice.value, "label": choice.label}
            for choice in SituacaoSolicitacao
        ],
        "vistoria": [
            {"value": choice.value, "label": choice.label}
            for choice in FaseVistoria
        ],
        "execucao": [
            {"value": choice.value, "label": choice.label}
            for choice in FaseExecucao
        ],
    }


def test_lista_fases_da_solicitacao(api_cliente_perfil) -> None:
    """Retorna os valores e rótulos das fases da solicitação."""
    resposta = api_cliente_perfil(PerfilAcesso.DRE).get(URL_FASES)

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json() == [
        {"value": "solicitacao", "label": "Solicitação"},
        {"value": "vistoria", "label": "Vistoria"},
        {"value": "execucao", "label": "Execução"},
    ]


def test_lista_tipos_atendimento(api_cliente_perfil) -> None:
    """Retorna os valores e rótulos dos tipos de atendimento."""
    resposta = api_cliente_perfil(PerfilAcesso.DRE).get(URL_TIPOS_ATENDIMENTO)

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json() == [
        {"value": "comum", "label": "Comum"},
        {"value": "urgente", "label": "Urgente"},
    ]


def test_exclusao_rejeita_usuario_nao_identificado() -> None:
    """Rejeita exclusão direta sem usuário autenticado identificado."""
    view = SolicitacaoManutencaoUeViewSet()
    view.request = Request(APIRequestFactory().delete("/"))
    view.request.user = AnonymousUser()

    with pytest.raises(NotAuthenticated, match="Usuário não identificado"):
        view.deletar_solicitacao_ue(
            view.request, "00000000-0000-0000-0000-000000000000"
        )


def test_exclui_solicitacao_visivel_da_ue(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Registra a exclusão lógica e impede uma segunda exclusão."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    url = URL_DELETE_SOLICITACAO_UE.format(solicitacao.uuid)

    resposta = api_cliente_ue.delete(url)

    assert resposta.status_code == status.HTTP_204_NO_CONTENT
    solicitacao.refresh_from_db()
    assert solicitacao.deletado_em is not None
    assert solicitacao.deletado_por == usuario_ue
    assert not SolicitacaoManutencao.objects.filter(pk=solicitacao.pk).exists()
    assert api_cliente_ue.delete(url).status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.parametrize(
    "situacao",
    [
        situacao
        for situacao in SituacaoSolicitacao
        if situacao != SituacaoSolicitacao.NAO_ENVIADO_DRE
    ]
    + list(FaseVistoria)
    + list(FaseExecucao),
)
def test_nao_exclui_solicitacao_em_outra_situacao(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
    situacao: str,
) -> None:
    """Preserva solicitações cuja situação não permite exclusão."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=situacao,
    )
    resposta = api_cliente_ue.delete(
        URL_DELETE_SOLICITACAO_UE.format(solicitacao.uuid)
    )
    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert "situacao" in resposta.json()
    solicitacao.refresh_from_db()
    assert solicitacao.deletado_em is None
    assert solicitacao.deletado_por is None


def test_nao_exclui_solicitacao_invisivel_a_ue(
    api_cliente_ue: APIClient,
    unidade_educacional_cemei: Unidadeeducacional,
) -> None:
    """Impede excluir uma solicitação fora das unidades visíveis."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_cemei,
    )

    resposta = api_cliente_ue.delete(
        URL_DELETE_SOLICITACAO_UE.format(solicitacao.uuid)
    )

    assert resposta.status_code == status.HTTP_404_NOT_FOUND
    solicitacao.refresh_from_db()
    assert solicitacao.deletado_em is None


def test_exclusao_exige_perfil_ue(
    api_cliente_perfil: Any, unidade_educacional_emef: Unidadeeducacional
) -> None:
    """Impede a exclusão por usuário com perfil DRE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    resposta = api_cliente_perfil(PerfilAcesso.DRE).delete(
        URL_DELETE_SOLICITACAO_UE.format(solicitacao.uuid)
    )

    assert resposta.status_code == status.HTTP_403_FORBIDDEN
    solicitacao.refresh_from_db()
    assert solicitacao.deletado_em is None


def test_lista_solicitacoes_paginadas(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_inativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Lista solicitações da unidade vinculada ao usuário autenticado."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="urgente",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
    )
    SolicitacaoManutencao.objects.create(
        codigo="0000002",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_inativo,
    )

    resposta = api_cliente_ue.get(URL_SOLICITACOES)

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json() == {
        "count": 2,
        "next": None,
        "previous": None,
        "results": [
            {
                "uuid": str(
                    SolicitacaoManutencao.objects.get(codigo="0000002").uuid
                ),
                "codigo": "0000002",
                "tipo_atendimento": "comum",
                "solicitante": "UE",
                "situacao": "nao_enviado_dre",
                "data_envio": None,
                "fase": "solicitacao",
            },
            {
                "uuid": str(solicitacao.uuid),
                "codigo": "0000001",
                "tipo_atendimento": "urgente",
                "solicitante": "UE",
                "situacao": "nao_enviado_dre",
                "data_envio": None,
                "fase": "solicitacao",
            },
        ],
    }


def test_lista_solicitacoes_com_perfil_dre(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    tipo_escola_emef: Any,
    subprefeitura_se: Any,
    usuario_ativo: Usuario,
) -> None:
    """Permite à DRE listar solicitações de todas as unidades vinculadas."""
    cliente = api_cliente_perfil(PerfilAcesso.DRE)
    usuario_dre = Usuario.objects.get(username="usuario-DRE")
    usuario_dre.historicos_acesso.filter(
        perfil=PerfilAcesso.DRE,
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).update(
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )
    cliente.force_authenticate(user=usuario_dre)
    solicitacao_dre = SolicitacaoManutencao.objects.create(
        codigo="dre-lista-1",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )
    unidade_da_mesma_dre = Unidadeeducacional.objects.create(
        codigo_eol="dre-lista-ue",
        nome="Outra unidade da DRE",
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
        tipo_escola=tipo_escola_emef,
        subprefeitura=subprefeitura_se,
    )
    solicitacao_mesma_dre = SolicitacaoManutencao.objects.create(
        codigo="dre-lista-3",
        tipo_atendimento="urgente",
        unidade_educacional=unidade_da_mesma_dre,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )
    diretoria_regional_outra = DiretoriaRegional.objects.create(
        codigo="DRE-OUTRA",
        nome="DIRETORIA REGIONAL DE OUTRA REGIÃO",
        abreviacao="OUT",
    )
    unidade_outra_dre = Unidadeeducacional.objects.create(
        codigo_eol="outra-dre-ue",
        nome="Unidade de outra DRE",
        diretoria_regional=diretoria_regional_outra,
        tipo_escola=tipo_escola_emef,
        subprefeitura=subprefeitura_se,
    )
    solicitacao_outra_dre = SolicitacaoManutencao.objects.create(
        codigo="dre-lista-2",
        tipo_atendimento="comum",
        unidade_educacional=unidade_outra_dre,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )

    resposta = cliente.get(URL_SOLICITACOES)

    assert resposta.status_code == status.HTTP_200_OK
    assert {item["uuid"] for item in resposta.json()["results"]} == {
        str(solicitacao_dre.uuid),
        str(solicitacao_mesma_dre.uuid),
    }
    assert str(solicitacao_outra_dre.uuid) not in {
        item["uuid"] for item in resposta.json()["results"]
    }


@pytest.mark.parametrize(
    "perfil",
    [
        PerfilAcesso.EMPRESA,
        None,
    ],
)
def test_perfil_sem_acesso_a_solicitacoes_recebe_403(
    api_cliente_perfil,
    perfil: str | None,
) -> None:
    """Bloqueia a listagem para perfis sem a funcionalidade de solicitações."""
    resposta = api_cliente_perfil(perfil).get(URL_SOLICITACOES)

    assert resposta.status_code == status.HTTP_403_FORBIDDEN


def test_filtros_de_solicitacao_por_novos_campos(
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
    servico: Any,
) -> None:
    """Filtra solicitações por solicitante, unidade e serviço associados."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="filtro-novo",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )
    _ = ServicoManutencao.objects.create(
        solicitacao_manutencao=solicitacao,
        servico=servico,
        local_reparo="Cozinha",
        descricao="Reparo",
        criado_por=usuario_ativo,
    )

    filtros = SolicitacaoManutencaoFilter(
        data={
            "solicitante": "ue",
            "unidade_educacional": str(unidade_educacional_emef.uuid),
            "servico": str(servico.uuid),
        },
        queryset=SolicitacaoManutencao.objects.all(),
    )

    assert filtros.is_valid()
    assert list(filtros.qs.values_list("uuid", flat=True)) == [
        solicitacao.uuid
    ]


def test_lista_retorna_rotulo_do_solicitante(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Exibe o rótulo legível do perfil que abriu a solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="solicitante-dre",
        tipo_atendimento="comum",
        solicitante="dre",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    cliente = api_cliente_perfil(PerfilAcesso.DRE)
    usuario_dre = Usuario.objects.get(username="usuario-DRE")
    usuario_dre.historicos_acesso.filter(
        perfil=PerfilAcesso.DRE,
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).update(
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )
    cliente.force_authenticate(user=usuario_dre)

    resposta = cliente.get(
        URL_SOLICITACOES,
        {"solicitante": "dre"},
    )

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json()["results"] == [
        {
            "uuid": str(solicitacao.uuid),
            "codigo": "solicitante-dre",
            "tipo_atendimento": "comum",
            "solicitante": "DRE",
            "situacao": "aguardando_analise_dre",
            "data_envio": None,
            "fase": "solicitacao",
        }
    ]


@pytest.mark.parametrize(
    "situacao",
    [
        SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
        SituacaoSolicitacao.REPROVADA_GME_SME,
    ],
)
def test_busca_solicitacao_por_uuid(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
    situacao: SituacaoSolicitacao,
) -> None:
    """Retorna os dados completos da solicitação pelo UUID."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    cliente = api_cliente_perfil(PerfilAcesso.DRE)
    usuario_dre = Usuario.objects.get(username="usuario-DRE")
    usuario_dre.historicos_acesso.filter(
        perfil=PerfilAcesso.DRE,
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).update(
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )
    cliente.force_authenticate(user=usuario_dre)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000003",
        tipo_atendimento="urgente",
        informacoes_adicionais="Reparo prioritário.",
        unidade_educacional=unidade_educacional_emef,
        situacao=situacao,
        criado_por=usuario_ue,
    )
    HistoricoSituacaoSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        fase=FaseSolicitacao.SOLICITACAO,
        usuario=usuario_dre,
        situacao=situacao,
        observacoes="Análise mais recente da DRE.",
    )

    resposta = cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json() == {
        "uuid": str(solicitacao.uuid),
        "codigo": "0000003",
        "tipo_atendimento": "urgente",
        "informacoes_adicionais": "Reparo prioritário.",
        "unidade_educacional": {
            "id": unidade_educacional_emef.id,
            "uuid": str(unidade_educacional_emef.uuid),
            "codigo_eol": unidade_educacional_emef.codigo_eol,
            "nome": unidade_educacional_emef.nome,
            "diretoria_regional": {
                "id": unidade_educacional_emef.diretoria_regional.id,
                "nome_curto": (
                    unidade_educacional_emef.diretoria_regional.nome_curto
                ),
            },
            "tipo_escola": {
                "uuid": str(unidade_educacional_emef.tipo_escola.uuid),
                "sigla": unidade_educacional_emef.tipo_escola.sigla,
            },
            "subprefeitura": {
                "uuid": str(unidade_educacional_emef.subprefeitura.uuid),
                "nome": unidade_educacional_emef.subprefeitura.nome,
            },
            "lote": None,
            "status": unidade_educacional_emef.status,
            "dados": None,
            "responsaveis": [
                {
                    "uuid": str(historico_responsavel.responsavel.uuid),
                    "nome": historico_responsavel.responsavel.nome,
                }
            ],
        },
        "diretoria_regional": None,
        "servidor_responsavel_ue": None,
        "situacao": situacao.value,
        "data_envio": None,
        "fase": "solicitacao",
        "servicos": [],
        "criado_por_nome": usuario_ue.nome,
        "criado_por_username": usuario_ue.username,
        "criado_por_perfil": usuario_ue.perfil,
        "atualizado_por_nome": None,
        "atualizado_por_username": None,
        "nome_usuario": usuario_dre.nome,
        "username": usuario_dre.username,
        "observacoes_ultima_analise": "Análise mais recente da DRE.",
        "criado_em": DateTimeField().to_representation(solicitacao.criado_em),
        "atualizado_em": DateTimeField().to_representation(
            solicitacao.atualizado_em
        ),
    }


def test_detalhe_retorna_usuario_que_atualizou_a_solicitacao(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Inclui o nome de quem atualizou a solicitação por último."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000011",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
        atualizado_por=usuario_ativo,
    )

    resposta = api_cliente_ue.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    dados = resposta.json()
    assert dados["criado_por_nome"] == usuario_ue.nome
    assert dados["criado_por_username"] == usuario_ue.username
    assert dados["criado_por_perfil"] == PerfilAcesso.UE
    assert dados["atualizado_por_nome"] == usuario_ativo.nome
    assert dados["atualizado_por_username"] == usuario_ativo.username
    assert dados["servidor_responsavel_ue"] is None
    assert dados["unidade_educacional"]["uuid"] == str(
        unidade_educacional_emef.uuid
    )
    assert "id" not in dados["unidade_educacional"]
    assert "status" not in dados["unidade_educacional"]
    assert "responsaveis" not in dados["unidade_educacional"]


def test_detalhe_ue_retorna_servidor_responsavel_ue(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_dre: Usuario,
    historico_responsavel: HistoricoResponsavel,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Inclui o servidor responsável da UE nos detalhes para o perfil UE."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000012",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        servidor_responsavel_ue=responsavel_unidade,
        criado_por=usuario_dre,
    )

    resposta = api_cliente_ue.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json()["servidor_responsavel_ue"] == {
        "uuid": str(responsavel_unidade.uuid),
        "nome": responsavel_unidade.nome,
    }


def test_ue_recebe_dados_da_ultima_analise_no_detalhe(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Inclui usuário e observações da última análise para o perfil UE."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000010",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
    )
    HistoricoSituacaoSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        fase=FaseSolicitacao.SOLICITACAO,
        usuario=usuario_ativo,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
        observacoes="Serviço precisa de revisão.",
    )

    resposta = api_cliente_ue.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    dados = resposta.json()
    assert dados["nome_usuario"] == usuario_ativo.nome
    assert dados["username"] == usuario_ativo.username
    assert dados["observacoes_ultima_analise"] == "Serviço precisa de revisão."


def test_ue_recebe_mensagem_da_dre_quando_solicitacao_reprovada(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Exibe as observações da DRE no detalhe de solicitação reprovada."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000011",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
        situacao=SituacaoSolicitacao.REPROVADA_DRE,
    )
    HistoricoSituacaoSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        fase=FaseSolicitacao.SOLICITACAO,
        usuario=usuario_ativo,
        situacao=SituacaoSolicitacao.REPROVADA_DRE,
        observacoes="Serviço não procede.",
    )

    resposta = api_cliente_ue.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    assert (
        resposta.json()["observacoes_ultima_analise"] == "Serviço não procede."
    )


def test_ue_nao_pode_consultar_solicitacao_fora_do_escopo(
    api_cliente_ue: APIClient,
    unidade_educacional_cemei: Any,
    usuario_inativo: Usuario,
) -> None:
    """Oculta solicitações fora do escopo do usuário UE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000004",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_cemei,
        criado_por=usuario_inativo,
    )

    resposta = api_cliente_ue.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_404_NOT_FOUND


def test_edicao_retorna_404_para_solicitacao_invisivel(
    api_cliente_ue: APIClient,
) -> None:
    """Retorna 404 ao editar uma solicitação fora do escopo da UE."""
    resposta = api_cliente_ue.put(
        URL_EDITAR_SOLICITACAO_UE.format(
            "00000000-0000-0000-0000-000000000000"
        ),
        {},
        format="json",
    )

    assert resposta.status_code == status.HTTP_404_NOT_FOUND


def test_edicao_rejeita_usuario_nao_identificado() -> None:
    """Rejeita atualização direta sem usuário autenticado identificado."""
    view = SolicitacaoManutencaoUeViewSet()
    view.request = Request(APIRequestFactory().put(URL_EDITAR_SOLICITACAO_UE))
    view.request.user = AnonymousUser()

    with pytest.raises(NotAuthenticated, match="Usuário não identificado"):
        view.editar_solicitacao_ue(
            view.request, "00000000-0000-0000-0000-000000000000"
        )


def test_busca_solicitacao_inexistente_por_uuid(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Retorna 404 quando não existe solicitação com o UUID informado."""
    cliente = api_cliente_perfil(PerfilAcesso.DRE)
    usuario_dre = Usuario.objects.get(username="usuario-DRE")
    usuario_dre.historicos_acesso.filter(
        perfil=PerfilAcesso.DRE,
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).update(
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )
    cliente.force_authenticate(user=usuario_dre)
    resposta = cliente.get(
        URL_SOLICITACAO.format("00000000-0000-0000-0000-000000000000")
    )

    assert resposta.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.parametrize(
    ("parametros", "codigo_esperado"),
    [
        ({"codigo": "0002"}, "0000002"),
        ({"tipo_atendimento": "comum"}, "0000002"),
        ({"situacao": "aguardando_analise_dre"}, "0000002"),
    ],
)
def test_filtra_listagem_de_solicitacoes(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
    parametros: dict[str, str],
    codigo_esperado: str,
) -> None:
    """Filtra a listagem pelos dados da solicitação."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="urgente",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )
    SolicitacaoManutencao.objects.create(
        codigo="0000002",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao="aguardando_analise_dre",
        criado_por=usuario_ativo,
    )

    resposta = api_cliente_ue.get(URL_SOLICITACOES, parametros)

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json()["count"] == 1
    assert resposta.json()["results"][0]["codigo"] == codigo_esperado


@pytest.mark.parametrize(
    ("campo", "valores"),
    [
        ("tipo_atendimento", "comum,urgente"),
        ("situacao", "nao_enviado_dre,aguardando_analise_dre"),
        ("fase", "solicitacao,vistoria"),
    ],
)
def test_filtra_listagem_de_solicitacoes_por_multiplos_valores(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
    campo: str,
    valores: str,
) -> None:
    """Filtra a listagem por múltiplos valores do mesmo campo."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="urgente",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )
    SolicitacaoManutencao.objects.create(
        codigo="0000002",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao="aguardando_analise_dre",
        fase="vistoria",
        criado_por=usuario_ativo,
    )

    resposta = api_cliente_ue.get(URL_SOLICITACOES, {campo: valores})

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json()["count"] == 2


def test_filtra_listagem_por_intervalo_de_data_envio(
    api_cliente_ue: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Filtra solicitações cuja data de envio esteja no intervalo."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    for codigo, data_envio in (
        ("0000001", datetime(2026, 10, 9, 23, 59)),
        ("0000002", datetime(2026, 10, 10, 12)),
        ("0000003", datetime(2026, 10, 20, 23, 59)),
        ("0000004", datetime(2026, 10, 21)),
    ):
        SolicitacaoManutencao.objects.create(
            codigo=codigo,
            tipo_atendimento="comum",
            unidade_educacional=unidade_educacional_emef,
            data_envio=timezone.make_aware(data_envio),
            criado_por=usuario_ativo,
        )

    resposta = api_cliente_ue.get(
        URL_SOLICITACOES,
        {
            "data_envio_after": "2026-10-10",
            "data_envio_before": "2026-10-20",
        },
    )

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json()["count"] == 2
    assert {item["codigo"] for item in resposta.json()["results"]} == {
        "0000002",
        "0000003",
    }


def test_listagem_de_solicitacoes_exige_autenticacao() -> None:
    """Protege a listagem contra acesso não autenticado."""
    resposta = APIClient().get(URL_SOLICITACOES)

    assert resposta.status_code == status.HTTP_401_UNAUTHORIZED


def test_solicitacao_ue_rejeita_usuario_nao_identificado() -> None:
    """Impede a criação quando a requisição não identifica um usuário."""
    requisicao = Request(APIRequestFactory().post(URL_SOLICITACAO_UE))
    requisicao.user = AnonymousUser()
    view = SolicitacaoManutencaoUeViewSet()
    view.request = requisicao

    with pytest.raises(NotAuthenticated, match="Usuário não identificado"):
        view.criar_solicitacao_ue(requisicao)


def test_cria_solicitacao_com_servicos(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Cria a solicitação e seus serviços em uma única requisição."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    resposta = _postar_solicitacao(
        api_cliente,
        f"{URL_SOLICITACAO_UE}?enviar=true",
        solicitacao_payload,
    )

    assert resposta.status_code == status.HTTP_201_CREATED, resposta.json()
    solicitacao = SolicitacaoManutencao.objects.get(codigo="0000001")
    assert solicitacao.criado_por == usuario_ue
    assert solicitacao.solicitante == "ue"
    assert solicitacao.data_envio is not None
    assert solicitacao.servicos_manutencao.count() == 1
    assert solicitacao.servicos_manutencao.get().criado_por == usuario_ue
    assert resposta.json()["servicos"][0]["local_reparo"] == "Cozinha"
    assert len(resposta.json()["servicos"][0]["arquivos"]) == 1


def test_ue_cria_solicitacao_ignorando_servidor_responsavel_ue(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Ignora o servidor responsável da UE na criação pela própria UE."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    solicitacao_payload["servidor_responsavel_ue"] = str(
        responsavel_unidade.uuid
    )

    resposta = _postar_solicitacao(
        api_cliente,
        URL_SOLICITACAO_UE,
        solicitacao_payload,
    )

    assert resposta.status_code == status.HTTP_201_CREATED, resposta.json()
    assert "servidor_responsavel_ue" not in resposta.json()
    solicitacao = SolicitacaoManutencao.objects.get(codigo="0000001")
    assert solicitacao.servidor_responsavel_ue is None


def test_cria_solicitacao_sem_enviar_para_dre(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Mantém a solicitação sem envio quando o parâmetro não é informado."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    resposta = _postar_solicitacao(
        api_cliente,
        URL_SOLICITACAO_UE,
        solicitacao_payload,
    )

    assert resposta.status_code == status.HTTP_201_CREATED
    solicitacao = SolicitacaoManutencao.objects.get(codigo="0000001")
    assert solicitacao.situacao == "nao_enviado_dre"
    assert solicitacao.data_envio is None


def test_exige_ao_menos_um_servico(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Não cria uma solicitação sem serviços de manutenção."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    solicitacao_payload["servicos"] = []

    resposta = _postar_solicitacao(
        api_cliente,
        URL_SOLICITACAO_UE,
        solicitacao_payload,
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert SolicitacaoManutencao.objects.count() == 0


def test_exige_arquivos_em_cada_servico(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Não cria uma solicitação quando arquivos não são informados."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    solicitacao_payload["servicos"][0].pop("arquivos")

    resposta = _postar_solicitacao(
        api_cliente,
        URL_SOLICITACAO_UE,
        solicitacao_payload,
    )
    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    erros_servicos = resposta.json()["servicos"]
    primeiro_servico = (
        erros_servicos[0]
        if isinstance(erros_servicos, list)
        else erros_servicos["0"]
    )
    erro_arquivos = primeiro_servico["arquivos"]
    assert erro_arquivos == ["Este campo é obrigatório."]
    assert SolicitacaoManutencao.objects.count() == 0


def test_cria_solicitacao_sem_servico_catalogado(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Cria uma solicitação sem vincular um serviço catalogado."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    dados_servico = solicitacao_payload["servicos"][0]
    dados_servico.pop("servico")
    dados_servico["servico_especifico"] = "Troca de disjuntor"

    resposta = _postar_solicitacao(
        api_cliente,
        URL_SOLICITACAO_UE,
        solicitacao_payload,
    )

    assert resposta.status_code == status.HTTP_201_CREATED
    solicitacao = SolicitacaoManutencao.objects.get(codigo="0000001")
    assert solicitacao.servicos_manutencao.get().servico is None


def test_edita_solicitacao_ue(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Atualiza dados e serviços de uma solicitação existente."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    resposta_criacao = _postar_solicitacao(
        api_cliente, URL_SOLICITACAO_UE, solicitacao_payload
    )
    uuid = resposta_criacao.json()["uuid"]
    payload_edicao = dict(solicitacao_payload)
    payload_edicao["informacoes_adicionais"] = "Atualização necessária."
    payload_edicao["servicos"] = [dict(solicitacao_payload["servicos"][0])]
    payload_edicao["servicos"][0]["uuid"] = resposta_criacao.json()[
        "servicos"
    ][0]["uuid"]
    payload_edicao["servicos"][0]["local_reparo"] = "Sala de aula"
    payload_edicao["servicos"][0]["arquivos"] = [
        {
            "uuid": resposta_criacao.json()["servicos"][0]["arquivos"][0][
                "uuid"
            ],
            "arquivo": SimpleUploadedFile(
                "reparo.jpg", b"conteudo", content_type="image/jpeg"
            ),
        }
    ]

    resposta = _postar_solicitacao(
        api_cliente,
        URL_EDITAR_SOLICITACAO_UE.format(uuid),
        payload_edicao,
        metodo="put",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    solicitacao = SolicitacaoManutencao.objects.get(uuid=uuid)
    assert solicitacao.informacoes_adicionais == "Atualização necessária."
    assert solicitacao.servicos_manutencao.count() == 1
    assert solicitacao.servicos_manutencao.get().local_reparo == "Sala de aula"


def test_edicao_retorna_erro_quando_servico_nao_pertence_a_solicitacao(
    api_cliente: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Converte ValidationError do serviço em resposta HTTP 400."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000020",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
    )
    payload = {
        "tipo_atendimento": "comum",
        "informacoes_adicionais": "",
        "unidade_educacional": str(unidade_educacional_emef.uuid),
        "servicos": [
            {
                "uuid": "00000000-0000-0000-0000-000000000001",
                "servico_especifico": "Reparo",
                "local_reparo": "Sala",
                "descricao": "Descrição",
                "arquivos": [
                    {
                        "uuid": "00000000-0000-0000-0000-000000000002",
                        "arquivo": SimpleUploadedFile(
                            "reparo.jpg",
                            b"conteudo",
                            content_type="image/jpeg",
                        ),
                    }
                ],
            }
        ],
    }

    resposta = _postar_solicitacao(
        api_cliente,
        URL_EDITAR_SOLICITACAO_UE.format(solicitacao.uuid),
        payload,
        metodo="put",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json()["servicos"] == [
        "Serviço não encontrado na solicitação."
    ]


def test_edicao_retorna_erro_quando_anexo_e_muito_grande(
    api_cliente: APIClient,
    unidade_educacional_emef: Any,
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Converte AnexoArquivoError em resposta HTTP 400."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    api_cliente.force_authenticate(user=usuario_ue)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000021",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
    )
    payload = {
        "tipo_atendimento": "comum",
        "informacoes_adicionais": "",
        "unidade_educacional": str(unidade_educacional_emef.uuid),
        "servicos": [
            {
                "servico_especifico": "Reparo",
                "local_reparo": "Sala",
                "descricao": "Descrição",
                "arquivos": [
                    {
                        "arquivo": SimpleUploadedFile(
                            "grande.jpg",
                            b"x" * (2 * 1024 * 1024 + 1),
                            content_type="image/jpeg",
                        )
                    }
                ],
            }
        ],
    }

    resposta = _postar_solicitacao(
        api_cliente,
        URL_EDITAR_SOLICITACAO_UE.format(solicitacao.uuid),
        payload,
        metodo="put",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json()["title"] == "Arquivo muito grande"


def _cliente_dre(api_cliente_perfil, unidade_educacional: Any) -> APIClient:
    """Retorna um cliente DRE vinculado à diretoria da unidade."""
    cliente = api_cliente_perfil(PerfilAcesso.DRE)
    usuario_dre = Usuario.objects.get(username="usuario-DRE")

    usuario_dre.historicos_acesso.filter(
        perfil=PerfilAcesso.DRE,
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).update(
        diretoria_regional=unidade_educacional.diretoria_regional,
    )

    return cliente


def test_dre_aprova_solicitacao_e_envia_para_gme_sme(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Registra a aprovação da DRE e envia a solicitação à GME/SME."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-edicao-1",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_DRE.format(solicitacao.uuid),
        {
            "situacao": SituacaoSolicitacao.APROVADA_DRE,
            "observacoes": "Serviço necessário.",
        },
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.APROVADA_DRE,
    )
    assert resposta.json() == {
        "dados": {
            "uuid": str(analise.uuid),
            "usuario": analise.usuario_id,
            "situacao": SituacaoSolicitacao.APROVADA_DRE,
            "observacoes": "Serviço necessário.",
            "data_alteracao": DateTimeField().to_representation(
                analise.criado_em
            ),
        },
        "detail": MSG_SOLICITACAO_APROVADA_DRE.format(
            codigo=solicitacao.codigo
        ),
    }
    solicitacao.refresh_from_db()
    assert (
        solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )


def test_dre_aprovacao_rejeita_situacao_diferente_de_aprovada(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Retorna 400 quando a decisão informada não é de aprovação."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-edicao-4",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_DRE.format(solicitacao.uuid),
        {
            "situacao": SituacaoSolicitacao.REPROVADA_DRE,
            "observacoes": "Não procede.",
        },
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SITUACAO_DRE_DEVE_SER_APROVADA]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE


def test_dre_analise_retorna_404_para_solicitacao_invisivel(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Retorna 404 para solicitação que não aguarda análise da DRE."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-edicao-3",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_DRE.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_DRE},
        format="json",
    )

    assert resposta.status_code == status.HTTP_404_NOT_FOUND


def test_dre_analise_rejeita_usuario_nao_identificado() -> None:
    """Rejeita a análise direta sem usuário autenticado identificado."""
    view = SolicitacaoManutencaoDreViewSet()
    view.request = Request(
        APIRequestFactory().put(URL_APROVAR_SOLICITACAO_PELA_DRE)
    )
    view.request.user = AnonymousUser()

    with pytest.raises(NotAuthenticated, match="Usuário não identificado"):
        view.aprovar_solicitacao_pela_dre(
            view.request, "00000000-0000-0000-0000-000000000000"
        )


def test_dre_reprova_solicitacao(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Registra a reprovação da DRE e altera a situação da solicitação."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-reprovacao-1",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_DRE.format(solicitacao.uuid),
        {
            "situacao": SituacaoSolicitacao.REPROVADA_DRE,
            "observacoes": "Não procede.",
        },
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.REPROVADA_DRE,
    )
    assert resposta.json() == {
        "dados": {
            "uuid": str(analise.uuid),
            "usuario": analise.usuario_id,
            "situacao": SituacaoSolicitacao.REPROVADA_DRE,
            "observacoes": "Não procede.",
            "data_alteracao": DateTimeField().to_representation(
                analise.criado_em
            ),
        },
        "detail": MSG_SOLICITACAO_REPROVADA_DRE.format(
            codigo=solicitacao.codigo
        ),
    }
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.REPROVADA_DRE


def test_dre_reprovacao_rejeita_situacao_diferente_de_reprovada(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Retorna 400 quando a decisão informada não é de reprovação."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-reprovacao-2",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_DRE.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_DRE},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SITUACAO_DRE_DEVE_SER_REPROVADA]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE


def test_dre_solicita_revisao(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Registra a solicitação de revisão da DRE e altera a situação."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-revisao-1",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_SOLICITAR_REVISAO_PELA_DRE.format(solicitacao.uuid),
        {
            "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
            "observacoes": "Detalhar o local.",
        },
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
    )
    assert resposta.json() == {
        "dados": {
            "uuid": str(analise.uuid),
            "usuario": analise.usuario_id,
            "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
            "observacoes": "Detalhar o local.",
            "data_alteracao": DateTimeField().to_representation(
                analise.criado_em
            ),
        },
        "detail": MSG_SOLICITACAO_REVISAO_DRE.format(
            codigo=solicitacao.codigo
        ),
    }
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.NECESSIDADE_REVISAO_UE


def test_dre_revisao_rejeita_situacao_diferente_de_revisao(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
) -> None:
    """Retorna 400 quando a decisão informada não é de revisão."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-revisao-2",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_SOLICITAR_REVISAO_PELA_DRE.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.REPROVADA_DRE},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {"situacao": [MSG_SITUACAO_DRE_DEVE_SER_REVISAO]}
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE


@pytest.mark.parametrize(
    ("url", "situacao_analise"),
    [
        (
            URL_APROVAR_SOLICITACAO_PELA_DRE,
            SituacaoSolicitacao.APROVADA_DRE,
        ),
        (
            URL_REPROVAR_SOLICITACAO_PELA_DRE,
            SituacaoSolicitacao.REPROVADA_DRE,
        ),
        (
            URL_SOLICITAR_REVISAO_PELA_DRE,
            SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
        ),
    ],
)
@pytest.mark.parametrize(
    ("solicitante", "situacao_atual", "fase"),
    [
        (
            PerfisSolicitacao.DRE,
            SituacaoSolicitacao.NAO_ENVIADO_GME_SME,
            FaseSolicitacao.SOLICITACAO,
        ),
        (
            PerfisSolicitacao.DRE,
            SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
            FaseSolicitacao.SOLICITACAO,
        ),
        (
            PerfisSolicitacao.UE,
            SituacaoSolicitacao.REPROVADA_DRE,
            FaseSolicitacao.SOLICITACAO,
        ),
        (
            PerfisSolicitacao.UE,
            FaseVistoria.VISTORIA_AGUARDANDO,
            FaseSolicitacao.VISTORIA,
        ),
    ],
)
def test_dre_analise_rejeita_solicitacao_que_nao_aguarda_analise_dre(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    url: str,
    situacao_analise: str,
    solicitante: str,
    situacao_atual: str,
    fase: str,
) -> None:
    """Retorna 400 ao analisar solicitação fora da análise da DRE."""
    cliente = _cliente_dre(api_cliente_perfil, unidade_educacional_emef)
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-analise-fora-contexto",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        solicitante=solicitante,
        situacao=situacao_atual,
        fase=fase,
    )

    resposta = cliente.put(
        url.format(solicitacao.uuid),
        {"situacao": situacao_analise},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_DRE]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == situacao_atual
    assert solicitacao.fase == fase


@pytest.mark.parametrize(
    ("metodo", "url"),
    [
        ("post", URL_SOLICITACAO_UE),
        (
            "put",
            URL_EDITAR_SOLICITACAO_UE.format(
                "00000000-0000-0000-0000-000000000000"
            ),
        ),
    ],
)
def test_endpoints_ue_rejeitam_perfil_dre(
    api_cliente_perfil, metodo: str, url: str
) -> None:
    """Retorna 403 quando o perfil DRE acessa endpoints exclusivos da UE."""
    cliente = api_cliente_perfil(PerfilAcesso.DRE)

    resposta = getattr(cliente, metodo)(url, {}, format="json")

    assert resposta.status_code == status.HTTP_403_FORBIDDEN


@pytest.mark.parametrize(
    ("metodo", "url"),
    [
        ("post", URL_SOLICITACAO_DRE),
        ("put", URL_EDITAR_SOLICITACAO_DRE.format(UUID_INEXISTENTE)),
        ("put", URL_APROVAR_SOLICITACAO_PELA_DRE.format(UUID_INEXISTENTE)),
        ("put", URL_REPROVAR_SOLICITACAO_PELA_DRE.format(UUID_INEXISTENTE)),
        ("put", URL_SOLICITAR_REVISAO_PELA_DRE.format(UUID_INEXISTENTE)),
    ],
)
def test_endpoints_dre_rejeitam_perfil_ue(
    api_cliente_perfil, metodo: str, url: str
) -> None:
    """Retorna 403 quando o perfil UE acessa endpoints exclusivos da DRE."""
    cliente = api_cliente_perfil(PerfilAcesso.UE)

    resposta = getattr(cliente, metodo)(url, {}, format="json")

    assert resposta.status_code == status.HTTP_403_FORBIDDEN
    assert not SolicitacaoManutencao.objects.exists()
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_perfil_ue_pode_listar_servicos(api_cliente_perfil):
    """Permite que usuários UE listem serviços."""
    resposta = api_cliente_perfil(PerfilAcesso.UE).get("/api/v1/servicos/")

    assert resposta.status_code == status.HTTP_200_OK


@pytest.mark.parametrize(
    "perfil",
    [
        PerfilAcesso.EMPRESA,
        None,
    ],
)
def test_demais_perfis_nao_podem_listar_servicos(api_cliente_perfil, perfil):
    """Bloqueia a listagem para perfis sem permissão de acesso."""
    resposta = api_cliente_perfil(perfil).get("/api/v1/servicos/")

    assert resposta.status_code == status.HTTP_403_FORBIDDEN


def _criar_solicitacao_gme_sme(
    unidade: Any,
    usuario: Usuario,
    codigo: str,
    situacao: str = SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    **campos: Any,
) -> SolicitacaoManutencao:
    """Cria uma solicitação na situação informada para os testes da GME/SME."""
    return SolicitacaoManutencao.objects.create(
        codigo=codigo,
        tipo_atendimento=campos.pop("tipo_atendimento", "comum"),
        unidade_educacional=unidade,
        situacao=situacao,
        criado_por=usuario,
        **campos,
    )


def test_sme_lista_solicitacoes_enviadas_para_gme_sme(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """GME/SME lista só as solicitações que já chegaram a ela."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    enviada = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "gme-1",
        solicitante="dre",
        data_envio=timezone.now(),
    )
    _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "ainda-na-dre",
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.get(URL_SOLICITACOES)

    assert resposta.status_code == status.HTTP_200_OK
    resultados = resposta.json()["results"]
    assert [item["codigo"] for item in resultados] == ["gme-1"]
    assert resultados[0]["uuid"] == str(enviada.uuid)
    assert resultados[0]["solicitante"] == "DRE"
    assert resultados[0]["situacao"] == "aguardando_analise_gme_sme"
    assert resultados[0]["fase"] == "solicitacao"
    assert resultados[0]["data_envio"] is not None


def test_sme_detalhe_nao_retorna_responsaveis_da_unidade(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """O detalhe da SME não expõe responsáveis da unidade educacional."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "sme-sem-responsaveis",
        solicitante="dre",
        data_envio=timezone.now(),
    )
    assert historico_responsavel.ativo is True

    resposta = cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    assert "responsaveis" not in resposta.json()["unidade_educacional"]


def test_sme_filtra_solicitacoes_pelos_filtros_da_listagem(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """GME/SME filtra por solicitante, fase, situação, tipo e data de envio."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "alvo",
        SituacaoSolicitacao.APROVADA_GME_SME,
        tipo_atendimento="urgente",
        solicitante="dre",
        fase="vistoria",
        data_envio=timezone.make_aware(datetime(2026, 11, 10, 12)),
    )
    _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "outra",
        data_envio=timezone.make_aware(datetime(2026, 10, 1, 12)),
    )

    resposta = cliente.get(
        URL_SOLICITACOES,
        {
            "solicitante": "dre,ue",
            "fase": "vistoria",
            "situacao": "aprovada_gme_sme",
            "tipo_atendimento": "urgente",
            "data_envio_after": "2026-11-01",
            "data_envio_before": "2026-11-30",
        },
    )

    assert resposta.status_code == status.HTTP_200_OK
    assert [item["codigo"] for item in resposta.json()["results"]] == ["alvo"]


def test_sme_visualiza_solicitacao_enviada_para_gme_sme(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """GME/SME abre uma solicitação enviada a ela em modo de visualização."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef, usuario_ativo, "gme-detalhe"
    )

    resposta = cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_200_OK
    assert resposta.json()["codigo"] == "gme-detalhe"


def test_sme_nao_visualiza_solicitacao_que_ainda_esta_na_dre(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """GME/SME não acessa solicitações que ainda não chegaram a ela."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "ainda-na-ue",
        SituacaoSolicitacao.NAO_ENVIADO_DRE,
    )

    resposta = cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert resposta.status_code == status.HTTP_404_NOT_FOUND


def test_dre_enviar_para_gme_sme_mantem_a_data_de_envio_da_ue(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """A aprovação pela DRE mantém a data de envio feita pela UE."""
    cliente = api_cliente_perfil(PerfilAcesso.DRE)
    usuario_dre = Usuario.objects.get(username="usuario-DRE")
    usuario_dre.historicos_acesso.filter(
        perfil=PerfilAcesso.DRE,
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).update(
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )
    cliente.force_authenticate(user=usuario_dre)
    data_envio_ue = timezone.make_aware(datetime(2026, 1, 5, 9))
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "data-dre",
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        data_envio=data_envio_ue,
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_DRE.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_DRE},
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert solicitacao.data_envio == data_envio_ue


def test_dre_cria_solicitacao_e_envia_para_gme_sme(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Cria pela DRE uma solicitação da UE e envia para a GME/SME."""
    api_cliente.force_authenticate(user=usuario_dre)
    solicitacao_payload["diretoria_regional"] = (
        usuario_dre.diretoria_regional.codigo
    )
    solicitacao_payload["servidor_responsavel_ue"] = str(
        responsavel_unidade.uuid
    )

    resposta = _postar_solicitacao(
        api_cliente,
        f"{URL_SOLICITACAO_DRE}?enviar=true",
        solicitacao_payload,
    )

    assert resposta.status_code == status.HTTP_201_CREATED, resposta.json()
    solicitacao = SolicitacaoManutencao.objects.get(codigo="0000001")
    assert solicitacao.solicitante == "ue"
    assert solicitacao.servidor_responsavel_ue == responsavel_unidade
    assert resposta.json()["servidor_responsavel_ue"] == str(
        responsavel_unidade.uuid
    )
    assert solicitacao.unidade_educacional == unidade_educacional_emef
    assert solicitacao.diretoria_regional_id == (
        usuario_dre.diretoria_regional.id
    )
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert solicitacao.data_envio is not None
    assert resposta.json()["unidade_educacional"] == str(
        unidade_educacional_emef.uuid
    )
    assert resposta.json()["diretoria_regional"] == (
        usuario_dre.diretoria_regional.codigo
    )
    assert len(resposta.json()["servicos"][0]["arquivos"]) == 1


def test_dre_cria_solicitacao_para_ela_mesma_sem_unidade(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> None:
    """Cria a solicitação da própria DRE sem unidade e sem enviar."""
    api_cliente.force_authenticate(user=usuario_dre)
    solicitacao_payload["diretoria_regional"] = (
        usuario_dre.diretoria_regional.codigo
    )
    solicitacao_payload.pop("unidade_educacional")

    resposta = _postar_solicitacao(
        api_cliente, URL_SOLICITACAO_DRE, solicitacao_payload
    )

    assert resposta.status_code == status.HTTP_201_CREATED, resposta.json()
    assert resposta.json()["unidade_educacional"] is None
    assert resposta.json()["servidor_responsavel_ue"] is None
    solicitacao = SolicitacaoManutencao.objects.get(codigo="0000001")
    assert solicitacao.unidade_educacional is None
    assert solicitacao.solicitante == "dre"
    assert solicitacao.situacao == SituacaoSolicitacao.NAO_ENVIADO_GME_SME
    assert solicitacao.data_envio is None

    detalhe = api_cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert detalhe.status_code == status.HTTP_200_OK
    assert detalhe.json()["unidade_educacional"] is None
    diretoria = usuario_dre.diretoria_regional
    assert detalhe.json()["diretoria_regional"] == {
        "id": diretoria.id,
        "codigo": diretoria.codigo,
        "nome": diretoria.nome,
        "abreviacao": diretoria.abreviacao,
        "nome_curto": diretoria.nome_curto,
        "dados": None,
        "lote": None,
    }
    assert detalhe.json()["servidor_responsavel_ue"] is None


def test_dre_criacao_com_solicitante_ue_rejeita_unidade_de_outra_dre(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
    unidade_educacional_cemei: Unidadeeducacional,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Retorna 400 quando a unidade informada não pertence à DRE."""
    api_cliente.force_authenticate(user=usuario_dre)
    solicitacao_payload["diretoria_regional"] = (
        usuario_dre.diretoria_regional.codigo
    )
    solicitacao_payload["servidor_responsavel_ue"] = str(
        responsavel_unidade.uuid
    )
    solicitacao_payload["unidade_educacional"] = str(
        unidade_educacional_cemei.uuid
    )

    resposta = _postar_solicitacao(
        api_cliente, URL_SOLICITACAO_DRE, solicitacao_payload
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "unidade_educacional": [MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO]
    }
    assert SolicitacaoManutencao.objects.count() == 0


def test_dre_cria_solicitacao_da_ue_sem_codigo_da_diretoria_regional(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Cria pela DRE a solicitação da UE sem o código da diretoria regional."""
    api_cliente.force_authenticate(user=usuario_dre)
    solicitacao_payload["servidor_responsavel_ue"] = str(
        responsavel_unidade.uuid
    )

    resposta = _postar_solicitacao(
        api_cliente, URL_SOLICITACAO_DRE, solicitacao_payload
    )

    assert resposta.status_code == status.HTTP_201_CREATED, resposta.json()
    assert resposta.json()["diretoria_regional"] is None
    solicitacao = SolicitacaoManutencao.objects.get(codigo="0000001")
    assert solicitacao.solicitante == "ue"
    assert solicitacao.unidade_educacional == unidade_educacional_emef
    assert solicitacao.diretoria_regional is None
    assert solicitacao.servidor_responsavel_ue == responsavel_unidade

    detalhe = api_cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))

    assert detalhe.status_code == status.HTTP_200_OK
    assert detalhe.json()["diretoria_regional"] is None
    assert detalhe.json()["servidor_responsavel_ue"] == {
        "uuid": str(responsavel_unidade.uuid),
        "nome": responsavel_unidade.nome,
    }


def test_dre_criacao_com_unidade_exige_servidor_responsavel_ue(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> None:
    """Retorna 400 quando a unidade é informada sem o servidor responsável."""
    api_cliente.force_authenticate(user=usuario_dre)

    resposta = _postar_solicitacao(
        api_cliente, URL_SOLICITACAO_DRE, solicitacao_payload
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "servidor_responsavel_ue": [MSG_SERVIDOR_RESPONSAVEL_UE_OBRIGATORIO]
    }
    assert SolicitacaoManutencao.objects.count() == 0


def test_dre_criacao_sem_unidade_rejeita_servidor_responsavel_ue(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Retorna 400 quando o servidor é informado sem a unidade."""
    api_cliente.force_authenticate(user=usuario_dre)
    solicitacao_payload.pop("unidade_educacional")
    solicitacao_payload["servidor_responsavel_ue"] = str(
        responsavel_unidade.uuid
    )

    resposta = _postar_solicitacao(
        api_cliente, URL_SOLICITACAO_DRE, solicitacao_payload
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "servidor_responsavel_ue": [MSG_SERVIDOR_RESPONSAVEL_UE_SEM_UNIDADE]
    }
    assert SolicitacaoManutencao.objects.count() == 0


def test_dre_criacao_rejeita_codigo_de_outra_diretoria_regional(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> None:
    """Não cria a solicitação quando o código não é da DRE do usuário."""
    api_cliente.force_authenticate(user=usuario_dre)
    DiretoriaRegional.objects.create(
        codigo="DRE99", nome="Outra DRE", abreviacao="OUT"
    )
    solicitacao_payload["diretoria_regional"] = "DRE99"
    solicitacao_payload.pop("unidade_educacional")

    resposta = _postar_solicitacao(
        api_cliente, URL_SOLICITACAO_DRE, solicitacao_payload
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "diretoria_regional": [MSG_DRE_DIFERENTE_DO_USUARIO]
    }
    assert SolicitacaoManutencao.objects.count() == 0


def _payload_solicitacao_dre(
    solicitacao_payload: dict[str, Any], usuario_dre: Usuario
) -> dict[str, Any]:
    """Retorna o payload de uma solicitação da DRE para ela mesma."""
    payload = dict(solicitacao_payload)
    payload.pop("unidade_educacional")
    payload["diretoria_regional"] = usuario_dre.diretoria_regional.codigo
    return payload


def _criar_solicitacao_pela_dre(
    cliente: APIClient, payload: dict[str, Any]
) -> dict[str, Any]:
    """Cria pela API uma solicitação da DRE sem enviá-la."""
    resposta = _postar_solicitacao(cliente, URL_SOLICITACAO_DRE, payload)
    assert resposta.status_code == status.HTTP_201_CREATED, resposta.json()
    return resposta.json()


def test_dre_edita_solicitacao_e_envia_para_gme_sme(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> None:
    """Atualiza a solicitação criada pela DRE e registra o envio."""
    api_cliente.force_authenticate(user=usuario_dre)
    payload = _payload_solicitacao_dre(solicitacao_payload, usuario_dre)
    criada = _criar_solicitacao_pela_dre(api_cliente, payload)
    payload["informacoes_adicionais"] = "Atualizada pela DRE."
    payload["servicos"] = [dict(solicitacao_payload["servicos"][0])]
    payload["servicos"][0]["uuid"] = criada["servicos"][0]["uuid"]
    payload["servicos"][0]["arquivos"] = [
        {"uuid": criada["servicos"][0]["arquivos"][0]["uuid"]}
    ]

    resposta = _postar_solicitacao(
        api_cliente,
        URL_EDITAR_SOLICITACAO_DRE.format(criada["uuid"]) + "?enviar=true",
        payload,
        metodo="put",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    assert resposta.json()["situacao"] == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    solicitacao = SolicitacaoManutencao.objects.get(uuid=criada["uuid"])
    assert solicitacao.informacoes_adicionais == "Atualizada pela DRE."
    assert solicitacao.data_envio is not None
    assert solicitacao.servicos_manutencao.get().fotos.count() == 1
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    )
    assert analise.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    assert analise.usuario == usuario_dre


def test_dre_edicao_permite_outro_usuario_da_mesma_dre(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> None:
    """Permite que outro usuário da mesma DRE edite a solicitação."""
    api_cliente.force_authenticate(user=usuario_dre)
    payload = _payload_solicitacao_dre(solicitacao_payload, usuario_dre)
    criada = _criar_solicitacao_pela_dre(api_cliente, payload)
    outro_usuario = Usuario.objects.create(
        username="outro-usuario-dre",
        nome="Outro Gestor DRE",
        is_active=True,
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=outro_usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=usuario_dre.diretoria_regional,
    )
    api_cliente.force_authenticate(user=outro_usuario)

    resposta = _postar_solicitacao(
        api_cliente,
        URL_EDITAR_SOLICITACAO_DRE.format(criada["uuid"]) + "?enviar=true",
        payload,
        metodo="put",
    )

    assert resposta.status_code == status.HTTP_200_OK
    solicitacao = SolicitacaoManutencao.objects.get(uuid=criada["uuid"])
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert (
        HistoricoSituacaoSolicitacao.objects.filter(
            solicitacao_manutencao=solicitacao
        ).count()
        == 2
    )


def test_sme_aprova_solicitacao_e_envia_para_vistoria(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Registra a aprovação da GME/SME e envia a solicitação à vistoria."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef, usuario_ativo, "gme-aprovacao"
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {
            "situacao": SituacaoSolicitacao.APROVADA_GME_SME,
            "observacoes": "Aprovada para vistoria.",
        },
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.APROVADA_GME_SME,
    )
    assert resposta.json() == {
        "dados": {
            "uuid": str(analise.uuid),
            "usuario": analise.usuario_id,
            "situacao": SituacaoSolicitacao.APROVADA_GME_SME,
            "observacoes": "Aprovada para vistoria.",
            "data_alteracao": DateTimeField().to_representation(
                analise.criado_em
            ),
        },
        "detail": MSG_SOLICITACAO_APROVADA_GME_SME.format(
            codigo=solicitacao.codigo
        ),
    }
    solicitacao.refresh_from_db()
    assert solicitacao.fase == FaseSolicitacao.VISTORIA
    assert solicitacao.situacao == FaseVistoria.VISTORIA_AGUARDANDO
    detalhe = cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))
    assert detalhe.status_code == status.HTTP_200_OK


def test_sme_aprova_solicitacao_de_origem_dre(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Aprova pela GME/SME uma solicitação criada com origem DRE."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        None,
        usuario_ativo,
        "gme-aprovacao-dre",
        solicitante=PerfisSolicitacao.DRE,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    assert resposta.json()["detail"] == (
        MSG_SOLICITACAO_APROVADA_GME_SME.format(codigo=solicitacao.codigo)
    )
    solicitacao.refresh_from_db()
    assert solicitacao.fase == FaseSolicitacao.VISTORIA
    assert solicitacao.situacao == FaseVistoria.VISTORIA_AGUARDANDO


def test_sme_aprovacao_rejeita_situacao_diferente_de_aprovada(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 400 quando a decisão informada não é de aprovação."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef, usuario_ativo, "gme-situacao"
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_DRE},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SITUACAO_GME_SME_DEVE_SER_APROVADA]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert (
        solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )


def test_sme_aprovacao_rejeita_solicitacao_ja_aprovada(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 400 quando a solicitação não aguarda análise da GME/SME."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "gme-ja-aprovada",
        FaseVistoria.VISTORIA_AGUARDANDO,
        fase=FaseSolicitacao.VISTORIA,
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_sme_aprovacao_retorna_404_para_solicitacao_invisivel(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 404 para solicitação que ainda não chegou à GME/SME."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "gme-ainda-na-dre",
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.parametrize("perfil", [PerfilAcesso.UE, PerfilAcesso.DRE])
def test_sme_aprovacao_rejeita_outros_perfis(
    api_cliente_perfil, perfil: str
) -> None:
    """Retorna 403 quando um perfil diferente de GME/SME tenta aprovar."""
    cliente = api_cliente_perfil(perfil)

    resposta = cliente.put(
        URL_APROVAR_SOLICITACAO_PELA_SME.format(UUID_INEXISTENTE),
        {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_403_FORBIDDEN


def test_sme_reprova_solicitacao(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Registra a reprovação da GME/SME e atualiza a situação."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef, usuario_ativo, "gme-reprovacao"
    )

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {
            "situacao": SituacaoSolicitacao.REPROVADA_GME_SME,
            "observacoes": "Serviço não procede.",
        },
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.REPROVADA_GME_SME,
    )
    assert resposta.json() == {
        "dados": {
            "uuid": str(analise.uuid),
            "usuario": analise.usuario_id,
            "situacao": SituacaoSolicitacao.REPROVADA_GME_SME,
            "observacoes": "Serviço não procede.",
            "data_alteracao": DateTimeField().to_representation(
                analise.criado_em
            ),
        },
        "detail": MSG_SOLICITACAO_REPROVADA_GME_SME.format(
            codigo=solicitacao.codigo
        ),
    }
    solicitacao.refresh_from_db()
    assert solicitacao.fase == FaseSolicitacao.SOLICITACAO
    assert solicitacao.situacao == SituacaoSolicitacao.REPROVADA_GME_SME
    detalhe = cliente.get(URL_SOLICITACAO.format(solicitacao.uuid))
    assert detalhe.status_code == status.HTTP_200_OK


def test_sme_solicita_revisao_da_solicitacao(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Registra a revisão da GME/SME e atualiza a situação."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef, usuario_ativo, "gme-revisao"
    )

    resposta = cliente.put(
        URL_SOLICITAR_REVISAO_PELA_SME.format(solicitacao.uuid),
        {
            "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
            "observacoes": "Complementar orçamento.",
        },
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
    )
    assert resposta.json() == {
        "dados": {
            "uuid": str(analise.uuid),
            "usuario": analise.usuario_id,
            "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
            "observacoes": "Complementar orçamento.",
            "data_alteracao": DateTimeField().to_representation(
                analise.criado_em
            ),
        },
        "detail": MSG_SOLICITACAO_REVISAO_GME_SME.format(
            codigo=solicitacao.codigo
        ),
    }
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE
    assert solicitacao.fase == FaseSolicitacao.SOLICITACAO


def test_sme_revisao_rejeita_situacao_diferente_de_necessidade_revisao(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 400 quando a decisão informada não é de revisão."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef, usuario_ativo, "gme-revisao-situacao"
    )

    resposta = cliente.put(
        URL_SOLICITAR_REVISAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SITUACAO_GME_SME_DEVE_SER_REVISAO]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_sme_revisao_rejeita_solicitacao_fora_da_analise(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 400 se a solicitação não aguarda análise da GME/SME."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "gme-revisao-ja-reprovada",
        SituacaoSolicitacao.REPROVADA_GME_SME,
    )

    resposta = cliente.put(
        URL_SOLICITAR_REVISAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_sme_reprova_solicitacao_de_origem_dre(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Reprova pela GME/SME uma solicitação criada com origem DRE."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        None,
        usuario_ativo,
        "gme-reprovacao-dre",
        solicitante=PerfisSolicitacao.DRE,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_200_OK, resposta.json()
    assert resposta.json()["detail"] == (
        MSG_SOLICITACAO_REPROVADA_GME_SME.format(codigo=solicitacao.codigo)
    )
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.REPROVADA_GME_SME


def test_sme_reprovacao_rejeita_situacao_diferente_de_reprovada(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 400 quando a decisão informada não é de reprovação."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef, usuario_ativo, "gme-reprovacao-situacao"
    )

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SITUACAO_GME_SME_DEVE_SER_REPROVADA]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert (
        solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )


def test_sme_reprovacao_rejeita_solicitacao_ja_reprovada(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 400 quando a solicitação não aguarda análise da GME/SME."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "gme-ja-reprovada",
        SituacaoSolicitacao.REPROVADA_GME_SME,
    )

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert resposta.json() == {
        "situacao": [MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_sme_reprovacao_retorna_404_para_solicitacao_invisivel(
    api_cliente_perfil,
    unidade_educacional_emef: Any,
    usuario_ativo: Usuario,
) -> None:
    """Retorna 404 para solicitação que ainda não chegou à GME/SME."""
    cliente = api_cliente_perfil(PerfilAcesso.SME)
    solicitacao = _criar_solicitacao_gme_sme(
        unidade_educacional_emef,
        usuario_ativo,
        "gme-reprovacao-na-dre",
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_SME.format(solicitacao.uuid),
        {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_404_NOT_FOUND


@pytest.mark.parametrize("perfil", [PerfilAcesso.UE, PerfilAcesso.DRE])
def test_sme_reprovacao_rejeita_outros_perfis(
    api_cliente_perfil, perfil: str
) -> None:
    """Retorna 403 quando um perfil diferente de GME/SME tenta reprovar."""
    cliente = api_cliente_perfil(perfil)

    resposta = cliente.put(
        URL_REPROVAR_SOLICITACAO_PELA_SME.format(UUID_INEXISTENTE),
        {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
        format="json",
    )

    assert resposta.status_code == status.HTTP_403_FORBIDDEN


def _criar_solicitacao_dre_via_api(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> dict[str, Any]:
    """Cria pela API, como DRE, uma solicitação não enviada."""
    api_cliente.force_authenticate(user=usuario_dre)
    payload = _payload_solicitacao_dre(solicitacao_payload, usuario_dre)
    return _criar_solicitacao_pela_dre(api_cliente, payload)


def test_dre_exclui_solicitacao_nao_enviada_para_gme_sme(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> None:
    """Exclui logicamente e impede uma segunda exclusão."""
    criada = _criar_solicitacao_dre_via_api(
        api_cliente, solicitacao_payload, usuario_dre
    )
    url = URL_DELETE_SOLICITACAO_DRE.format(criada["uuid"])

    resposta = api_cliente.delete(url)

    assert resposta.status_code == status.HTTP_204_NO_CONTENT
    solicitacao = SolicitacaoManutencao.dm_objects.get(uuid=criada["uuid"])
    assert solicitacao.deletado_em is not None
    assert solicitacao.deletado_por == usuario_dre
    assert api_cliente.delete(url).status_code == status.HTTP_404_NOT_FOUND


def test_dre_nao_exclui_solicitacao_enviada_para_gme_sme(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
) -> None:
    """Preserva a solicitação já enviada para a GME/SME."""
    criada = _criar_solicitacao_dre_via_api(
        api_cliente, solicitacao_payload, usuario_dre
    )
    SolicitacaoManutencao.objects.filter(uuid=criada["uuid"]).update(
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )

    resposta = api_cliente.delete(
        URL_DELETE_SOLICITACAO_DRE.format(criada["uuid"])
    )

    assert resposta.status_code == status.HTTP_400_BAD_REQUEST
    assert "situacao" in resposta.json()
    assert SolicitacaoManutencao.objects.filter(uuid=criada["uuid"]).exists()


def test_dre_exclusao_rejeita_usuario_nao_identificado() -> None:
    """Rejeita exclusão direta sem usuário autenticado identificado."""
    view = SolicitacaoManutencaoDreViewSet()
    view.request = Request(APIRequestFactory().delete("/"))
    view.request.user = AnonymousUser()

    with pytest.raises(NotAuthenticated, match="Usuário não identificado"):
        view.deletar_solicitacao_dre(
            view.request, "00000000-0000-0000-0000-000000000000"
        )


def test_dre_nao_exclui_solicitacao_de_outra_dre(
    api_cliente: APIClient,
    solicitacao_payload: dict[str, Any],
    usuario_dre: Usuario,
    diretoria_regional_ipiranga: DiretoriaRegional,
) -> None:
    """Responde 404 para solicitação fora da DRE do usuário."""
    criada = _criar_solicitacao_dre_via_api(
        api_cliente, solicitacao_payload, usuario_dre
    )

    historico_acesso = usuario_dre.historicos_acesso.get(
        data_fim__isnull=True,
        deletado_em__isnull=True,
    )
    historico_acesso.diretoria_regional = diretoria_regional_ipiranga
    historico_acesso.save(update_fields=["diretoria_regional"])

    resposta = api_cliente.delete(
        URL_DELETE_SOLICITACAO_DRE.format(criada["uuid"])
    )

    assert resposta.status_code == status.HTTP_404_NOT_FOUND
    assert SolicitacaoManutencao.objects.filter(uuid=criada["uuid"]).exists()


def test_exclusao_pela_dre_exige_perfil_dre(
    api_cliente_ue: APIClient,
) -> None:
    """Impede a exclusão pela rota da DRE por usuário com perfil UE."""
    resposta = api_cliente_ue.delete(
        URL_DELETE_SOLICITACAO_DRE.format(UUID_INEXISTENTE)
    )

    assert resposta.status_code == status.HTTP_403_FORBIDDEN
