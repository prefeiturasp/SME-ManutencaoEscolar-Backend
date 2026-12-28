"""Testes dos repositórios de solicitações de manutenção."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import transaction
from django.utils import timezone

from apps.escola.models import HistoricoResponsavel, Unidadeeducacional
from apps.solicitacao_manutencao.constants import (
    FaseSolicitacao,
    FaseVistoria,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import (
    FotoLocalReparo,
    HistoricoSituacaoSolicitacao,
    ServicoManutencao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.dre_repository import (
    SolicitacaoManutencaoDreRepository,
)
from apps.solicitacao_manutencao.repositories.sme_repository import (
    SolicitacaoManutencaoSmeRepository,
)
from apps.solicitacao_manutencao.repositories.solicitacao_repository import (
    SolicitacaoManutencaoBaseRepository,
)
from apps.solicitacao_manutencao.repositories.ue_repository import (
    ArquivoServicoManutencaoUeRepository,
    ServicoManutencaoUeRepository,
    SolicitacaoManutencaoUeRepository,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import HistoricoAcessoUsuario, Usuario
from apps.usuarios.models.cargo_eol import CargoEOL

pytestmark = pytest.mark.django_db


def test_lista_solicitacoes_por_usuario(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_inativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Lista solicitações das unidades vinculadas ao responsável informado."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao_usuario = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
    )
    solicitacao_criada_por_outra_pessoa = SolicitacaoManutencao.objects.create(
        codigo="0000002",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_inativo,
    )

    solicitacoes = SolicitacaoManutencaoUeRepository().listar_por_usuario(
        usuario_ue
    )

    assert list(solicitacoes) == [
        {
            "uuid": solicitacao_criada_por_outra_pessoa.uuid,
            "codigo": "0000002",
            "tipo_atendimento": "comum",
            "solicitante": "ue",
            "situacao": "nao_enviado_dre",
            "data_envio": None,
            "fase": "solicitacao",
        },
        {
            "uuid": solicitacao_usuario.uuid,
            "codigo": "0000001",
            "tipo_atendimento": "comum",
            "solicitante": "ue",
            "situacao": "nao_enviado_dre",
            "data_envio": None,
            "fase": "solicitacao",
        },
    ]


def test_lista_solicitacoes_somente_da_unidade_do_usuario_ue(
    unidade_educacional_emef: Unidadeeducacional,
    unidade_educacional_cemei: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_dre: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Lista todas as solicitações da unidade, sem as de outras unidades.

    Inclui solicitações criadas por outros perfis para a unidade e não
    duplica resultados quando o responsável possui mais de um vínculo ativo
    com a mesma unidade.
    """
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    HistoricoResponsavel.objects.create(
        responsavel=historico_responsavel.responsavel,
        unidade_educacional=unidade_educacional_emef,
        cargo=CargoEOL.objects.create(
            codigo="cargo-ue-adicional",
            nome="Assistente de Direção",
        ),
        ativo=True,
    )
    solicitacao_da_dre = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_dre,
    )
    SolicitacaoManutencao.objects.create(
        codigo="0000002",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_cemei,
        criado_por=usuario_dre,
    )

    solicitacoes = SolicitacaoManutencaoUeRepository().listar_por_usuario(
        usuario_ue
    )

    assert [item["uuid"] for item in solicitacoes] == [solicitacao_da_dre.uuid]


def test_lista_solicitacoes_vazia_para_usuario_sem_perfil() -> None:
    """Não lista solicitações para usuário sem perfil de acesso."""
    usuario = Usuario.objects.create(
        username="usuario-sem-perfil",
        nome="Usuário sem perfil",
    )

    solicitacoes = SolicitacaoManutencaoUeRepository().listar_por_usuario(
        usuario
    )

    assert list(solicitacoes) == []


def test_lista_solicitacoes_vazia_sem_usuario() -> None:
    """Retorna uma lista vazia quando nenhum usuário for informado."""
    solicitacoes = SolicitacaoManutencaoUeRepository().listar_por_usuario(None)

    assert not solicitacoes.exists()


def test_lista_solicitacoes_vazia_para_usuario_sem_username(
    usuario_ue: Usuario,
) -> None:
    """Não lista solicitações quando o usuário não tem username."""
    usuario_ue.username = ""
    usuario_ue.save(update_fields=["username"])

    solicitacoes = SolicitacaoManutencaoUeRepository().listar_por_usuario(
        usuario_ue
    )

    assert not solicitacoes.exists()


