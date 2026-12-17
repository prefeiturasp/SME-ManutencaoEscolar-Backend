"""Testes do controle de acesso por perfil."""

import pytest
from rest_framework import status
from rest_framework.test import APIClient

from apps.usuarios.constants import (
    FUNCIONALIDADES_POR_PERFIL,
    Funcionalidade,
    PerfilAcesso,
)
from apps.usuarios.models import CargoEOL, HistoricoAcessoUsuario, Usuario
from apps.usuarios.permissions import PermissaoCadastros

pytestmark = pytest.mark.django_db

URLS_CADASTROS = [
    "/api/v1/cargos/",
    "/api/v1/empresas/",
    "/api/v1/equipes/",
    "/api/v1/lotes/",
    "/api/v1/profissionais/",
    "/api/v1/servicos/",
    "/api/v1/unidades-educacionais/",
]

URLS_DE_APOIO = [
    "/api/v1/tipos-escola/",
    "/api/v1/diretorias-regionais/",
    "/api/v1/subprefeituras/",
    "/api/v1/cargos-eol/",
]

PERFIS_SEM_CADASTROS = [
    PerfilAcesso.DRE,
    PerfilAcesso.UE,
    PerfilAcesso.EMPRESA,
    None,
]


class TestFuncionalidadesPorPerfil:
    """Testa a matriz de funcionalidades de cada perfil."""

    @pytest.mark.parametrize(
        ("perfil", "esperadas"),
        [
            (
                PerfilAcesso.SME,
                {
                    Funcionalidade.CADASTROS,
                    Funcionalidade.RELATORIOS,
                    Funcionalidade.SOLICITACAO_MANUTENCAO,
                },
            ),
            (
                PerfilAcesso.DRE,
                {
                    Funcionalidade.RELATORIOS,
                    Funcionalidade.SOLICITACAO_MANUTENCAO,
                },
            ),
            (
                PerfilAcesso.UE,
                {
                    Funcionalidade.SOLICITACAO_MANUTENCAO,
                    Funcionalidade.RELATORIOS,
                },
            ),
            (PerfilAcesso.EMPRESA, {Funcionalidade.RELATORIOS}),
        ],
    )
    def test_funcionalidades_de_cada_perfil(self, perfil, esperadas):
        """Verifica funcionalidades de cada perfil."""
        assert FUNCIONALIDADES_POR_PERFIL[perfil] == esperadas

    def test_somente_sme_acessa_cadastros(self):
        """Verifica somente sme acessa cadastros."""
        perfis_com_cadastros = {
            perfil
            for perfil, funcionalidades in FUNCIONALIDADES_POR_PERFIL.items()
            if Funcionalidade.CADASTROS in funcionalidades
        }
        assert perfis_com_cadastros == {PerfilAcesso.SME}

    def test_ue_dre_e_sme_acessam_solicitacao_manutencao(self):
        """Verifica ue dre e sme acessam solicitacao manutencao."""
        perfis_com_solicitacao = {
            perfil
            for perfil, funcionalidades in FUNCIONALIDADES_POR_PERFIL.items()
            if Funcionalidade.SOLICITACAO_MANUTENCAO in funcionalidades
        }
        assert perfis_com_solicitacao == {
            PerfilAcesso.UE,
            PerfilAcesso.DRE,
            PerfilAcesso.SME,
        }

    def test_todos_os_perfis_acessam_relatorios(self):
        """Verifica todos os perfis acessam relatorios."""
        assert all(
            Funcionalidade.RELATORIOS in funcionalidades
            for funcionalidades in FUNCIONALIDADES_POR_PERFIL.values()
        )

    def test_todos_os_perfis_possuem_regra_definida(self):
        """Verifica todos os perfis possuem regra definida."""
        assert set(FUNCIONALIDADES_POR_PERFIL) == set(PerfilAcesso.values)


class TestUsuarioFuncionalidades:
    """Testa as funcionalidades expostas pelo modelo de usuário."""

    def test_usuario_sme_tem_acesso_a_cadastros(self, usuario_ativo):
        """Verifica usuario sme tem acesso a cadastros."""
        assert usuario_ativo.tem_acesso(Funcionalidade.CADASTROS)
        assert usuario_ativo.funcionalidades == [
            "CADASTROS",
            "RELATORIOS",
            "SOLICITACAO_MANUTENCAO",
        ]
        assert usuario_ativo.tem_acesso(Funcionalidade.SOLICITACAO_MANUTENCAO)

    def test_usuario_ue_nao_tem_acesso_a_cadastros(
        self, cargo_perfil_diretor, unidade_educacional_emef
    ):
        """Verifica usuario ue nao tem acesso a cadastros."""
        usuario = Usuario.objects.create(
            username="ue", nome="UE", cargo=cargo_perfil_diretor
        )
        HistoricoAcessoUsuario.objects.create(
            usuario=usuario,
            perfil=PerfilAcesso.UE,
            unidade_educacional=unidade_educacional_emef,
        )
        assert not usuario.tem_acesso(Funcionalidade.CADASTROS)
        assert usuario.tem_acesso(Funcionalidade.RELATORIOS)

    def test_usuario_sem_cargo_nao_tem_funcionalidades(self):
        """Verifica usuario sem cargo nao tem funcionalidades."""
        usuario = Usuario.objects.create(username="sem-cargo", nome="Sem")
        assert usuario.perfil is None
        assert usuario.funcionalidades == []

    def test_cargo_sem_perfil_nao_tem_funcionalidades(self):
        """Verifica cargo sem perfil nao tem funcionalidades."""
        cargo = CargoEOL.objects.create(codigo="0001", nome="Sem perfil")
        usuario = Usuario.objects.create(
            username="cargo-sem-perfil", nome="Sem", cargo=cargo
        )
        assert usuario.perfil is None
        assert usuario.funcionalidades == []


