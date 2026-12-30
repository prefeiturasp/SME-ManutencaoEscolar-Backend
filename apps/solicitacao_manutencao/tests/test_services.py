"""Testes dos serviços de solicitações de manutenção."""

from typing import Any
from uuid import uuid4

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.core.services.anexo_service import AnexoService
from apps.escola.models import (
    DiretoriaRegional,
    HistoricoResponsavel,
    ResponsavelUnidade,
    Unidadeeducacional,
)
from apps.solicitacao_manutencao.constants import (
    MSG_DRE_DIFERENTE_DO_USUARIO,
    MSG_EDICAO_PERMITIDA_APENAS_A_MESMA_DRE,
    MSG_EXCLUSAO_PERMITIDA_APENAS_NAO_ENVIADA_GME_SME,
    MSG_SOLICITACAO_APROVADA_DRE,
    MSG_SOLICITACAO_APROVADA_GME_SME,
    MSG_SOLICITACAO_COM_REGISTRO_DE_ENVIO_GME_SME,
    MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_DRE,
    MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME,
    MSG_SOLICITACAO_REPROVADA_DRE,
    MSG_SOLICITACAO_REPROVADA_GME_SME,
    MSG_SOLICITACAO_REVISAO_DRE,
    MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO,
    FaseSolicitacao,
    FaseVistoria,
    PerfisSolicitacao,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import (
    FotoLocalReparo,
    HistoricoSituacaoSolicitacao,
    ServicoManutencao,
    SolicitacaoManutencao,
)
from apps.solicitacao_manutencao.repositories.ue_repository import (
    ArquivoServicoManutencaoUeRepository,
    ServicoManutencaoUeRepository,
    SolicitacaoManutencaoUeRepository,
)
from apps.solicitacao_manutencao.services.dre_services import (
    SolicitacaoManutencaoDreService,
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
from apps.usuarios.models import HistoricoAcessoUsuario, Usuario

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
    usuario_dre = Usuario.objects.create(
        username="usuario-dre-service",
        nome="Usuário DRE",
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario_dre,
        perfil=PerfilAcesso.DRE,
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
    assert detalhes["servidor_responsavel_ue_id"] is None
    assert detalhes["unidade_educacional_id"] == unidade_educacional_emef.id
    assert "nome_usuario" not in detalhes
    assert "username" not in detalhes
    assert "observacoes_ultima_analise" not in detalhes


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

    detalhes = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario_ue, str(solicitacao.uuid)
    )

    assert detalhes is not None
    assert detalhes["nome_usuario"] == usuario_ativo.nome
    assert detalhes["username"] == usuario_ativo.username
    assert detalhes["observacoes_ultima_analise"] == "Última análise."


def test_detalha_solicitacao_com_servidor_responsavel_ue_para_usuario_sme(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Inclui o servidor responsável da UE para o perfil SME."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-service",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        servidor_responsavel_ue=responsavel_unidade,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        criado_por=usuario_ativo,
    )

    detalhes = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario_ativo, str(solicitacao.uuid)
    )

    assert detalhes is not None
    assert detalhes["servidor_responsavel_ue_id"] == responsavel_unidade.id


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
    HistoricoSituacaoSolicitacao.objects.create(
        solicitacao_manutencao=solicitacao,
        fase=FaseSolicitacao.SOLICITACAO,
        usuario=usuario_ativo,
        situacao=SituacaoSolicitacao.APROVADA_DRE,
        observacoes="Aprovada.",
    )

    detalhes = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario_ue, str(solicitacao.uuid)
    )

    assert detalhes is not None
    assert "nome_usuario" not in detalhes
    assert "username" not in detalhes
    assert "observacoes_ultima_analise" not in detalhes


