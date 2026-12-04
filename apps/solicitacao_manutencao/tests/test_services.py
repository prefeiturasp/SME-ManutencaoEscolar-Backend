"""Testes dos serviços de solicitações de manutenção."""

from typing import Any
from unittest.mock import Mock
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core.services.anexo_service import AnexoService
from apps.escola.models import HistoricoResponsavel, Unidadeeducacional
from apps.solicitacao_manutencao.constants import (
    MSG_SOLICITACAO_APROVADA_DRE,
    MSG_SOLICITACAO_REPROVADA_DRE,
    MSG_SOLICITACAO_REVISAO_DRE,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import (
    FotoLocalReparo,
    HistoricoAnaliseSolicitacao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.ue_repository import (
    ArquivoServicoManutencaoUeRepository,
    ServicoManutencaoUeRepository,
    SolicitacaoManutencaoUeRepository,
)
from apps.solicitacao_manutencao.services.solicitacao_service import (
    SolicitacaoManutencaoService,
    registrar_envio,
    validar_situacao_editavel,
)
from apps.solicitacao_manutencao.services.ue_services import (
    SolicitacaoManutencaoUeService,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import Usuario
from apps.usuarios.models.cargo_eol import CargoEOL

pytestmark = pytest.mark.django_db


def test_lista_solicitacoes_visiveis_para_usuario(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_inativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Lista as solicitações da unidade vinculada ao usuário da UE."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao_visivel = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
    )
    SolicitacaoManutencao.objects.create(
        codigo="0000002",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_inativo,
    )

    resultado = SolicitacaoManutencaoService().listar_por_usuario(usuario_ue)

    assert list(resultado) == [
        {
            "uuid": SolicitacaoManutencao.objects.get(codigo="0000002").uuid,
            "codigo": "0000002",
            "tipo_atendimento": "comum",
            "solicitante": "ue",
            "situacao": "nao_enviado_dre",
            "data_envio": None,
            "fase": "solicitacao",
        },
        {
            "uuid": solicitacao_visivel.uuid,
            "codigo": "0000001",
            "tipo_atendimento": "comum",
            "solicitante": "ue",
            "situacao": "nao_enviado_dre",
            "data_envio": None,
            "fase": "solicitacao",
        },
    ]


def test_lista_e_detalha_solicitacoes_para_usuario_dre(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Usa o repositório da DRE para usuários com perfil DRE."""
    cargo_dre = CargoEOL.objects.create(
        codigo="7780",
        nome="Diretor regional",
        perfil=PerfilAcesso.DRE,
    )
    usuario_dre = Usuario.objects.create(
        username="usuario-dre-service",
        nome="Usuário DRE",
        cargo=cargo_dre,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-service",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )
    SolicitacaoManutencao.objects.create(
        codigo="nao-enviada",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )
    service = SolicitacaoManutencaoService()

    resultado = service.listar_por_usuario(usuario_dre)
    detalhes = service.get_detalhes_solicitacao(
        usuario_dre, str(solicitacao.uuid)
    )

    assert [item["codigo"] for item in resultado] == ["dre-service"]
    assert detalhes is not None
    assert detalhes["uuid"] == solicitacao.uuid
    assert "nome_usuario" not in detalhes
    assert "username" not in detalhes
    assert "observacoes" not in detalhes


def test_detalha_solicitacao_com_ultima_analise_para_usuario_ue(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Inclui os dados da análise mais recente para o perfil UE."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="ue-service",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
    )
    HistoricoAnaliseSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        usuario=usuario_ue,
        decisao=SituacaoSolicitacao.REPROVADA_DRE,
        observacoes="Primeira análise.",
    )
    HistoricoAnaliseSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        usuario=usuario_ativo,
        decisao=SituacaoSolicitacao.APROVADA_DRE,
        observacoes="Última análise.",
    )

    detalhes = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario_ue, str(solicitacao.uuid)
    )

    assert detalhes is not None
    assert detalhes["nome_usuario"] == usuario_ativo.nome
    assert detalhes["username"] == usuario_ativo.username
    assert detalhes["observacoes"] == "Última análise."


def test_detalha_solicitacao_sem_analise_para_ue_fora_de_revisao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Omite a análise para UE quando a solicitação não está em revisão."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="ue-service-aprovada",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ue,
        situacao=SituacaoSolicitacao.APROVADA_DRE,
    )
    HistoricoAnaliseSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        usuario=usuario_ativo,
        decisao=SituacaoSolicitacao.APROVADA_DRE,
        observacoes="Aprovada.",
    )

    detalhes = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario_ue, str(solicitacao.uuid)
    )

    assert detalhes is not None
    assert "nome_usuario" not in detalhes
    assert "username" not in detalhes
    assert "observacoes" not in detalhes


def test_inicializar_com_dependencias_informadas() -> None:
    """Utiliza as dependências informadas na inicialização do serviço."""
    repository = SolicitacaoManutencaoUeRepository()
    servico_repository = ServicoManutencaoUeRepository()
    arquivo_repository = ArquivoServicoManutencaoUeRepository()
    anexo_service = AnexoService()

    service = SolicitacaoManutencaoUeService(
        repository=repository,
        servico_repository=servico_repository,
        arquivo_repository=arquivo_repository,
        anexo_service=anexo_service,
    )

    assert service.repository is repository
    assert service.servico_repository is servico_repository
    assert service.arquivo_repository is arquivo_repository
    assert service.anexo_service is anexo_service


def test_criar_servico_com_arquivo(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Cria e associa um arquivo validado ao serviço de manutenção."""
    arquivo = SimpleUploadedFile(
        "reparo.jpg",
        b"conteudo da foto",
        content_type="image/jpeg",
    )
    dados: dict[str, Any] = {
        "tipo_atendimento": "comum",
        "unidade_educacional": unidade_educacional_emef,
        "servicos": [
            {
                "servico_especifico": "Reparo hidráulico",
                "local_reparo": "Cozinha",
                "descricao": "Vazamento na pia",
                "arquivos": [{"arquivo": arquivo}],
            }
        ],
    }

    resultado = SolicitacaoManutencaoUeService().criar(dados, usuario_ativo)

    arquivo_criado = resultado["servicos"][0]["arquivos"][0]
    assert arquivo_criado["nome_original"] == "reparo.jpg"
    assert arquivo_criado["tipo"] == "imagem"
    assert arquivo_criado["criado_por"] == usuario_ativo
    assert FotoLocalReparo.objects.filter(id=arquivo_criado["id"]).exists()


def test_sincronizar_arquivos_preserva_arquivos_existentes_e_adiciona_novos(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Mantém os anexos existentes e inclui os novos na lista final."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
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
    arquivo_existente = ArquivoServicoManutencaoUeRepository().criar(
        {
            "nome_original": "existente.jpg",
            "arquivo": SimpleUploadedFile(
                "existente.jpg",
                b"arquivo existente",
                content_type="image/jpeg",
            ),
            "tipo": "imagem",
            "tipo_mime": "image/jpeg",
            "tamanho_bytes": 17,
        },
        servico["id"],
        usuario_ativo,
    )

    novo_arquivo = SimpleUploadedFile(
        "novo.jpg",
        b"arquivo novo",
        content_type="image/jpeg",
    )

    resultado = SolicitacaoManutencaoUeService()._sincronizar_arquivos(
        servico_id=servico["id"],
        dados=[
            {"uuid": arquivo_existente["uuid"]},
            {"arquivo": novo_arquivo},
        ],
        usuario=usuario_ativo,
    )

    assert [str(item["uuid"]) for item in resultado] == [
        str(arquivo_existente["uuid"]),
        str(resultado[-1]["uuid"]),
    ]
    assert len(resultado) == 2
    assert resultado[0]["nome_original"] == "existente.jpg"
    assert resultado[1]["nome_original"] == "novo.jpg"


def test_atualiza_solicitacao_sem_alterar_servicos(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Atualiza somente os campos principais da solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000013",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )

    resultado = SolicitacaoManutencaoUeService().atualizar(
        {"id": solicitacao.id, "situacao": solicitacao.situacao},
        {"informacoes_adicionais": "Atualizada"},
        usuario_ativo,
    )

    assert resultado["informacoes_adicionais"] == "Atualizada"
    assert "servicos" not in resultado


def test_atualiza_e_envia_solicitacao_para_analise(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra situação e data ao enviar solicitação editada."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000018",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )

    resultado = SolicitacaoManutencaoUeService().atualizar(
        {"id": solicitacao.id, "situacao": solicitacao.situacao},
        {"informacoes_adicionais": "Enviada"},
        usuario_ativo,
        enviar=True,
    )

    assert resultado["situacao"] == SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
    assert resultado["data_envio"] is not None


def test_nao_atualiza_solicitacao_em_situacao_nao_editavel(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Impede edição quando a solicitação aguarda análise da DRE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000017",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )

    solicitacao_service = SolicitacaoManutencaoUeService()

    with pytest.raises(ValidationError, match="só pode ser editada"):
        solicitacao_service.atualizar(
            {"id": solicitacao.id, "situacao": solicitacao.situacao},
            {"informacoes_adicionais": "Não deve ser salva"},
            usuario_ativo,
        )

    solicitacao.refresh_from_db()
    assert solicitacao.informacoes_adicionais == ""
    assert solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE


def test_sincroniza_servicos_removendo_existentes_e_criando_novos(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Remove serviços omitidos e cadastra os serviços novos enviados."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000014",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        criado_por=usuario_ativo,
    )
    existente = ServicoManutencaoUeRepository().criar(
        {
            "servico_especifico": "Serviço antigo",
            "local_reparo": "Cozinha",
            "descricao": "Descrição antiga",
        },
        solicitacao.id,
        usuario_ativo,
    )

    resultado = SolicitacaoManutencaoUeService()._sincronizar_servicos(
        solicitacao.id,
        [
            {
                "servico_especifico": "Serviço novo",
                "local_reparo": "Sala",
                "descricao": "Descrição nova",
                "arquivos": [],
            }
        ],
        usuario_ativo,
    )

    assert len(resultado) == 1
    assert resultado[0]["servico_especifico"] == "Serviço novo"
    assert not ServicoManutencaoUeRepository.model.objects.filter(
        pk=existente["id"]
    ).exists()


def test_rejeita_servico_que_nao_pertence_a_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Rejeita UUID de serviço desconhecido na atualização."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000015",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )

    solicitacao_service = SolicitacaoManutencaoUeService()

    with pytest.raises(ValidationError, match="Serviço não encontrado"):
        solicitacao_service._sincronizar_servicos(
            solicitacao.id,
            [{"uuid": str(uuid4()), "arquivos": []}],
            usuario_ativo,
        )


def test_rejeita_arquivo_que_nao_pertence_ao_servico(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Rejeita UUID de anexo desconhecido na atualização."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000016",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )
    servico = ServicoManutencaoUeRepository().criar(
        {
            "servico_especifico": "Serviço",
            "local_reparo": "Sala",
            "descricao": "Descrição",
        },
        solicitacao.id,
        usuario_ativo,
    )

    solicitacao_service = SolicitacaoManutencaoUeService()

    with pytest.raises(ValidationError, match="Arquivo não encontrado"):
        solicitacao_service._sincronizar_arquivos(
            servico["id"], [{"uuid": str(uuid4())}], usuario_ativo
        )


def test_criar_solicitacoes_com_codigos_crescentes_de_sete_digitos(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Gera códigos sequenciais com sete dígitos."""
    service = SolicitacaoManutencaoUeService()

    def criar_solicitacao() -> dict[str, Any]:
        """Cria uma solicitação com os dados mínimos necessários."""
        return service.criar(
            {
                "tipo_atendimento": "comum",
                "unidade_educacional": unidade_educacional_emef,
                "servicos": [
                    {
                        "servico_especifico": "Reparo hidráulico",
                        "local_reparo": "Cozinha",
                        "descricao": "Vazamento na pia",
                        "arquivos": [],
                    }
                ],
            },
            usuario_ativo,
        )

    primeira_solicitacao = criar_solicitacao()
    segunda_solicitacao = criar_solicitacao()

    assert primeira_solicitacao["codigo"] == "0000001"
    assert segunda_solicitacao["codigo"] == "0000002"


def test_validar_situacao_editavel_aceita_situacao_permitida() -> None:
    """Não levanta erro quando a situação está entre as editáveis."""
    validar_situacao_editavel(
        {"situacao": SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE},
        [SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE],
    )


def test_validar_situacao_editavel_rejeita_situacao_nao_permitida() -> None:
    """Informa as situações editáveis ao rejeitar a edição."""
    with pytest.raises(
        ValidationError,
        match="Não enviada para a DRE ou Necessidade de revisão \\(UE\\)",
    ):
        validar_situacao_editavel(
            {"situacao": SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE},
            [
                SituacaoSolicitacao.NAO_ENVIADO_DRE,
                SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
            ],
        )


def test_registrar_envio_define_situacao_e_data_sem_alterar_original() -> None:
    """Retorna novos dados com situação de destino e data de envio."""
    dados = {"informacoes_adicionais": "Teste"}

    resultado = registrar_envio(
        dados, SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )

    assert resultado["situacao"] == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert resultado["data_envio"] is not None
    assert resultado["informacoes_adicionais"] == "Teste"
    assert "situacao" not in dados


def test_aprovar_registra_analise_e_envia_para_gme_sme(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra a aprovação da DRE e envia a solicitação à GME/SME."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-servico-1",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resultado = SolicitacaoManutencaoUeService().aprovar(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {"decisao": SituacaoSolicitacao.APROVADA_DRE},
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert resultado["analise"]["decisao"] == SituacaoSolicitacao.APROVADA_DRE
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert resultado["mensagem"] == MSG_SOLICITACAO_APROVADA_DRE.format(
        codigo=solicitacao.codigo
    )


def test_reprovar_registra_analise_e_reprova_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra a reprovação da DRE e altera a situação da solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-servico-3",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resultado = SolicitacaoManutencaoUeService().reprovar(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {
            "decisao": SituacaoSolicitacao.REPROVADA_DRE,
            "observacoes": "Não procede.",
        },
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    analise = HistoricoAnaliseSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao
    )
    assert resultado["analise"]["decisao"] == SituacaoSolicitacao.REPROVADA_DRE
    assert analise.observacoes == "Não procede."
    assert solicitacao.situacao == SituacaoSolicitacao.REPROVADA_DRE
    assert solicitacao.data_envio is None
    assert resultado["mensagem"] == MSG_SOLICITACAO_REPROVADA_DRE.format(
        codigo=solicitacao.codigo
    )


def test_solicitar_revisao_registra_analise_e_altera_situacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra a revisão da DRE e envia a solicitação para revisão da UE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-servico-4",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
    )

    resultado = SolicitacaoManutencaoUeService().solicitar_revisao(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {
            "decisao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
            "observacoes": "Detalhar o local.",
        },
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    analise = HistoricoAnaliseSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao
    )
    assert resultado["analise"]["decisao"] == (
        SituacaoSolicitacao.NECESSIDADE_REVISAO_UE
    )
    assert analise.observacoes == "Detalhar o local."
    assert solicitacao.situacao == SituacaoSolicitacao.NECESSIDADE_REVISAO_UE
    assert solicitacao.data_envio is None
    assert resultado["mensagem"] == MSG_SOLICITACAO_REVISAO_DRE.format(
        codigo=solicitacao.codigo
    )


def test_lista_e_detalha_solicitacoes_para_usuario_sme(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Usa o repositório da GME/SME para usuários com perfil SME."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-service",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        criado_por=usuario_ativo,
    )
    SolicitacaoManutencao.objects.create(
        codigo="aguardando-dre",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ativo,
    )
    service = SolicitacaoManutencaoService()

    resultado = service.listar_por_usuario(usuario_ativo)
    detalhes = service.get_detalhes_solicitacao(
        usuario_ativo, str(solicitacao.uuid)
    )
    nao_visivel = service.get_detalhes_solicitacao(
        usuario_ativo,
        str(SolicitacaoManutencao.objects.get(codigo="aguardando-dre").uuid),
    )

    assert [item["codigo"] for item in resultado] == ["sme-service"]
    assert detalhes is not None
    assert detalhes["codigo"] == "sme-service"
    assert nao_visivel is None


def test_detalhar_solicitacao_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas ao consultar detalhes da solicitação."""
    erro = RuntimeError("falha na consulta")
    repository = Mock()
    repository.get_detalhes_solicitacao.side_effect = erro
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.solicitacao_service.logger",
        logger_mock,
    )
    service = SolicitacaoManutencaoService(repository=repository)

    with pytest.raises(RuntimeError, match="falha na consulta"):
        service.get_detalhes_solicitacao(None, "solicitacao-uuid")

    logger_mock.exception.assert_called_once_with(
        "Falha ao consultar os detalhes da solicitação solicitacao-uuid "
        "para o usuário não identificado."
    )


def test_ue_deletar_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas ao excluir uma solicitação."""
    erro = RuntimeError("falha ao excluir")
    repository = Mock()
    repository.deletar.side_effect = erro
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.ue_services.logger",
        logger_mock,
    )
    service = SolicitacaoManutencaoUeService(repository=repository)
    solicitacao = {
        "id": 10,
        "codigo": "0000010",
        "situacao": SituacaoSolicitacao.NAO_ENVIADO_DRE,
    }
    usuario = Mock(uuid="usuario-uuid")

    with pytest.raises(RuntimeError, match="falha ao excluir"):
        service.deletar(solicitacao, usuario)

    logger_mock.exception.assert_called_once_with(
        "Falha ao excluir a solicitação 0000010 pelo usuário usuario-uuid."
    )


def test_ue_criar_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas ao criar uma solicitação."""
    erro = RuntimeError("falha ao criar")
    repository = Mock()
    repository.obter_ultimo_codigo.return_value = {"codigo": "0000000"}
    repository.criar.side_effect = erro
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.ue_services.logger",
        logger_mock,
    )
    service = SolicitacaoManutencaoUeService(repository=repository)
    usuario = Mock(uuid="usuario-uuid")

    with pytest.raises(RuntimeError, match="falha ao criar"):
        service.criar({"servicos": []}, usuario)

    logger_mock.exception.assert_called_once_with(
        "Falha ao criar solicitação de manutenção para o usuário usuario-uuid."
    )


def test_ue_atualizar_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas ao atualizar uma solicitação."""
    erro = RuntimeError("falha ao atualizar")
    repository = Mock()
    repository.atualizar.side_effect = erro
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.ue_services.logger",
        logger_mock,
    )
    service = SolicitacaoManutencaoUeService(repository=repository)
    solicitacao = {
        "id": 11,
        "codigo": "0000011",
        "situacao": SituacaoSolicitacao.NAO_ENVIADO_DRE,
    }
    usuario = Mock(uuid="usuario-uuid")

    with pytest.raises(RuntimeError, match="falha ao atualizar"):
        service.atualizar(solicitacao, {}, usuario)

    logger_mock.exception.assert_called_once_with(
        "Falha ao atualizar a solicitação 0000011 pelo usuário usuario-uuid."
    )


def test_ue_registrar_analise_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas ao persistir a análise da DRE."""
    erro = RuntimeError("falha ao registrar análise")
    dre_repository = Mock()
    dre_repository.registrar_analise.side_effect = erro
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.ue_services.logger",
        logger_mock,
    )
    service = SolicitacaoManutencaoUeService(dre_repository=dre_repository)
    solicitacao = {"id": 12, "codigo": "0000012"}

    with pytest.raises(RuntimeError, match="falha ao registrar análise"):
        service.solicitar_revisao(solicitacao, {}, Mock())

    logger_mock.exception.assert_called_once_with(
        "Falha ao registrar análise da solicitação 0000012"
    )


def test_ue_criar_propaga_validation_error_sem_registrar_log(monkeypatch):
    """Propaga validações da criação sem registrá-las como falhas."""
    erro = ValidationError("Dados da solicitação inválidos.")
    repository = Mock()
    repository.obter_ultimo_codigo.return_value = {"codigo": "0000000"}
    repository.criar.side_effect = erro
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.ue_services.logger",
        logger_mock,
    )
    service = SolicitacaoManutencaoUeService(repository=repository)

    with pytest.raises(ValidationError):
        service.criar({"servicos": []}, Mock(uuid="usuario-uuid"))

    logger_mock.exception.assert_not_called()


def test_ue_registrar_analise_propaga_validation_error_sem_registrar_log(
    monkeypatch,
):
    """Propaga validações da análise da DRE sem log de falha inesperada."""
    erro = ValidationError("Dados da análise inválidos.")
    dre_repository = Mock()
    dre_repository.registrar_analise.side_effect = erro
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.solicitacao_manutencao.services.ue_services.logger",
        logger_mock,
    )
    service = SolicitacaoManutencaoUeService(dre_repository=dre_repository)
    solicitacao = {"id": 12, "codigo": "0000012"}

    with pytest.raises(ValidationError):
        service.solicitar_revisao(solicitacao, {}, Mock())

    logger_mock.exception.assert_not_called()