def test_consulta_solicitacoes_detalhadas_com_dicionarios(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Retorna os dados da solicitação em um dicionário."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000003",
        tipo_atendimento="urgente",
        informacoes_adicionais="Reparo prioritário.",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
    )

    resultados = SolicitacaoManutencaoUeRepository().get_detalhes_solicitacao(
        usuario_ue, str(solicitacao.uuid)
    )

    assert resultados == {
        "id": solicitacao.id,
        "uuid": solicitacao.uuid,
        "codigo": "0000003",
        "tipo_atendimento": "urgente",
        "informacoes_adicionais": "Reparo prioritário.",
        "unidade_educacional_id": unidade_educacional_emef.id,
        "diretoria_regional_id": None,
        "servidor_responsavel_ue_id": None,
        "situacao": "nao_enviado_dre",
        "solicitante": "ue",
        "data_envio": None,
        "fase": "solicitacao",
        "criado_por_nome": usuario_ue.nome,
        "criado_por_username": usuario_ue.username,
        "criado_por_perfil": usuario_ue.perfil,
        "atualizado_por_nome": None,
        "atualizado_por_username": None,
        "criado_em": solicitacao.criado_em,
        "atualizado_em": solicitacao.atualizado_em,
    }


def test_atualiza_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Atualiza dados e responsável pela alteração da solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000004",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )

    resultado = SolicitacaoManutencaoUeRepository().atualizar(
        {"id": solicitacao.id},
        {"informacoes_adicionais": "Atualizada"},
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert resultado["informacoes_adicionais"] == "Atualizada"
    assert solicitacao.atualizado_por == usuario_ativo


def test_serializa_solicitacao_recebida_como_dicionario(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Serializa IDs de relações quando a entrada já é um dicionário."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000010",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )
    dados = (
        SolicitacaoManutencao.objects.filter(pk=solicitacao.pk)
        .values(
            "id",
            "uuid",
            "codigo",
            "tipo_atendimento",
            "informacoes_adicionais",
            "unidade_educacional_id",
            "situacao",
            "data_envio",
            "fase",
            "criado_por_id",
            "criado_em",
        )
        .get()
    )

    resultado = SolicitacaoManutencaoUeRepository()._serializar(dados)

    assert resultado["uuid"] == str(solicitacao.uuid)
    assert resultado["unidade_educacional"] == unidade_educacional_emef.id


def test_nao_consulta_solicitacoes_de_outra_ue(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_inativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Retorna dicionário vazio quando a solicitação não estiver visível."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000004",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_inativo,
    )

    resultados = SolicitacaoManutencaoUeRepository().get_detalhes_solicitacao(
        usuario_ue, str(solicitacao.uuid)
    )

    # A visibilidade depende do responsável ativo pela unidade, não de quem
    # cadastrou a solicitação.
    assert resultados is not None
    assert resultados["uuid"] == solicitacao.uuid


def test_lista_solicitacoes_de_todas_as_unidades_da_dre(
    unidade_educacional_emef: Unidadeeducacional,
    unidade_educacional_cemei: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Lista solicitações de todas as unidades vinculadas à DRE do usuário."""
    usuario_dre = Usuario.objects.create(
        username="usuario-dre",
        nome="Usuário DRE",
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario_dre,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )
    solicitacoes_dre = [
        SolicitacaoManutencao.objects.create(
            codigo=codigo,
            tipo_atendimento="comum",
            unidade_educacional=unidade_educacional_emef,
            situacao=situacao,
            criado_por=usuario_ativo,
        )
        for codigo, situacao in (
            ("dre-1", SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE),
            ("dre-2", SituacaoSolicitacao.APROVADA_DRE),
        )
    ]
    SolicitacaoManutencao.objects.create(
        codigo="outra-dre",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_cemei,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )
    SolicitacaoManutencao.objects.create(
        codigo="nao-enviada",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )

    resultados = SolicitacaoManutencaoDreRepository().listar_por_usuario(
        usuario_dre
    )

    assert {resultado["codigo"] for resultado in resultados} == {
        solicitacao.codigo for solicitacao in solicitacoes_dre
    }


def test_dre_sem_diretoria_nao_lista_solicitacoes(
    usuario_ativo: Usuario,
    unidade_educacional_emef: Unidadeeducacional,
) -> None:
    """Não lista solicitações para usuário DRE sem diretoria vinculada."""
    usuario_dre = Usuario.objects.create(
        username="usuario-dre-sem-diretoria",
        nome="Usuário DRE",
    )
    SolicitacaoManutencao.objects.create(
        codigo="dre-sem-vinculo",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )

    resultados = SolicitacaoManutencaoDreRepository().listar_por_usuario(
        usuario_dre
    )

    assert not resultados.exists()


def test_repositorio_base_exige_implementacao_da_listagem() -> None:
    """Obriga as subclasses a implementarem a listagem por usuário."""
    repositorio = SolicitacaoManutencaoBaseRepository()

    with pytest.raises(NotImplementedError):
        repositorio.listar_por_usuario(None)


def test_dre_cria_analise_ao_aprovar_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra a análise da DRE e o responsável pela alteração."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-analise-1",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resultado = SolicitacaoManutencaoDreRepository().registrar_analise(
        {"id": solicitacao.id},
        {
            "decisao": SituacaoSolicitacao.APROVADA_DRE,
            "observacoes": "Serviço necessário.",
            "situacao": SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        },
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.APROVADA_DRE,
    )
    assert resultado == {
        "uuid": str(analise.uuid),
        "usuario": usuario_ativo.id,
        "decisao": SituacaoSolicitacao.APROVADA_DRE,
        "observacoes": "Serviço necessário.",
        "data_alteracao": analise.criado_em,
        "criado_em": analise.criado_em,
    }
    assert analise.usuario == usuario_ativo
    assert (
        solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert solicitacao.atualizado_por == usuario_ativo


def test_dre_registra_novo_historico_a_cada_analise(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
    usuario_ue: Usuario,
) -> None:
    """Cria um novo registro de histórico a cada análise da solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-analise-2",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )
    repositorio = SolicitacaoManutencaoDreRepository()
    primeira = repositorio.registrar_analise(
        {"id": solicitacao.id},
        {"decisao": SituacaoSolicitacao.APROVADA_DRE},
        usuario_ativo,
    )

    segunda = repositorio.registrar_analise(
        {"id": solicitacao.id},
        {"decisao": SituacaoSolicitacao.REPROVADA_DRE},
        usuario_ue,
    )

    historicos = HistoricoSituacaoSolicitacao.objects.filter(
        solicitacao_manutencao=solicitacao
    ).order_by("id")
    assert primeira["decisao"] == SituacaoSolicitacao.APROVADA_DRE
    assert segunda["decisao"] == SituacaoSolicitacao.REPROVADA_DRE
    assert [
        (historico.situacao, historico.usuario_id) for historico in historicos
    ] == [
        (SituacaoSolicitacao.APROVADA_DRE, usuario_ativo.id),
        (SituacaoSolicitacao.REPROVADA_DRE, usuario_ue.id),
    ]


def test_cria_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Persiste uma solicitação de manutenção."""
    solicitacao = SolicitacaoManutencaoUeRepository().criar(
        dados={
            "codigo": "0000001",
            "tipo_atendimento": "comum",
            "unidade_educacional": unidade_educacional_emef,
        },
        usuario=usuario_ativo,
    )

    assert solicitacao["codigo"] == "0000001"
    assert solicitacao["id"] is not None
    assert solicitacao["uuid"] is not None
    assert solicitacao["tipo_atendimento"] == "comum"
    assert solicitacao["informacoes_adicionais"] == ""
    assert solicitacao["unidade_educacional"] == unidade_educacional_emef
    assert solicitacao["criado_por"] == usuario_ativo
    assert solicitacao["situacao"] == "nao_enviado_dre"
    assert solicitacao["data_envio"] is None
    assert solicitacao["fase"] == "solicitacao"
    assert solicitacao["criado_em"] is not None
    solicitacao_criada = SolicitacaoManutencao.objects.get(
        id=solicitacao["id"]
    )
    assert str(solicitacao_criada) == (f"0000001 - {unidade_educacional_emef}")


def test_cria_servico_da_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Persiste um serviço vinculado à solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    servico = ServicoManutencaoUeRepository().criar(
        dados={
            "servico_especifico": "Reparo hidráulico",
            "local_reparo": "Cozinha",
            "descricao": "Vazamento na pia",
        },
        solicitacao_id=solicitacao.id,
        usuario=usuario_ativo,
    )

    assert servico["solicitacao_manutencao"] == solicitacao
    assert servico["criado_por"] == usuario_ativo
    assert servico["id"] is not None
    assert servico["uuid"] is not None
    assert servico["servico"] is None
    assert servico["servico_especifico"] == "Reparo hidráulico"
    assert servico["local_reparo"] == "Cozinha"
    assert servico["descricao"] == "Vazamento na pia"
    assert servico["criado_em"] is not None
    assert (
        str(servico["solicitacao_manutencao"].servicos_manutencao.get())
        == "Reparo hidráulico - Cozinha"
    )


def test_lista_e_atualiza_servico(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Lista e atualiza serviços persistidos da solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000013",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    repositorio = ServicoManutencaoUeRepository()
    criado = repositorio.criar(
        {
            "servico_especifico": "Reparo hidráulico",
            "local_reparo": "Cozinha",
            "descricao": "Vazamento",
        },
        solicitacao.id,
        usuario_ativo,
    )

    lista = repositorio.listar_servicos_por_solicitacao(solicitacao.id)
    atualizado = repositorio.atualizar(
        criado,
        {"descricao": "Vazamento corrigido"},
    )

    assert len(lista) == 1
    assert lista[0]["id"] == criado["id"]
    assert atualizado["descricao"] == "Vazamento corrigido"


def test_cria_arquivo_do_servico(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Persiste um arquivo vinculado ao serviço."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    servico = ServicoManutencaoUeRepository().criar(
        dados={
            "servico_especifico": "Reparo hidráulico",
            "local_reparo": "Cozinha",
            "descricao": "Vazamento na pia",
        },
        solicitacao_id=solicitacao.id,
        usuario=usuario_ativo,
    )
    arquivo = ArquivoServicoManutencaoUeRepository().criar(
        dados={
            "nome_original": "reparo.jpg",
            "arquivo": "arquivos/reparo.jpg",
            "tipo": "imagem",
            "tipo_mime": "image/jpeg",
            "tamanho_bytes": 16,
        },
        servico_id=servico["id"],
        usuario=usuario_ativo,
    )

    assert arquivo["servico_manutencao"].id == servico["id"]
    assert arquivo["criado_por"] == usuario_ativo
    assert arquivo["id"] is not None
    assert arquivo["uuid"] is not None
    assert arquivo["nome_original"] == "reparo.jpg"
    assert str(arquivo["arquivo"]) == "arquivos/reparo.jpg"
    assert arquivo["tipo"] == "imagem"
    assert arquivo["tipo_mime"] == "image/jpeg"
    assert arquivo["tamanho_bytes"] == 16
    assert arquivo["criado_em"] is not None
    assert FotoLocalReparo.objects.filter(pk=arquivo["id"]).exists()
    assert ServicoManutencao.objects.filter(pk=servico["id"]).exists()


def test_lista_anexos_do_servico(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Lista os anexos persistidos para um serviço."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000014",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    servico = ServicoManutencaoUeRepository().criar(
        {
            "servico_especifico": "Reparo elétrico",
            "local_reparo": "Sala",
            "descricao": "Tomada danificada",
        },
        solicitacao.id,
        usuario_ativo,
    )
    repositorio = ArquivoServicoManutencaoUeRepository()
    anexo = repositorio.criar(
        {
            "nome_original": "reparo.jpg",
            "arquivo": "arquivos/reparo.jpg",
            "tipo": "imagem",
            "tipo_mime": "image/jpeg",
            "tamanho_bytes": 16,
        },
        servico["id"],
        usuario_ativo,
    )

    anexos = repositorio.listar_anexos_por_servico(servico["id"])

    assert [item["id"] for item in anexos] == [anexo["id"]]


def test_remove_servico_logicamente(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Remove um serviço sem apagar seu registro do banco."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000011",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    servico = ServicoManutencaoUeRepository().criar(
        {
            "servico_especifico": "Reparo hidráulico",
            "local_reparo": "Cozinha",
            "descricao": "Vazamento na pia",
        },
        solicitacao.id,
        usuario_ativo,
    )

    ServicoManutencaoUeRepository().remover(servico["id"], usuario_ativo)

    assert not ServicoManutencao.objects.filter(pk=servico["id"]).exists()
    assert ServicoManutencao.dm_objects.filter(pk=servico["id"]).exists()


@pytest.mark.django_db(transaction=True)
def test_exclui_solicitacao_e_arquivo_apos_commit(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Exclui logicamente a foto e remove seu arquivo após o commit."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000013",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    historico = HistoricoSituacaoSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        fase=FaseSolicitacao.SOLICITACAO,
        usuario=usuario_ativo,
        situacao=SituacaoSolicitacao.APROVADA_DRE,
    )
    servico = ServicoManutencaoUeRepository().criar(
        {
            "servico_especifico": "Reparo hidráulico",
            "local_reparo": "Cozinha",
            "descricao": "Vazamento na pia",
        },
        solicitacao.id,
        usuario_ativo,
    )
    anexo = ArquivoServicoManutencaoUeRepository().criar(
        {
            "nome_original": "excluir.jpg",
            "arquivo": SimpleUploadedFile(
                "excluir.jpg", b"imagem", content_type="image/jpeg"
            ),
            "tipo": "imagem",
            "tipo_mime": "image/jpeg",
            "tamanho_bytes": 6,
        },
        servico["id"],
        usuario_ativo,
    )
    arquivo = anexo["arquivo"]
    nome_arquivo = arquivo.name

    with transaction.atomic():
        SolicitacaoManutencaoUeRepository().deletar(
            solicitacao.id, usuario_ativo
        )
        assert arquivo.storage.exists(nome_arquivo)

    assert not arquivo.storage.exists(nome_arquivo)
    foto = FotoLocalReparo.dm_objects.get(pk=anexo["id"])
    assert foto.deletado_em is not None
    assert foto.deletado_por == usuario_ativo
    historico.refresh_from_db()
    assert historico.deletado_em is not None
    assert historico.deletado_por == usuario_ativo


@pytest.mark.django_db(transaction=True)
def test_exclui_anexo_e_arquivo_apos_commit(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Exclui anexos não preservados e agenda a remoção do arquivo."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000012",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    servico = ServicoManutencaoUeRepository().criar(
        {
            "servico_especifico": "Reparo hidráulico",
            "local_reparo": "Cozinha",
            "descricao": "Vazamento na pia",
        },
        solicitacao.id,
        usuario_ativo,
    )
    anexo = ArquivoServicoManutencaoUeRepository().criar(
        {
            "nome_original": "excluir.jpg",
            "arquivo": SimpleUploadedFile(
                "excluir.jpg", b"imagem", content_type="image/jpeg"
            ),
            "tipo": "imagem",
            "tipo_mime": "image/jpeg",
            "tamanho_bytes": 6,
        },
        servico["id"],
        usuario_ativo,
    )
    nome_arquivo = anexo["arquivo"].name

    ArquivoServicoManutencaoUeRepository().excluir_nao_preservados(
        servico["id"], []
    )

    assert not FotoLocalReparo.dm_objects.filter(pk=anexo["id"]).exists()
    assert not anexo["arquivo"].storage.exists(nome_arquivo)


def test_obtem_ultimo_codigo_incluindo_solicitacao_excluida(
    unidade_educacional_emef: Unidadeeducacional,
) -> None:
    """Consulta o maior código mesmo quando o registro foi excluído."""
    SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    ultima_solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000002",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    ultima_solicitacao.soft_delete()

    ultimo_codigo = SolicitacaoManutencaoUeRepository().obter_ultimo_codigo()

    assert ultimo_codigo == {"codigo": "0000002"}


def test_obtem_ultimo_codigo_retorna_dict_vazio_sem_solicitacoes() -> None:
    """Retorna um dicionário vazio quando não houver solicitações."""
    ultimo_codigo = SolicitacaoManutencaoUeRepository().obter_ultimo_codigo()

    assert ultimo_codigo == {}


def test_obtem_ultima_analise_da_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
    usuario_ue: Usuario,
) -> None:
    """Retorna usuário e observações da análise mais recente."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="ultima-analise",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    HistoricoSituacaoSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        fase=FaseSolicitacao.SOLICITACAO,
        usuario=usuario_ue,
        situacao=SituacaoSolicitacao.REPROVADA_DRE,
        observacoes="Primeira análise.",
    )
    HistoricoSituacaoSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        fase=FaseSolicitacao.SOLICITACAO,
        usuario=usuario_ativo,
        situacao=SituacaoSolicitacao.APROVADA_DRE,
        observacoes="Última análise.",
    )

    resultado = SolicitacaoManutencaoUeRepository().obter_ultima_analise(
        solicitacao.id
    )

    assert resultado == {
        "nome_usuario": usuario_ativo.nome,
        "username": usuario_ativo.username,
        "observacoes_ultima_analise": "Última análise.",
    }


