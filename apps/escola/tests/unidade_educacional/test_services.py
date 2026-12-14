"""Testes do service de Unidade Educacional."""

import pytest
from rest_framework.exceptions import ValidationError

from apps.escola.repository.unidade_educacional_repository import (
    UnidadeEducacionalRepository,
)
from apps.escola.services.unidade_educacional_service import (
    UnidadeEducacionalService,
)

pytestmark = pytest.mark.django_db


class TestUnidadeEducacionalService:
    """Testa as regras de negócio da unidade educacional."""

    def test_deve_buscar_unidade_por_codigo_eol(
        self,
        unidade_educacional_emef,
    ):
        """Deve retornar os dados da unidade pelo código EOL."""
        resultado = UnidadeEducacionalService().buscar_por_codigo_eol(
            unidade_educacional_emef.codigo_eol,
        )

        assert resultado is not None
        assert resultado["uuid"] == str(unidade_educacional_emef.uuid)
        assert resultado["codigo_eol"] == unidade_educacional_emef.codigo_eol

    def test_deve_retornar_none_para_codigo_eol_inexistente(self):
        """Deve retornar None quando o código EOL não existir."""
        resultado = UnidadeEducacionalService().buscar_por_codigo_eol(
            "999999999",
        )

        assert resultado is None

    def test_deve_atualizar_unidade(
        self,
        unidade_educacional_emef,
        usuario_sincronizacao,
        cargo_perfil_diretor,
    ):
        """Deve delegar a atualização ao repository."""
        repository = UnidadeEducacionalRepository()

        dados = {
            "email": "nova@email.com",
            "telefone": "1133334444",
            "ativo": True,
            "responsaveis": [
                {
                    "registro_funcional": "1234567",
                    "nome": "João",
                    "cargo": cargo_perfil_diretor.codigo,
                    "email": "joao@email.com",
                    "telefone": "",
                    "celular": "",
                },
            ],
        }

        service = UnidadeEducacionalService(
            repository=repository,
        )

        dados_atualizados = service.atualizar(
            unidade=unidade_educacional_emef,
            dados=dados,
            usuario=usuario_sincronizacao,
        )
        assert dados_atualizados["email"] == dados["email"]

    def test_deve_rejeitar_rf_ja_existente_no_banco(
        self,
        unidade_educacional_emef,
        responsavel_unidade,
        cargo_perfil_diretor,
        usuario_ativo,
    ):
        """Deve rejeitar RF duplicado no mesmo payload."""
        repository = UnidadeEducacionalRepository()

        dados = {
            "email": "nova@email.com",
            "telefone": "",
            "ativo": True,
            "responsaveis": [
                {
                    "uuid": responsavel_unidade.uuid,
                    "registro_funcional": (
                        responsavel_unidade.registro_funcional
                    ),
                    "nome": responsavel_unidade.nome,
                    "cargo": cargo_perfil_diretor.codigo,
                    "email": responsavel_unidade.email,
                    "telefone": responsavel_unidade.telefone,
                    "celular": responsavel_unidade.email,
                },
                {
                    "registro_funcional": (
                        responsavel_unidade.registro_funcional
                    ),
                    "nome": "Maria",
                    "cargo": cargo_perfil_diretor.codigo,
                    "email": "maria@email.com",
                    "telefone": "",
                    "celular": "",
                },
            ],
        }

        service = UnidadeEducacionalService(
            repository=repository,
        )

        with pytest.raises(ValidationError):
            service.atualizar(unidade_educacional_emef, dados, usuario_ativo)

    def test_deve_permitir_rf_do_proprio_responsavel(
        self,
        unidade_educacional_emef,
        historico_responsavel,
        usuario_sincronizacao,
        cargo_perfil_diretor,
    ):
        """Deve permitir manter o RF do próprio responsável."""
        repository = UnidadeEducacionalRepository()
        responsavel_unidade = historico_responsavel.responsavel
        registro_funcional = responsavel_unidade.registro_funcional

        dados = {
            "email": "nova@email.com",
            "telefone": "",
            "ativo": True,
            "responsaveis": [
                {
                    "uuid": responsavel_unidade.uuid,
                    "registro_funcional": (
                        responsavel_unidade.registro_funcional
                    ),
                    "nome": "Nome atualizado",
                    "cargo": cargo_perfil_diretor.codigo,
                    "email": "novo@email.com",
                    "telefone": "",
                    "celular": "",
                },
            ],
        }

        service = UnidadeEducacionalService(
            repository=repository,
        )

        resultado = service.atualizar(
            unidade=unidade_educacional_emef,
            dados=dados,
            usuario=usuario_sincronizacao,
        )

        assert resultado is not None
        responsavel_unidade.refresh_from_db()

        assert responsavel_unidade.registro_funcional == registro_funcional
