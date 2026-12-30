"""Testes dos serializers de solicitação de manutenção."""

from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.escola.models import (
    HistoricoResponsavel,
    ResponsavelUnidade,
    Unidadeeducacional,
)
from apps.solicitacao_manutencao.constants import (
    MSG_SITUACAO_DRE_DEVE_SER_APROVADA,
    MSG_SITUACAO_DRE_DEVE_SER_REPROVADA,
    MSG_SITUACAO_DRE_DEVE_SER_REVISAO,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import SolicitacaoManutencao
from apps.solicitacao_manutencao.serializers.base_serializer import (
    FotoLocalReparoSerializer,
    ServicoManutencaoSerializer,
    SolicitacaoManutencaoCriarEditarSerializer,
)
from apps.solicitacao_manutencao.serializers.dre_serializer import (
    HistoricoAprovacaoSolicitacaoSerializer,
    HistoricoReprovacaoSolicitacaoSerializer,
    HistoricoRevisaoSolicitacaoSerializer,
    SolicitacaoManutencaoDetalheDreSerializer,
    SolicitacaoManutencaoDreCriarSerializer,
)
from apps.solicitacao_manutencao.serializers.sme_serializer import (
    SolicitacaoManutencaoDetalheSmeSerializer,
)
from apps.solicitacao_manutencao.serializers.ue_serializer import (
    SolicitacaoManutencaoDetalheUeSerializer,
    SolicitacaoManutencaoUeCriarEditarSerializer,
)

pytestmark = pytest.mark.django_db


def test_exige_arquivo_quando_uuid_nao_e_informado() -> None:
    """Rejeita um item de arquivo sem UUID e sem conteúdo."""
    serializer = FotoLocalReparoSerializer(data={})

    assert not serializer.is_valid()
    assert "arquivo" in serializer.errors


def test_valida_arquivo_informado() -> None:
    """Aceita um novo arquivo quando seu conteúdo é informado."""
    serializer = FotoLocalReparoSerializer(
        data={
            "arquivo": SimpleUploadedFile(
                "reparo.jpg",
                b"conteudo da foto",
                content_type="image/jpeg",
            )
        }
    )

    assert serializer.is_valid(), serializer.errors


def test_rejeita_lista_vazia_de_servicos(
    solicitacao_payload: dict[str, Any],
) -> None:
    """Rejeita explicitamente uma lista vazia de serviços."""
    solicitacao_payload["servicos"] = []
    serializer = SolicitacaoManutencaoCriarEditarSerializer(
        data=solicitacao_payload
    )

    assert not serializer.is_valid()
    assert serializer.errors["servicos"][0] == (
        "Informe ao menos um serviço de manutenção."
    )


def test_exige_ao_menos_um_arquivo_em_cada_servico(
    solicitacao_payload: dict[str, Any],
) -> None:
    """Rejeita serviços cuja lista de arquivos esteja vazia."""
    solicitacao_payload["servicos"][0]["arquivos"] = []
    serializer = SolicitacaoManutencaoCriarEditarSerializer(
        data=solicitacao_payload
    )

    assert not serializer.is_valid()
    assert "arquivos" in serializer.errors["servicos"][0]


def test_rejeita_servico_catalogado_com_servico_especifico(
    solicitacao_payload: dict[str, Any],
) -> None:
    """Rejeita o envio simultâneo das duas formas de informar o serviço."""
    dados_servico = solicitacao_payload["servicos"][0]
    dados_servico["servico_especifico"] = "Troca de disjuntor"
    serializer = SolicitacaoManutencaoCriarEditarSerializer(
        data=solicitacao_payload
    )

    assert not serializer.is_valid()
    assert "servico_especifico" in serializer.errors["servicos"][0]


def test_valida_servico_especifico_sem_servico_catalogado(
    solicitacao_payload: dict[str, Any],
) -> None:
    """Aceita um serviço específico sem serviço catalogado."""
    dados_servico = solicitacao_payload["servicos"][0]
    dados_servico.pop("servico")
    dados_servico["servico_especifico"] = "Troca de disjuntor"
    serializer = SolicitacaoManutencaoCriarEditarSerializer(
        data=solicitacao_payload
    )

    assert serializer.is_valid(), serializer.errors


def test_servico_vazio_e_convertido_para_none(
    solicitacao_payload: dict[str, Any],
) -> None:
    """Converte o serviço catalogado vazio para None."""
    servico = solicitacao_payload["servicos"][0]
    servico["servico"] = ""
    servico["servico_especifico"] = "Troca de disjuntor"
    serializer = SolicitacaoManutencaoCriarEditarSerializer(
        data=solicitacao_payload
    )

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["servicos"][0]["servico"] is None


def test_serializer_dre_aceita_devolutiva(
    solicitacao_payload: dict[str, Any],
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Aceita devolutiva opcional no payload de edição da DRE."""
    solicitacao_payload["devolutiva"] = "Ajustes realizados."
    solicitacao_payload["servidor_responsavel_ue"] = str(
        responsavel_unidade.uuid
    )
    serializer = SolicitacaoManutencaoDreCriarSerializer(
        data=solicitacao_payload
    )

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["devolutiva"] == "Ajustes realizados."


def test_serializer_ue_aceita_devolutiva(
    solicitacao_payload: dict[str, Any],
) -> None:
    """Aceita a devolutiva da UE no payload de edição da solicitação."""
    solicitacao_payload["devolutiva"] = "Corrigi os dados solicitados."
    serializer = SolicitacaoManutencaoUeCriarEditarSerializer(
        data=solicitacao_payload
    )

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["devolutiva"] == (
        "Corrigi os dados solicitados."
    )


def test_normaliza_servico_catalogado_vazio() -> None:
    """Normaliza para None o serviço vazio recebido na validação interna."""
    serializer = ServicoManutencaoSerializer()

    assert serializer.validate({"servico": ""}) == {"servico": None}


def test_valida_servico_catalogado_sem_servico_especifico(
    solicitacao_payload: dict[str, Any],
) -> None:
    """Aceita a seleção de um serviço catalogado sem descrição específica."""
    dados_servico = solicitacao_payload["servicos"][0]
    dados_servico.pop("servico_especifico", None)
    serializer = SolicitacaoManutencaoCriarEditarSerializer(
        data=solicitacao_payload
    )

    assert serializer.is_valid(), serializer.errors


def test_analise_dre_valida_situacao_e_observacoes() -> None:
    """Aceita uma análise da DRE com decisão válida e observações."""
    serializer = HistoricoAprovacaoSolicitacaoSerializer(
        data={
            "situacao": SituacaoSolicitacao.APROVADA_DRE,
            "observacoes": "Solicitação aprovada.",
        }
    )

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data == {
        "situacao": SituacaoSolicitacao.APROVADA_DRE,
        "observacoes": "Solicitação aprovada.",
    }


def test_analise_dre_rejeita_situacao_invalida() -> None:
    """Rejeita uma análise da DRE com decisão fora das opções."""
    serializer = HistoricoAprovacaoSolicitacaoSerializer(
        data={"situacao": "invalida"}
    )

    assert not serializer.is_valid()
    assert "situacao" in serializer.errors


def test_analise_dre_rejeita_situacao_diferente_de_aprovada() -> None:
    """Rejeita uma análise da DRE cuja decisão não é de aprovação."""
    serializer = HistoricoAprovacaoSolicitacaoSerializer(
        data={"situacao": SituacaoSolicitacao.REPROVADA_DRE}
    )

    assert not serializer.is_valid()
    assert serializer.errors["situacao"] == [
        MSG_SITUACAO_DRE_DEVE_SER_APROVADA
    ]


def test_reprovacao_dre_valida_situacao_sem_observacoes() -> None:
    """Aceita a reprovação da DRE sem observações."""
    serializer = HistoricoReprovacaoSolicitacaoSerializer(
        data={"situacao": SituacaoSolicitacao.REPROVADA_DRE}
    )

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data == {
        "situacao": SituacaoSolicitacao.REPROVADA_DRE
    }


def test_reprovacao_dre_rejeita_situacao_diferente_de_reprovada() -> None:
    """Rejeita uma reprovação da DRE cuja decisão não é de reprovação."""
    serializer = HistoricoReprovacaoSolicitacaoSerializer(
        data={"situacao": SituacaoSolicitacao.APROVADA_DRE}
    )

    assert not serializer.is_valid()
    assert serializer.errors["situacao"] == [
        MSG_SITUACAO_DRE_DEVE_SER_REPROVADA
    ]


def test_revisao_dre_valida_situacao_de_revisao() -> None:
    """Aceita a solicitação de revisão da DRE."""
    serializer = HistoricoRevisaoSolicitacaoSerializer(
        data={"situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE}
    )

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data == {
        "situacao": SituacaoSolicitacao.NECESSIDADE_REVISAO_UE
    }


def test_revisao_dre_rejeita_situacao_diferente_de_revisao() -> None:
    """Rejeita uma revisão da DRE cuja decisão não é de revisão."""
    serializer = HistoricoRevisaoSolicitacaoSerializer(
        data={"situacao": SituacaoSolicitacao.REPROVADA_DRE}
    )

    assert not serializer.is_valid()
    assert serializer.errors["situacao"] == [MSG_SITUACAO_DRE_DEVE_SER_REVISAO]


def test_analise_dre_exige_situacao() -> None:
    """Rejeita uma análise da DRE sem decisão."""
    serializer = HistoricoAprovacaoSolicitacaoSerializer(
        data={"observacoes_ultima_analise": "Teste"}
    )

    assert not serializer.is_valid()
    assert "situacao" in serializer.errors


def test_detalhe_dre_sme_serializa_instancia_do_modelo(
    unidade_educacional_emef: Unidadeeducacional,
    responsavel_unidade: ResponsavelUnidade,
) -> None:
    """Serializa a unidade e o servidor responsável a partir do modelo."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000201",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        servidor_responsavel_ue=responsavel_unidade,
    )

    dados = SolicitacaoManutencaoDetalheSmeSerializer(solicitacao).data

    assert dados["unidade_educacional"] == {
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
        "dados": None,
    }
    assert "responsaveis" not in dados["unidade_educacional"]
    assert dados["servidor_responsavel_ue"] == {
        "uuid": str(responsavel_unidade.uuid),
        "nome": responsavel_unidade.nome,
    }


def test_detalhe_dre_expoe_responsaveis_atuais_da_unidade(
    unidade_educacional_emef: Unidadeeducacional,
    responsavel_unidade: ResponsavelUnidade,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Serializa os responsáveis atuais da unidade com dados resumidos."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000203",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
        servidor_responsavel_ue=responsavel_unidade,
    )
    assert historico_responsavel.responsavel == responsavel_unidade
    assert (
        historico_responsavel.unidade_educacional == unidade_educacional_emef
    )

    dados = SolicitacaoManutencaoDetalheDreSerializer(solicitacao).data

    assert dados["unidade_educacional"]["responsaveis"] == [
        {
            "uuid": str(responsavel_unidade.uuid),
            "nome": responsavel_unidade.nome,
        }
    ]


def test_detalhe_dre_expoe_responsaveis_sem_servidor_associado(
    unidade_educacional_emef: Unidadeeducacional,
    historico_responsavel: HistoricoResponsavel,
) -> None:
    """Lista os responsáveis atuais mesmo sem servidor na solicitação."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000204",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )

    dados = SolicitacaoManutencaoDetalheDreSerializer(solicitacao).data

    assert dados["unidade_educacional"]["responsaveis"] == [
        {
            "uuid": str(historico_responsavel.responsavel.uuid),
            "nome": historico_responsavel.responsavel.nome,
        }
    ]


def test_detalhe_ue_serializa_usuario_e_observacoes_nulos(
    unidade_educacional_emef: Unidadeeducacional,
) -> None:
    """Serializa como nulos os dados opcionais da última análise."""
    solicitacao = SolicitacaoManutencao.objects.create(
        codigo="0000202",
        tipo_atendimento="comum",
        unidade_educacional=unidade_educacional_emef,
    )

    dados = SolicitacaoManutencaoDetalheUeSerializer(
        {
            **solicitacao.__dict__,
            "nome_usuario": None,
            "username": None,
            "observacoes_ultima_analise": None,
        }
    ).data

    assert dados["nome_usuario"] is None
    assert dados["username"] is None
    assert dados["observacoes_ultima_analise"] is None