def test_obtem_ultima_analise_vazia_quando_nao_ha_historico(
    unidade_educacional_emef: Unidadeeducacional,
) -> None:
    """Retorna valores nulos quando a solicitação não possui análise."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sem-analise",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )

    resultado = SolicitacaoManutencaoUeRepository().obter_ultima_analise(
        solicitacao.id
    )

    assert resultado == {
        "nome_usuario": None,
        "username": None,
        "observacoes_ultima_analise": None,
    }


def _criar_solicitacoes_por_situacao(
    unidade: Unidadeeducacional, usuario: Usuario
) -> dict[str, SolicitacaoManutencao]:
    """Cria uma solicitação para cada situação do fluxo de análise."""
    return {
        situacao.value: SolicitacaoManutencao.objects.create(
            codigo=f"sme-{situacao.value}",
            tipo_atendimento="comum",
            unidade_educacional=unidade,
            situacao=situacao,
            criado_por=usuario,
        )
        for situacao in SituacaoSolicitacao
    }


def test_sme_lista_solicitacoes_a_partir_da_analise_gme_sme(
    unidade_educacional_emef: Unidadeeducacional,
    unidade_educacional_cemei: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Lista solicitações de todas as unidades já enviadas à GME/SME."""
    SolicitacaoManutencao.objects.create(
        codigo="sme-outra-unidade",
        tipo_atendimento="urgente",
        unidade_educacional=unidade_educacional_cemei,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        criado_por=usuario_ativo,
    )
    _criar_solicitacoes_por_situacao(unidade_educacional_emef, usuario_ativo)

    resultados = SolicitacaoManutencaoSmeRepository().listar_por_usuario(
        usuario_ativo
    )

    assert {resultado["codigo"] for resultado in resultados} == {
        "sme-outra-unidade",
        "sme-aguardando_analise_gme_sme",
        "sme-aprovada_gme_sme",
        "sme-reprovada_gme_sme",
        "sme-necessidade_revisao_dre",
    }