def test_detalha_solicitacao_reprovada_dre_inclui_analise_para_ue(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_ativo: Usuario,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Inclui a mensagem da DRE quando a solicitação foi reprovada."""
    usuario_ue.username = historico_responsavel.responsavel.registro_funcional
    usuario_ue.save(update_fields=["username"])
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="ue-service-reprovada-dre",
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

    detalhes = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario_ue, str(solicitacao.uuid)
    )

    assert detalhes is not None
    assert detalhes["observacoes_ultima_analise"] == "Serviço não procede."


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

    resultado = SolicitacaoManutencaoUeService().aprovar_pela_dre(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {"situacao": SituacaoSolicitacao.APROVADA_DRE},
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert resultado["analise"]["situacao"] == SituacaoSolicitacao.APROVADA_DRE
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
            "situacao": SituacaoSolicitacao.REPROVADA_DRE,
            "observacoes": "Não procede.",
        },
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.REPROVADA_DRE,
    )
    assert (
        resultado["analise"]["situacao"] == SituacaoSolicitacao.REPROVADA_DRE
    )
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
            "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
            "observacoes": "Detalhar o local.",
        },
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    analise = HistoricoSituacaoSolicitacao.objects.get(
        solicitacao_manutencao=solicitacao,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
    )
    assert resultado["analise"]["situacao"] == (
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


def _dados_solicitacao_dre(
    usuario: Usuario,
    unidade: Unidadeeducacional | None = None,
) -> dict[str, Any]:
    """Retorna os dados mínimos de uma solicitação criada pela DRE."""
    diretoria_regional = (
        usuario.historicos_acesso.filter(
            perfil=PerfilAcesso.DRE,
            data_fim__isnull=True,
            deletado_em__isnull=True,
        )
        .select_related("diretoria_regional")
        .first()
    )
    dados: dict[str, Any] = {
        "tipo_atendimento": "comum",
        "diretoria_regional": (
            diretoria_regional.diretoria_regional
            if diretoria_regional
            else None
        ),
        "servicos": [
            {
                "servico_especifico": "Reparo hidráulico",
                "local_reparo": "Sala da DRE",
                "descricao": "Vazamento no banheiro",
                "arquivos": [],
            }
        ],
    }
    if unidade is not None:
        dados["unidade_educacional"] = unidade
    return dados


def test_dre_cria_solicitacao_para_ela_mesma_sem_enviar(
    usuario_dre: Usuario,
) -> None:
    """Cria a solicitação da DRE sem unidade e como não enviada."""
    resultado = SolicitacaoManutencaoDreService().criar(
        _dados_solicitacao_dre(usuario_dre), usuario_dre
    )

    solicitacao = SolicitacaoManutencao.objects.get(uuid=resultado["uuid"])
    assert resultado["codigo"] == "0000001"
    assert solicitacao.unidade_educacional is None
    assert solicitacao.diretoria_regional == (usuario_dre.diretoria_regional)
    assert solicitacao.solicitante == "dre"
    assert solicitacao.situacao == SituacaoSolicitacao.NAO_ENVIADO_GME_SME
    assert solicitacao.data_envio is None
    assert solicitacao.criado_por == usuario_dre
    assert solicitacao.servicos_manutencao.count() == 1
    assert solicitacao.historico_situacoes.count() == 1
    assert list(
        solicitacao.historico_situacoes.values_list("situacao", flat=True)
    ) == [SituacaoSolicitacao.NAO_ENVIADO_GME_SME]


def test_dre_cria_solicitacao_para_unidade_e_envia_para_gme_sme(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_dre: Usuario,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Cria pela DRE uma solicitação com solicitante UE e a envia."""
    dados = _dados_solicitacao_dre(usuario_dre, unidade_educacional_emef)
    dados["servidor_responsavel_ue"] = responsavel_unidade

    resultado = SolicitacaoManutencaoDreService().criar(
        dados,
        usuario_dre,
        enviar=True,
    )

    solicitacao = SolicitacaoManutencao.objects.get(uuid=resultado["uuid"])
    assert resultado["servidor_responsavel_ue"] == responsavel_unidade
    assert solicitacao.solicitante == "ue"
    assert solicitacao.servidor_responsavel_ue == responsavel_unidade
    assert solicitacao.unidade_educacional == unidade_educacional_emef
    assert solicitacao.diretoria_regional == (usuario_dre.diretoria_regional)
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert solicitacao.data_envio is not None
    historico = solicitacao.historico_situacoes.get()
    assert historico.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    assert historico.usuario == usuario_dre


def test_dre_lista_e_detalha_solicitacao_criada_para_ela_mesma(
    usuario_dre: Usuario,
) -> None:
    """Lista e detalha para a DRE a solicitação sem unidade educacional."""
    resultado = SolicitacaoManutencaoDreService().criar(
        _dados_solicitacao_dre(usuario_dre), usuario_dre
    )
    service = SolicitacaoManutencaoService()

    listagem = service.listar_por_usuario(usuario_dre)
    detalhes = service.get_detalhes_solicitacao(usuario_dre, resultado["uuid"])

    assert [item["codigo"] for item in listagem] == [resultado["codigo"]]
    assert detalhes is not None
    assert detalhes["unidade_educacional_id"] is None
    assert "observacoes_ultima_analise" not in detalhes


def test_dre_criacao_com_solicitante_ue_rejeita_unidade_de_outra_dre(
    unidade_educacional_cemei: Unidadeeducacional,
    usuario_dre: Usuario,
) -> None:
    """Não cria a solicitação da UE quando a unidade é de outra DRE."""
    dados = _dados_solicitacao_dre(usuario_dre, unidade_educacional_cemei)

    with pytest.raises(ValidationError) as erro:
        SolicitacaoManutencaoDreService().criar(dados, usuario_dre)

    assert erro.value.message_dict == {
        "unidade_educacional": [MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO]
    }
    assert SolicitacaoManutencao.objects.count() == 0


def test_dre_criacao_rejeita_diretoria_regional_diferente_do_usuario(
    usuario_dre: Usuario,
) -> None:
    """Não cria a solicitação quando a DRE informada não é a do usuário."""
    dados = _dados_solicitacao_dre(usuario_dre)
    dados["diretoria_regional"] = DiretoriaRegional.objects.create(
        codigo="DRE99", nome="Outra DRE", abreviacao="OUT"
    )

    with pytest.raises(ValidationError) as erro:
        SolicitacaoManutencaoDreService().criar(dados, usuario_dre)

    assert erro.value.message_dict == {
        "diretoria_regional": [MSG_DRE_DIFERENTE_DO_USUARIO]
    }
    assert SolicitacaoManutencao.objects.count() == 0


def _criar_solicitacao_dre(
    usuario: Usuario, enviar: bool = False
) -> dict[str, Any]:
    """Cria pela DRE uma solicitação e retorna seus detalhes visíveis."""
    criada = SolicitacaoManutencaoDreService().criar(
        _dados_solicitacao_dre(usuario), usuario, enviar=enviar
    )
    detalhes = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario, criada["uuid"]
    )
    assert detalhes is not None
    return detalhes