class TestPermissaoCadastrosNasViews:
    """Testa o bloqueio dos cadastros por perfil."""

    @pytest.mark.parametrize("url", URLS_CADASTROS)
    def test_sme_acessa_cadastros(self, api_cliente_perfil, url):
        """Verifica sme acessa cadastros."""
        resposta = api_cliente_perfil(PerfilAcesso.SME).get(url)
        assert resposta.status_code == status.HTTP_200_OK

    @pytest.mark.parametrize(
        "perfil",
        [PerfilAcesso.UE, PerfilAcesso.EMPRESA, None],
    )
    @pytest.mark.parametrize(
        "url",
        [url for url in URLS_CADASTROS if url != "/api/v1/servicos/"],
    )
    def test_demais_perfis_nao_acessam_cadastros(
        self, api_cliente_perfil, url, perfil
    ):
        """Verifica demais perfis nao acessam cadastros."""
        resposta = api_cliente_perfil(perfil).get(url)
        assert resposta.status_code == status.HTTP_403_FORBIDDEN
        assert resposta.data["detail"] == PermissaoCadastros.message

    @pytest.mark.parametrize(
        "url",
        [
            url
            for url in URLS_CADASTROS
            if url
            not in (
                "/api/v1/servicos/",
                "/api/v1/unidades-educacionais/",
            )
        ],
    )
    def test_dre_nao_acessa_outros_cadastros(self, api_cliente_perfil, url):
        """Mantém a exceção de leitura de unidades restrita a esse endpoint."""
        resposta = api_cliente_perfil(PerfilAcesso.DRE).get(url)

        assert resposta.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.parametrize("url", URLS_CADASTROS)
    def test_usuario_nao_autenticado_recebe_401(self, url):
        """Verifica usuario nao autenticado recebe 401."""
        resposta = APIClient().get(url)
        assert resposta.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize("url", URLS_CADASTROS)
    def test_escrita_tambem_e_bloqueada(self, api_cliente_perfil, url):
        """Verifica escrita tambem e bloqueada."""
        cliente = api_cliente_perfil(PerfilAcesso.DRE)
        resposta = cliente.post(url, data={}, format="json")
        # 403 para recursos que aceitam POST, 405 quando não aceitam (GET/PUT)
        assert resposta.status_code in (
            status.HTTP_403_FORBIDDEN,
            status.HTTP_405_METHOD_NOT_ALLOWED,
        )

    def test_perfil_dre_nao_pode_atualizar_unidade_educacional(
        self, api_cliente_perfil, unidade_educacional_emef
    ):
        """DRE pode consultar unidades, mas não pode atualizá-las."""
        cliente = api_cliente_perfil(PerfilAcesso.DRE)
        resposta = cliente.put(
            f"/api/v1/unidades-educacionais/{unidade_educacional_emef.uuid}/",
            data={},
            format="json",
        )

        assert resposta.status_code == status.HTTP_403_FORBIDDEN

    @pytest.mark.parametrize("perfil", PERFIS_SEM_CADASTROS)
    @pytest.mark.parametrize("url", URLS_DE_APOIO)
    def test_consultas_de_apoio_continuam_liberadas(
        self, api_cliente_perfil, url, perfil
    ):
        """Verifica consultas de apoio continuam liberadas."""
        resposta = api_cliente_perfil(perfil).get(url)
        assert resposta.status_code == status.HTTP_200_OK


class TestPermissaoFuncionalidade:
    """Testa a permissão isoladamente."""

    def test_nega_usuario_anonimo(self, api_factory):
        """Verifica nega usuario anonimo."""
        request = api_factory.get("/")
        request.user = type("Anonimo", (), {"is_authenticated": False})()
        assert not PermissaoCadastros().has_permission(request, None)

    def test_nega_quando_nao_ha_usuario(self, api_factory):
        """Verifica nega quando nao ha usuario."""
        request = api_factory.get("/")
        request.user = None
        assert not PermissaoCadastros().has_permission(request, None)