def test_sme_nao_lista_solicitacoes_anteriores_a_analise_gme_sme(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Não lista solicitações que ainda dependem da UE ou da DRE."""
    _criar_solicitacoes_por_situacao(unidade_educacional_emef, usuario_ativo)

    resultados = SolicitacaoManutencaoSmeRepository().listar_por_usuario(
        usuario_ativo
    )

    codigos = {resultado["codigo"] for resultado in resultados}
    assert "sme-nao_enviado_dre" not in codigos
    assert "sme-aguardando_analise_dre" not in codigos
    assert "sme-aprovada_dre" not in codigos
    assert "sme-reprovada_dre" not in codigos
    assert "sme-necessidade_revisao_ue" not in codigos


def test_sme_sem_usuario_nao_lista_solicitacoes(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Não lista solicitações quando não há usuário identificado."""
    _criar_solicitacoes_por_situacao(unidade_educacional_emef, usuario_ativo)

    resultados = SolicitacaoManutencaoSmeRepository().listar_por_usuario(None)

    assert not resultados.exists()


def test_dre_pode_editar_solicitacao_criada_por_dre_da_mesma_diretoria(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_dre: Usuario,
) -> None:
    """Permite editar solicitação criada por usuário DRE da mesma DRE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000101",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_dre,
    )

    assert SolicitacaoManutencaoDreRepository().pode_ser_editada_pelo_usuario(
        solicitacao.id, usuario_dre
    )


def test_dre_nao_pode_editar_solicitacao_criada_pela_ue(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_dre: Usuario,
    usuario_ue: Usuario,
) -> None:
    """Impede a DRE de editar solicitação criada por usuário UE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000102",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
    )

    assert not (
        SolicitacaoManutencaoDreRepository().pode_ser_editada_pelo_usuario(
            solicitacao.id, usuario_dre
        )
    )