def _outro_usuario_dre(usuario_dre: Usuario) -> Usuario:
    """Cria outro usuário da mesma DRE do usuário informado."""
    usuario = Usuario.objects.create(
        username="outro-usuario-dre",
        nome="Outro Gestor DRE",
        is_active=True,
    )
    acesso = usuario_dre.historicos_acesso.filter(
        perfil=PerfilAcesso.DRE,
        data_fim__isnull=True,
        deletado_em__isnull=True,
    ).first()
    assert acesso is not None
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=acesso.diretoria_regional,
    )
    return usuario


def test_dre_edita_solicitacao_criada_por_ela_e_envia_para_gme_sme(
    usuario_dre: Usuario,
) -> None:
    """Atualiza a solicitação, sincroniza serviços e registra o envio."""
    solicitacao = _criar_solicitacao_dre(usuario_dre)
    servico_existente = SolicitacaoManutencao.objects.get(
        pk=solicitacao["id"]
    ).servicos_manutencao.get()
    dados = _dados_solicitacao_dre(usuario_dre)
    dados["informacoes_adicionais"] = "Atualizada pela DRE."
    dados["servicos"][0]["uuid"] = servico_existente.uuid
    dados["servicos"][0]["local_reparo"] = "Auditório"

    resultado = SolicitacaoManutencaoDreService().atualizar(
        solicitacao, dados, usuario_dre, enviar=True
    )

    atualizada = SolicitacaoManutencao.objects.get(pk=solicitacao["id"])
    assert resultado["uuid"] == str(atualizada.uuid)
    assert [servico["uuid"] for servico in resultado["servicos"]] == [
        str(servico_existente.uuid)
    ]
    assert atualizada.informacoes_adicionais == "Atualizada pela DRE."
    assert atualizada.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert atualizada.data_envio is not None
    assert atualizada.atualizado_por == usuario_dre
    assert atualizada.servicos_manutencao.get().local_reparo == "Auditório"
    historico = atualizada.historico_situacoes.get(
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert historico.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    assert historico.usuario == usuario_dre
    assert list(
        atualizada.historico_situacoes.order_by("id").values_list(
            "situacao", flat=True
        )
    ) == [
        SituacaoSolicitacao.NAO_ENVIADO_GME_SME,
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    ]


def test_dre_edita_solicitacao_sem_enviar_para_gme_sme(
    usuario_dre: Usuario,
) -> None:
    """Mantém a solicitação não enviada e sem registro de análise."""
    solicitacao = _criar_solicitacao_dre(usuario_dre)

    SolicitacaoManutencaoDreService().atualizar(
        solicitacao, _dados_solicitacao_dre(usuario_dre), usuario_dre
    )

    atualizada = SolicitacaoManutencao.objects.get(pk=solicitacao["id"])
    assert atualizada.situacao == SituacaoSolicitacao.NAO_ENVIADO_GME_SME
    assert atualizada.data_envio is None
    assert atualizada.historico_situacoes.count() == 1


def test_dre_edita_solicitacao_em_necessidade_de_revisao(
    usuario_dre: Usuario,
) -> None:
    """Permite editar e reenviar a solicitação devolvida para revisão."""
    solicitacao = _criar_solicitacao_dre(usuario_dre, enviar=True)
    SolicitacaoManutencao.objects.filter(pk=solicitacao["id"]).update(
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE
    )
    solicitacao["situacao"] = SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE
    dados = _dados_solicitacao_dre(usuario_dre)
    dados["devolutiva"] = "Ajustes realizados conforme solicitado."

    SolicitacaoManutencaoDreService().atualizar(
        solicitacao, dados, usuario_dre, True
    )

    atualizada = SolicitacaoManutencao.objects.get(pk=solicitacao["id"])
    assert atualizada.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert (
        atualizada.historico_situacoes.filter(
            situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
        ).count()
        == 2
    )
    historico_envio = (
        atualizada.historico_situacoes.filter(
            situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
        )
        .order_by("id")
        .last()
    )
    assert historico_envio is not None
    assert historico_envio.observacoes == (
        "Ajustes realizados conforme solicitado."
    )


def test_ue_reenvia_solicitacao_com_devolutiva_no_historico(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
) -> None:
    """Registra no histórico o comentário da UE ao reenviar para a DRE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="ue-revisao-dre",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
        criado_por=usuario_ue,
    )
    SolicitacaoManutencaoUeRepository().registrar_situacao(
        solicitacao.id,
        SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
        usuario_ue,
    )

    SolicitacaoManutencaoUeService().atualizar(
        {"id": solicitacao.id, "situacao": solicitacao.situacao},
        {
            "devolutiva": "Informações complementadas.",
            "tipo_atendimento": "comum",
        },
        usuario_ue,
        True,
    )

    historico_envio = solicitacao.historico_situacoes.get(
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
    )
    assert historico_envio.observacoes == "Informações complementadas."


def test_dre_edicao_altera_solicitante_para_dre_e_remove_unidade(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_dre: Usuario,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Remove a unidade e o servidor ao editar sem unidade educacional."""
    dados = _dados_solicitacao_dre(usuario_dre, unidade_educacional_emef)
    dados["servidor_responsavel_ue"] = responsavel_unidade
    criada = SolicitacaoManutencaoDreService().criar(dados, usuario_dre)
    solicitacao = SolicitacaoManutencaoService().get_detalhes_solicitacao(
        usuario_dre, criada["uuid"]
    )
    assert solicitacao is not None

    SolicitacaoManutencaoDreService().atualizar(
        solicitacao, _dados_solicitacao_dre(usuario_dre), usuario_dre
    )

    atualizada = SolicitacaoManutencao.objects.get(pk=solicitacao["id"])
    assert atualizada.solicitante == "dre"
    assert atualizada.unidade_educacional is None
    assert atualizada.servidor_responsavel_ue is None


def test_dre_edicao_permite_outro_usuario_da_mesma_dre(
    usuario_dre: Usuario,
) -> None:
    """Permite que outro usuário da mesma DRE edite a solicitação."""
    solicitacao = _criar_solicitacao_dre(usuario_dre)
    outro_usuario = _outro_usuario_dre(usuario_dre)
    dados = _dados_solicitacao_dre(outro_usuario)
    dados["informacoes_adicionais"] = "Editada por outro usuário da DRE."

    SolicitacaoManutencaoDreService().atualizar(
        solicitacao, dados, outro_usuario
    )

    atualizada = SolicitacaoManutencao.objects.get(pk=solicitacao["id"])
    assert atualizada.informacoes_adicionais == (
        "Editada por outro usuário da DRE."
    )


def test_dre_edicao_permite_solicitacao_da_dre_pela_unidade_educacional(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_dre: Usuario,
) -> None:
    """Permite editar quando a DRE vem da unidade educacional."""
    criada = SolicitacaoManutencao.objects.create(
        codigo="SOL-DRE-UE",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.NAO_ENVIADO_GME_SME,
        criado_por=_outro_usuario_dre(usuario_dre),
    )
    solicitacao = {"id": criada.id, "situacao": criada.situacao}

    SolicitacaoManutencaoDreService().atualizar(
        solicitacao, _dados_solicitacao_dre(usuario_dre), usuario_dre
    )

    atualizada = SolicitacaoManutencao.objects.get(pk=criada.id)
    assert atualizada.diretoria_regional == usuario_dre.diretoria_regional


def test_dre_edicao_rejeita_usuario_de_outra_dre(
    usuario_dre: Usuario,
) -> None:
    """Impede que um usuário de outra DRE edite a solicitação."""
    solicitacao = _criar_solicitacao_dre(usuario_dre)
    quantidade_historicos = HistoricoSituacaoSolicitacao.objects.count()
    outra_diretoria = DiretoriaRegional.objects.create(
        codigo="DRE98", nome="Outra DRE", abreviacao="OUT"
    )
    usuario_outra_dre = Usuario.objects.create(
        username="usuario-outra-dre",
        nome="Gestor Outra DRE",
        is_active=True,
    )
    HistoricoAcessoUsuario.objects.create(
        usuario=usuario_outra_dre,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=outra_diretoria,
    )

    with pytest.raises(
        PermissionDenied, match=MSG_EDICAO_PERMITIDA_APENAS_A_MESMA_DRE
    ):
        SolicitacaoManutencaoDreService().atualizar(
            solicitacao,
            _dados_solicitacao_dre(usuario_outra_dre),
            usuario_outra_dre,
        )

    assert (
        HistoricoSituacaoSolicitacao.objects.count() == quantidade_historicos
    )


def test_dre_edicao_rejeita_solicitacao_nao_criada_por_usuario_dre(
    usuario_dre: Usuario,
    usuario_ue: Usuario,
) -> None:
    """Impede editar a solicitação criada por usuário de outro perfil."""
    criada = SolicitacaoManutencao.objects.create(
        codigo="SOL-UE-DRE",
        tipo_atendimento="comum",
        diretoria_regional=usuario_dre.diretoria_regional,
        situacao=SituacaoSolicitacao.NAO_ENVIADO_GME_SME,
        criado_por=usuario_ue,
    )
    solicitacao = {"id": criada.id, "situacao": criada.situacao}

    with pytest.raises(
        PermissionDenied, match=MSG_EDICAO_PERMITIDA_APENAS_A_MESMA_DRE
    ):
        SolicitacaoManutencaoDreService().atualizar(
            solicitacao, _dados_solicitacao_dre(usuario_dre), usuario_dre
        )

    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_dre_edicao_rejeita_solicitacao_ja_enviada_para_gme_sme(
    usuario_dre: Usuario,
) -> None:
    """Impede editar a solicitação aguardando análise da GME/SME."""
    solicitacao = _criar_solicitacao_dre(usuario_dre, enviar=True)

    with pytest.raises(ValidationError) as erro:
        SolicitacaoManutencaoDreService().atualizar(
            solicitacao, _dados_solicitacao_dre(usuario_dre), usuario_dre
        )

    assert "situacao" in erro.value.message_dict
    assert HistoricoSituacaoSolicitacao.objects.count() == 1


def test_detalhes_propaga_erro_inesperado_na_consulta(
    usuario_ue: Usuario,
) -> None:
    """Registra e propaga a falha ao consultar com UUID inválido."""
    with pytest.raises(ValidationError):
        SolicitacaoManutencaoService().get_detalhes_solicitacao(
            usuario_ue, "uuid-invalido"
        )


def test_ue_exclui_logicamente_solicitacao_com_servico_e_foto(
    usuario_ue: Usuario,
) -> None:
    """Exclui a solicitação da UE junto com seus serviços e fotos."""
    criada = SolicitacaoManutencao.objects.create(
        codigo="SOL-UE-EXCLUIR",
        tipo_atendimento="comum",
        situacao=SituacaoSolicitacao.NAO_ENVIADO_DRE,
        criado_por=usuario_ue,
    )
    servico = ServicoManutencao.objects.create(
        solicitacao_manutencao=criada,
        descricao="Reparo",
        criado_por=usuario_ue,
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
        servico.id,
        usuario_ue,
    )
    solicitacao = {"id": criada.id, "situacao": criada.situacao}

    SolicitacaoManutencaoUeService().deletar(solicitacao, usuario_ue)

    assert not SolicitacaoManutencao.objects.filter(pk=criada.pk).exists()
    assert SolicitacaoManutencao.dm_objects.get(pk=criada.pk).deletado_por == (
        usuario_ue
    )
    assert ServicoManutencao.dm_objects.get(pk=servico.pk).deletado_em
    assert FotoLocalReparo.dm_objects.get(pk=anexo["id"]).deletado_em


def test_ue_exclusao_propaga_erro_inesperado(usuario_ue: Usuario) -> None:
    """Registra e propaga a falha ao excluir solicitação inexistente."""
    solicitacao = {
        "id": 0,
        "codigo": "inexistente",
        "situacao": SituacaoSolicitacao.NAO_ENVIADO_DRE,
    }

    with pytest.raises(SolicitacaoManutencao.DoesNotExist):
        SolicitacaoManutencaoUeService().deletar(solicitacao, usuario_ue)


def test_ue_criacao_propaga_erro_inesperado(usuario_ue: Usuario) -> None:
    """Registra e propaga a falha ao criar solicitação sem serviços."""
    with pytest.raises(KeyError):
        SolicitacaoManutencaoUeService().criar(
            {"tipo_atendimento": "comum"}, usuario_ue
        )

    assert not SolicitacaoManutencao.objects.exists()


def test_ue_edicao_propaga_erro_inesperado(usuario_ue: Usuario) -> None:
    """Registra e propaga a falha ao atualizar solicitação inexistente."""
    solicitacao = {
        "id": 0,
        "codigo": "inexistente",
        "situacao": SituacaoSolicitacao.NAO_ENVIADO_DRE,
    }

    with pytest.raises(SolicitacaoManutencao.DoesNotExist):
        SolicitacaoManutencaoUeService().atualizar(
            solicitacao, {"servicos": []}, usuario_ue
        )


@pytest.mark.parametrize(
    ("acao", "situacao_analise"),
    [
        ("aprovar_pela_dre", SituacaoSolicitacao.APROVADA_DRE),
        ("reprovar", SituacaoSolicitacao.REPROVADA_DRE),
        ("solicitar_revisao", SituacaoSolicitacao.NECESSIDADE_REVISAO_UE),
    ],
)
@pytest.mark.parametrize(
    "situacao_atual",
    [
        SituacaoSolicitacao.NAO_ENVIADO_GME_SME,
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        SituacaoSolicitacao.APROVADA_DRE,
        SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
    ],
)
def test_analise_dre_rejeita_solicitacao_que_nao_aguarda_analise(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_dre: Usuario,
    acao: str,
    situacao_analise: str,
    situacao_atual: str,
) -> None:
    """Rejeita a análise da DRE fora da situação de análise da DRE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-analise-fora-contexto",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=situacao_atual,
    )

    with pytest.raises(ValidationError) as erro:
        getattr(SolicitacaoManutencaoUeService(), acao)(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {"situacao": situacao_analise},
            usuario_dre,
        )

    assert erro.value.message_dict == {
        "situacao": [MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_DRE]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == situacao_atual


def test_analise_dre_aceita_solicitacao_em_necessidade_revisao_dre(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_dre: Usuario,
) -> None:
    """Permite à DRE analisar solicitação devolvida para revisão."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="dre-analise-revisao",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
        criado_por=usuario_ue,
    )

    resultado = SolicitacaoManutencaoUeService().aprovar_pela_dre(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {"situacao": SituacaoSolicitacao.APROVADA_DRE},
        usuario_dre,
    )

    solicitacao.refresh_from_db()
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert resultado["analise"]["situacao"] == (
        SituacaoSolicitacao.APROVADA_DRE
    )
    assert HistoricoSituacaoSolicitacao.objects.filter(
        solicitacao_manutencao=solicitacao
    ).exists()


