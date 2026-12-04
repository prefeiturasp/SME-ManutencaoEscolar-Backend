"""Testes do model Unidadeeducacional."""

import pytest

from apps.escola.models import DadosDiretoriaRegional, DiretoriaRegional
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db


class TestDiretoriaRegional:
    def test_str_do_dre(self):
        """Testa o método __str__ do modelo Dre."""
        dre = DiretoriaRegional(
            nome="Diretoria Exemplo", abreviacao="DRE", codigo="123"
        )

        assert str(dre) == "DRE - Diretoria Exemplo"

    def test_deve_retornar_nome_curto_para_nome_padrao(self):
        """Deve substituir o prefixo padrão por DRE."""
        diretoria = DiretoriaRegional(
            codigo="DRE01",
            nome="DIRETORIA REGIONAL DE EDUCACAO BUTANTA",
            abreviacao="DRE-C",
        )

        assert diretoria.nome_curto == "DRE BUTANTA"

    def test_deve_retornar_nome_original_quando_nao_possuir_prefixo(self):
        """Deve retornar o nome original quando não houver o prefixo."""
        diretoria = DiretoriaRegional(
            codigo="DRE01",
            nome="DIRETORIA CENTRO",
            abreviacao="DRE-C",
        )

        assert diretoria.nome_curto == "DIRETORIA CENTRO"

    def test_deve_retornar_nome_original_quando_nome_for_vazio(self):
        """Deve retornar o nome vazio quando não houver nome."""
        diretoria = DiretoriaRegional(
            codigo="DRE01",
            nome="",
            abreviacao="DRE-C",
        )

        assert diretoria.nome_curto == ""

    def test_deve_criar_diretoria_regional(self):
        """Deve persistir uma Diretoria Regional corretamente."""
        diretoria = DiretoriaRegional.objects.create(
            codigo="DRE01",
            nome="DIRETORIA REGIONAL DE EDUCACAO CENTRO",
            abreviacao="DRE-C",
        )

        assert diretoria.pk is not None
        assert diretoria.codigo == "DRE01"
        assert diretoria.nome == "DIRETORIA REGIONAL DE EDUCACAO CENTRO"
        assert diretoria.abreviacao == "DRE-C"


class TestDadosDiretoriaRegional:
    def test_deve_persistir_dados_e_retornar_str(
        self,
        diretoria_regional_centro: DiretoriaRegional,
        usuario_sincronizacao: Usuario,
    ) -> None:
        """Deve persistir os dados da DRE e descrevê-los no __str__."""
        dados = DadosDiretoriaRegional.objects.create(
            diretoria_regional=diretoria_regional_centro,
            email="dre@email.com",
            telefone="1133334444",
            cep="01001000",
            municipio="SAO PAULO",
            uf="SP",
            atualizado_por=usuario_sincronizacao,
        )

        assert diretoria_regional_centro.dados == dados
        assert (
            str(dados) == "Dados de CT - DIRETORIA REGIONAL DE EDUCACAO CENTRO"
        )