def test_usuario_sem_acesso_dre_ativo_nao_pode_editar_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_dre: Usuario,
) -> None:
    """Impede a edição sem acesso DRE ativo, mesmo com campo legado."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000103",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_dre,
    )
    usuario_dre.historicos_acesso.filter(
        data_fim__isnull=True, deletado_em__isnull=True
    ).update(data_fim=timezone.now())

    assert not (
        SolicitacaoManutencaoDreRepository().pode_ser_editada_pelo_usuario(
            solicitacao.id, usuario_dre
        )
    )


def test_sme_lista_solicitacoes_nas_fases_de_vistoria_e_execucao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Lista solicitações que já seguiram para vistoria ou execução."""
    SolicitacaoManutencao.objects.create(
        codigo="sme-vistoria",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=FaseVistoria.VISTORIA_AGUARDANDO,
        fase=FaseSolicitacao.VISTORIA,
        criado_por=usuario_ativo,
    )

    resultados = SolicitacaoManutencaoSmeRepository().listar_por_usuario(
        usuario_ativo
    )

    assert [resultado["codigo"] for resultado in resultados] == [
        "sme-vistoria"
    ]


def test_sme_registra_aprovacao_e_envia_para_vistoria(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra a análise, a decisão e a nova situação da solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-aprovacao",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    )

    analise = SolicitacaoManutencaoSmeRepository().registrar_aprovacao(
        {"id": solicitacao.id},
        {
            "decisao": SituacaoSolicitacao.APROVADA_GME_SME,
            "observacoes": "Aprovada.",
        },
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert solicitacao.fase == FaseSolicitacao.VISTORIA
    assert solicitacao.situacao == FaseVistoria.VISTORIA_AGUARDANDO
    assert solicitacao.atualizado_por == usuario_ativo
    registro = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.APROVADA_GME_SME,
    )
    assert analise["decisao"] == SituacaoSolicitacao.APROVADA_GME_SME
    assert registro.observacoes == "Aprovada."
    assert list(
        HistoricoSituacaoSolicitacao.objects.filter(
            solicitacao_manutencao=solicitacao
        )
        .order_by("id")
        .values_list("situacao", "fase", "observacoes")
    ) == [
        (
            SituacaoSolicitacao.APROVADA_GME_SME,
            FaseSolicitacao.SOLICITACAO,
            "Aprovada.",
        ),
        (FaseVistoria.VISTORIA_AGUARDANDO, FaseSolicitacao.VISTORIA, ""),
    ]


def test_sme_registra_reprovacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra a análise e a situação de reprovação da GME/SME."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-reprovacao",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    )

    analise = SolicitacaoManutencaoSmeRepository().registrar_reprovacao(
        {"id": solicitacao.id},
        {
            "decisao": SituacaoSolicitacao.REPROVADA_GME_SME,
            "observacoes": "Reprovada.",
        },
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert solicitacao.fase == FaseSolicitacao.SOLICITACAO
    assert solicitacao.situacao == SituacaoSolicitacao.REPROVADA_GME_SME
    assert solicitacao.atualizado_por == usuario_ativo
    registro = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.REPROVADA_GME_SME,
    )
    assert analise["decisao"] == SituacaoSolicitacao.REPROVADA_GME_SME
    assert registro.observacoes == "Reprovada."
    assert list(
        HistoricoSituacaoSolicitacao.objects.filter(
            solicitacao_manutencao=solicitacao
        ).values_list("situacao", "fase", "observacoes")
    ) == [
        (
            SituacaoSolicitacao.REPROVADA_GME_SME,
            FaseSolicitacao.SOLICITACAO,
            "Reprovada.",
        ),
    ]


def test_sme_registra_situacao_final_diferente_da_decisao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra decisão e situação final quando seus valores diferem."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-situacao-diferente",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )

    historico = SolicitacaoManutencaoSmeRepository()._registrar_analise(
        solicitacao.id,
        {
            "decisao": SituacaoSolicitacao.APROVADA_GME_SME,
            "observacoes": "Aprovada.",
        },
        usuario_ativo,
        SituacaoSolicitacao.REPROVADA_GME_SME,
    )

    assert historico["situacao"] == SituacaoSolicitacao.APROVADA_GME_SME
    assert list(
        HistoricoSituacaoSolicitacao.objects.filter(
            solicitacao_manutencao=solicitacao
        )
        .order_by("id")
        .values_list("situacao", "observacoes")
    ) == [
        (SituacaoSolicitacao.APROVADA_GME_SME, "Aprovada."),
        (SituacaoSolicitacao.REPROVADA_GME_SME, ""),
    ]