def test_analise_dre_propaga_erro_inesperado(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_dre: Usuario,
) -> None:
    """Registra e propaga a falha ao analisar sem informar a decisão."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ue,
    )

    with pytest.raises(KeyError):
        SolicitacaoManutencaoUeService().solicitar_revisao(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {},
            usuario_dre,
        )

    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_ue_criacao_propaga_erro_de_validacao_da_persistencia(
    usuario_ue: Usuario,
) -> None:
    """Propaga sem alterar o erro de validação ao persistir a solicitação."""
    with pytest.raises(ValidationError):
        SolicitacaoManutencaoUeService().criar(
            {"tipo_atendimento": "comum", "uuid": "invalido", "servicos": []},
            usuario_ue,
        )

    assert not SolicitacaoManutencao.objects.exists()


def test_analise_dre_propaga_erro_de_validacao_da_persistencia(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ue: Usuario,
    usuario_dre: Usuario,
) -> None:
    """Propaga sem alterar o erro de validação ao registrar a análise."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000001",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        criado_por=usuario_ue,
    )

    with pytest.raises(ValidationError):
        SolicitacaoManutencaoUeService().solicitar_revisao(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {
                "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE,
                "uuid": "invalido",
            },
            usuario_dre,
        )

    solicitacao.refresh_from_db()
    assert solicitacao.situacao == SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_sincronizar_arquivos_formato_webp(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Mantém os anexos existentes e inclui os novos na lista final."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="1000001",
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
            "nome_original": "existente.webp",
            "arquivo": SimpleUploadedFile(
                "existente.jpg",
                b"arquivo existente",
                content_type="image/webp",
            ),
            "tipo": "imagem",
            "tipo_mime": "image/webp",
            "tamanho_bytes": 17,
        },
        servico["id"],
        usuario_ativo,
    )

    novo_arquivo = SimpleUploadedFile(
        "novo.webp",
        b"arquivo novo",
        content_type="image/webp",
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
    assert resultado[0]["nome_original"] == "existente.webp"
    assert resultado[1]["nome_original"] == "novo.webp"


def test_sme_aprova_solicitacao_e_envia_para_vistoria(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra a aprovação da GME/SME e envia a solicitação à vistoria."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-servico-1",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    )

    resultado = SolicitacaoManutencaoDreService().aprovar_pela_sme(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert resultado["analise"]["situacao"] == (
        SituacaoSolicitacao.APROVADA_GME_SME
    )
    assert resultado["mensagem"] == MSG_SOLICITACAO_APROVADA_GME_SME.format(
        codigo=solicitacao.codigo
    )
    assert solicitacao.fase == FaseSolicitacao.VISTORIA
    assert solicitacao.situacao == FaseVistoria.VISTORIA_AGUARDANDO


def test_sme_aprova_solicitacao_da_dre_e_envia_para_vistoria(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Aprova pela GME/SME uma solicitação de origem DRE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-servico-dre",
        tipo_atendimento="comum",
        solicitante=PerfisSolicitacao.DRE,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    )

    resultado = SolicitacaoManutencaoDreService().aprovar_pela_sme(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert resultado["analise"]["situacao"] == (
        SituacaoSolicitacao.APROVADA_GME_SME
    )
    assert resultado["mensagem"] == MSG_SOLICITACAO_APROVADA_GME_SME.format(
        codigo=solicitacao.codigo
    )
    assert solicitacao.fase == FaseSolicitacao.VISTORIA
    assert solicitacao.situacao == FaseVistoria.VISTORIA_AGUARDANDO


def test_sme_aprovacao_propaga_erro_inesperado(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra e propaga a falha ao aprovar sem informar a decisão."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-servico-3",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    )

    with pytest.raises(KeyError):
        SolicitacaoManutencaoDreService().aprovar_pela_sme(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {},
            usuario_ativo,
        )

    solicitacao.refresh_from_db()
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert not HistoricoSituacaoSolicitacao.objects.exists()


def test_dre_exclui_logicamente_solicitacao_nao_enviada_para_gme_sme(
    usuario_dre: Usuario,
) -> None:
    """Exclui a solicitação, seus serviços, fotos e análises."""
    solicitacao = _criar_solicitacao_dre(usuario_dre)
    registro = SolicitacaoManutencao.objects.get(pk=solicitacao["id"])
    servico = registro.servicos_manutencao.get()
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
        servico.id,
        usuario_dre,
    )

    SolicitacaoManutencaoDreService().deletar(solicitacao, usuario_dre)

    registro = SolicitacaoManutencao.dm_objects.get(pk=solicitacao["id"])
    assert registro.deletado_em is not None
    assert registro.deletado_por == usuario_dre
    assert not SolicitacaoManutencao.objects.filter(pk=registro.pk).exists()
    assert ServicoManutencao.dm_objects.get(pk=servico.pk).deletado_em
    assert not FotoLocalReparo.objects.filter(pk=anexo["id"]).exists()
    assert FotoLocalReparo.dm_objects.get(pk=anexo["id"]).deletado_em


@pytest.mark.parametrize(
    "situacao",
    [
        SituacaoSolicitacao.APROVADA_GME_SME,
        SituacaoSolicitacao.REPROVADA_GME_SME,
        SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
    ],
)
def test_sme_aprovacao_rejeita_solicitacao_que_nao_aguarda_analise(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
    situacao: str,
) -> None:
    """Rejeita a aprovação fora da situação de análise da GME/SME."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-servico-2",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=situacao,
    )

    with pytest.raises(ValidationError) as erro:
        SolicitacaoManutencaoDreService().aprovar_pela_sme(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {"situacao": SituacaoSolicitacao.APROVADA_GME_SME},
            usuario_ativo,
        )

    assert erro.value.message_dict == {
        "situacao": [MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == situacao


@pytest.mark.parametrize(
    "situacao",
    [
        situacao
        for situacao in SituacaoSolicitacao
        if situacao != SituacaoSolicitacao.NAO_ENVIADO_GME_SME
    ],
)
def test_dre_nao_exclui_solicitacao_em_outra_situacao(
    usuario_dre: Usuario, situacao: SituacaoSolicitacao
) -> None:
    """Rejeita a exclusão fora da situação "Não enviada para a GME/SME"."""
    solicitacao = _criar_solicitacao_dre(usuario_dre)
    solicitacao["situacao"] = situacao

    with pytest.raises(ValidationError) as erro:
        SolicitacaoManutencaoDreService().deletar(solicitacao, usuario_dre)

    assert erro.value.message_dict == {
        "situacao": [MSG_EXCLUSAO_PERMITIDA_APENAS_NAO_ENVIADA_GME_SME]
    }
    assert SolicitacaoManutencao.objects.filter(pk=solicitacao["id"]).exists()


def test_dre_nao_exclui_solicitacao_com_registro_de_envio(
    usuario_dre: Usuario,
) -> None:
    """Rejeita a exclusão quando já houve envio para a GME/SME."""
    solicitacao = _criar_solicitacao_dre(usuario_dre, enviar=True)
    SolicitacaoManutencao.objects.filter(pk=solicitacao["id"]).update(
        situacao=SituacaoSolicitacao.NAO_ENVIADO_GME_SME
    )
    solicitacao["situacao"] = SituacaoSolicitacao.NAO_ENVIADO_GME_SME

    with pytest.raises(ValidationError) as erro:
        SolicitacaoManutencaoDreService().deletar(solicitacao, usuario_dre)

    assert erro.value.message_dict == {
        "situacao": [MSG_SOLICITACAO_COM_REGISTRO_DE_ENVIO_GME_SME]
    }
    assert SolicitacaoManutencao.objects.filter(pk=solicitacao["id"]).exists()


@pytest.mark.parametrize(
    "solicitante", [PerfisSolicitacao.UE, PerfisSolicitacao.DRE]
)
def test_sme_reprova_solicitacao(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
    solicitante: str,
) -> None:
    """Reprova pela GME/SME solicitações de origem UE e DRE."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-reprovacao",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
        solicitante=solicitante,
    )

    resultado = SolicitacaoManutencaoDreService().reprovar_pela_sme(
        {
            "id": solicitacao.id,
            "codigo": solicitacao.codigo,
            "situacao": solicitacao.situacao,
        },
        {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
        usuario_ativo,
    )

    solicitacao.refresh_from_db()
    assert resultado["analise"]["situacao"] == (
        SituacaoSolicitacao.REPROVADA_GME_SME
    )
    assert resultado["mensagem"] == MSG_SOLICITACAO_REPROVADA_GME_SME.format(
        codigo=solicitacao.codigo
    )
    assert solicitacao.fase == FaseSolicitacao.SOLICITACAO
    assert solicitacao.situacao == SituacaoSolicitacao.REPROVADA_GME_SME


@pytest.mark.parametrize(
    "situacao",
    [
        SituacaoSolicitacao.AGUARDANDO_ANALISE_DRE,
        SituacaoSolicitacao.APROVADA_GME_SME,
        SituacaoSolicitacao.REPROVADA_GME_SME,
    ],
)
def test_sme_reprovacao_rejeita_solicitacao_que_nao_aguarda_analise(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
    situacao: str,
) -> None:
    """Rejeita a reprovação fora da situação de análise da GME/SME."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-reprovacao-2",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=situacao,
    )

    with pytest.raises(ValidationError) as erro:
        SolicitacaoManutencaoDreService().reprovar_pela_sme(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {"situacao": SituacaoSolicitacao.REPROVADA_GME_SME},
            usuario_ativo,
        )

    assert erro.value.message_dict == {
        "situacao": [MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME]
    }
    assert not HistoricoSituacaoSolicitacao.objects.exists()
    solicitacao.refresh_from_db()
    assert solicitacao.situacao == situacao


def test_sme_reprovacao_propaga_erro_inesperado(
    unidade_educacional_emef: Unidadeeducacional,
    usuario_ativo: Usuario,
) -> None:
    """Registra e propaga a falha ao reprovar sem informar a decisão."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="sme-reprovacao-3",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        situacao=SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    )

    with pytest.raises(KeyError):
        SolicitacaoManutencaoDreService().reprovar_pela_sme(
            {
                "id": solicitacao.id,
                "codigo": solicitacao.codigo,
                "situacao": solicitacao.situacao,
            },
            {},
            usuario_ativo,
        )

    solicitacao.refresh_from_db()
    assert solicitacao.situacao == (
        SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME
    )
    assert not HistoricoSituacaoSolicitacao.objects.exists()
