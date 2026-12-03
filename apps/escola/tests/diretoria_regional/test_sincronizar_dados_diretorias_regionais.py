"""Testes do comando de sincronização dos dados das diretorias regionais."""

from typing import Any
from unittest.mock import Mock, patch

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from apps.escola.models import DadosDiretoriaRegional, DiretoriaRegional
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

PATCH_REQUESTS_GET = (
    "apps.escola.management.commands._sincronizar_dados_base.requests.get"
)

DADOS_API_DRE: dict[str, Any] = {
    "nomeDRE": "DIRETORIA REGIONAL DE EDUCACAO BUTANTA",
    "siglaDRE": "DRE - BT",
    "codigoDRE": "108100",
    "codigoINEP": "19902",
    "siglaTipoEscola": None,
    "nome": "DIRETORIA REGIONAL DE EDUCACAO BUTANTA",
    "nomeExibicao": "DRE - BT",
    "codigo": "108100",
    "tipoUnidade": "UNIDADE ADMINISTRATIVA",
    "email": "smedrebutantaadm@sme.prefeitura.sp.gov.br",
    "telefone": "37376153",
    "tipoLogradouro": "Rua",
    "logradouro": "PADRE EUGÊNIO LOPES",
    "numero": "361",
    "bairro": "VILA PROGREDIOR",
    "cep": 5615010,
    "municipio": "SAO PAULO",
    "uf": "SP",
    "tipoUnidadeAdm": 24,
    "descTipoUnidadeAdm": "DIRETORIA REGIONAL DE EDUCACAO",
}


@pytest.fixture
def resposta_dados_dre() -> Mock:
    """Retorna uma resposta simulada da API EOL com os dados da DRE."""
    resposta = Mock()
    resposta.status_code = 200
    resposta.json.return_value = DADOS_API_DRE
    return resposta


def test_deve_falhar_sem_diretorias_regionais(
    configurar_api_eol: None,
) -> None:
    """Interrompe a sincronização quando não há DREs cadastradas."""
    with pytest.raises(
        CommandError, match="Nenhuma diretoria regional cadastrada"
    ):
        call_command("sincronizar_dados_diretorias_regionais")


@patch(PATCH_REQUESTS_GET)
def test_deve_criar_dados_da_dre(
    mock_get: Mock,
    resposta_dados_dre: Mock,
    diretoria_regional_centro: DiretoriaRegional,
    configurar_api_eol: None,
    usuario_sincronizacao: Usuario,
) -> None:
    """Cria os dados de contato e endereço retornados pela API."""
    mock_get.return_value = resposta_dados_dre

    call_command("sincronizar_dados_diretorias_regionais")

    url = mock_get.call_args.args[0]
    assert url.endswith(f"/escolas/dados/{diretoria_regional_centro.codigo}")
    dados = DadosDiretoriaRegional.objects.get(
        diretoria_regional=diretoria_regional_centro
    )
    assert dados.email == "smedrebutantaadm@sme.prefeitura.sp.gov.br"
    assert dados.telefone == "1137376153"
    assert dados.logradouro == "RUA PADRE EUGÊNIO LOPES"
    assert dados.numero == "361"
    assert dados.bairro == "VILA PROGREDIOR"
    assert dados.cep == "05615010"
    assert dados.municipio == "SAO PAULO"
    assert dados.uf == "SP"


@patch(PATCH_REQUESTS_GET)
def test_deve_atualizar_dados_da_dre_sincronizados_anteriormente(
    mock_get: Mock,
    resposta_dados_dre: Mock,
    diretoria_regional_centro: DiretoriaRegional,
    configurar_api_eol: None,
    usuario_sincronizacao: Usuario,
) -> None:
    """Atualiza os dados quando a última alteração foi da sincronização."""
    dados = DadosDiretoriaRegional.objects.create(
        diretoria_regional=diretoria_regional_centro,
        bairro="BAIRRO ANTIGO",
        atualizado_por=usuario_sincronizacao,
    )
    mock_get.return_value = resposta_dados_dre

    call_command("sincronizar_dados_diretorias_regionais")

    dados.refresh_from_db()
    assert dados.bairro == "VILA PROGREDIOR"
    assert DadosDiretoriaRegional.objects.count() == 1


@patch(PATCH_REQUESTS_GET)
def test_nao_deve_sobrescrever_dados_alterados_por_outro_usuario(
    mock_get: Mock,
    resposta_dados_dre: Mock,
    diretoria_regional_centro: DiretoriaRegional,
    configurar_api_eol: None,
    usuario_sincronizacao: Usuario,
    usuario_ativo: Usuario,
) -> None:
    """Preserva os dados alterados manualmente por outro usuário."""
    dados = DadosDiretoriaRegional.objects.create(
        diretoria_regional=diretoria_regional_centro,
        bairro="BAIRRO MANUAL",
        atualizado_por=usuario_ativo,
    )
    mock_get.return_value = resposta_dados_dre

    call_command("sincronizar_dados_diretorias_regionais")

    dados.refresh_from_db()
    assert dados.bairro == "BAIRRO MANUAL"


@patch(PATCH_REQUESTS_GET)
def test_deve_ignorar_dre_com_erro_na_api(
    mock_get: Mock,
    diretoria_regional_centro: DiretoriaRegional,
    configurar_api_eol: None,
    usuario_sincronizacao: Usuario,
) -> None:
    """Não cria dados quando a API retorna erro para a DRE."""
    mock_get.return_value = Mock(status_code=404)

    call_command("sincronizar_dados_diretorias_regionais")

    assert not DadosDiretoriaRegional.objects.exists()
