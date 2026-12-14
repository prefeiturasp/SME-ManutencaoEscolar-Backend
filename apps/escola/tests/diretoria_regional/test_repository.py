"""Testes do repository de diretorias regionais."""

import pytest

from apps.escola.models import DadosDiretoriaRegional, DiretoriaRegional
from apps.escola.repository.diretoria_regional_repository import (
    DiretoriaRegionalRepository,
)

pytestmark = pytest.mark.django_db


class TestDiretoriaRegionalRepository:
    def test_serializar_diretoria_regional(self):
        """Serializa os dados da diretoria regional."""
        diretoria = DiretoriaRegional.objects.create(
            codigo="DRE01",
            nome="DIRETORIA REGIONAL DE EDUCACAO CENTRO",
            abreviacao="DRE-C",
        )

        resultado = DiretoriaRegionalRepository.serializar(diretoria)

        assert resultado == {
            "id": diretoria.id,
            "codigo": "DRE01",
            "nome": "DIRETORIA REGIONAL DE EDUCACAO CENTRO",
            "abreviacao": "DRE-C",
            "nome_curto": "DRE CENTRO",
            "dados": None,
            "lote": None,
        }

    def test_serializar_diretoria_regional_com_dados(
        self, diretoria_regional_centro, usuario_sincronizacao
    ):
        """Inclui os dados de contato e endereço da diretoria regional."""
        DadosDiretoriaRegional.objects.create(
            diretoria_regional=diretoria_regional_centro,
            email="dre@email.com",
            telefone="1133334444",
            logradouro="AVENIDA JOAO PEDROSO GUIMARAES",
            numero="5214",
            bairro="BELA VISTA",
            cep="09652320",
            municipio="SAO PAULO",
            uf="SP",
            atualizado_por=usuario_sincronizacao,
        )
        diretoria_regional_centro.refresh_from_db()

        resultado = DiretoriaRegionalRepository.serializar(
            diretoria_regional_centro
        )

        assert resultado is not None
        assert resultado["dados"] == {
            "email": "dre@email.com",
            "telefone": "1133334444",
            "logradouro": "AVENIDA JOAO PEDROSO GUIMARAES",
            "numero": "5214",
            "bairro": "BELA VISTA",
            "cep": "09652320",
            "municipio": "SAO PAULO",
            "uf": "SP",
        }

    def test_serializar_diretoria_regional_com_lote(
        self, diretoria_regional_centro, lote_centro
    ):
        """Inclui o lote ativo vinculado à diretoria regional."""
        resultado = DiretoriaRegionalRepository.serializar(
            diretoria_regional_centro
        )

        assert resultado is not None
        assert resultado["lote"] == {
            "uuid": lote_centro.uuid,
            "nome": lote_centro.nome,
        }

    def test_serializar_diretoria_regional_nula(self):
        """Retorna None quando não há diretoria regional."""
        resultado = DiretoriaRegionalRepository.serializar(None)

        assert resultado is None
