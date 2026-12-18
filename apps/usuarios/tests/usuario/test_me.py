"""Testes dos dados de unidade e DRE no endpoint /usuarios/me."""

from datetime import timedelta

import pytest
from django.utils import timezone
from rest_framework import status
from rest_framework.test import force_authenticate

from apps.empresa.models import Empresa
from apps.escola.models import (
    DadosDiretoriaRegional,
    DiretoriaRegional,
    Unidadeeducacional,
)
from apps.usuarios.api.views.usuario_views import UsuarioViewSet
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import (
    HistoricoAcessoUsuario,
    Usuario,
)
from apps.usuarios.services.usuario_service import UsuarioService

pytestmark = pytest.mark.django_db

SEM_VINCULO = {"unidade_educacional": None, "diretoria_regional": None}


def _criar_usuario(
    username: str,
    perfil: str | None,
    unidade_educacional: Unidadeeducacional | None = None,
    diretoria_regional: DiretoriaRegional | None = None,
    empresa: Empresa | None = None,
    acesso_encerrado: bool = False,
) -> Usuario:
    usuario = Usuario.objects.create(
        username=username,
        nome=f"Usuário {perfil}",
        email=f"{username}@teste.com",
    )

    if perfil is not None:
        agora = timezone.now()
        data_inicio = agora - timedelta(days=1) if acesso_encerrado else agora
        HistoricoAcessoUsuario.objects.create(
            usuario=usuario,
            perfil=perfil,
            unidade_educacional=unidade_educacional,
            diretoria_regional=diretoria_regional,
            empresa=empresa,
            data_inicio=data_inicio,
            data_fim=agora if acesso_encerrado else None,
        )

    return usuario


class TestObterUsuarioAutenticado:
    def test_ue_retorna_unidade_e_dre(
        self, historico_responsavel, unidade_educacional_emef
    ):
        rf = historico_responsavel.responsavel.registro_funcional
        _criar_usuario(
            rf,
            PerfilAcesso.UE,
            unidade_educacional=unidade_educacional_emef,
        )

        resultado = UsuarioService.obter_usuario_autenticado(rf)

        assert resultado["unidade_educacional"] == unidade_educacional_emef
        assert resultado["diretoria_regional"] == {
            "id": unidade_educacional_emef.diretoria_regional.id,
            "codigo": unidade_educacional_emef.diretoria_regional.codigo,
            "nome": unidade_educacional_emef.diretoria_regional.nome,
            "abreviacao": (
                unidade_educacional_emef.diretoria_regional.abreviacao
            ),
            "nome_curto": (
                unidade_educacional_emef.diretoria_regional.nome_curto
            ),
            "dados": None,
            "lote": None,
        }
        assert resultado["username"] == rf

    def test_ue_sem_vinculo_ativo_retorna_nulos(
        self, unidade_educacional_emef
    ):
        _criar_usuario(
            "0000099",
            PerfilAcesso.UE,
            unidade_educacional=unidade_educacional_emef,
            acesso_encerrado=True,
        )

        resultado = UsuarioService.obter_usuario_autenticado("0000099")

        assert {
            chave: resultado[chave] for chave in SEM_VINCULO
        } == SEM_VINCULO

    def test_dre_usa_a_dre_do_usuario(self, diretoria_regional_centro):
        _criar_usuario(
            "0000097",
            PerfilAcesso.DRE,
            diretoria_regional=diretoria_regional_centro,
        )
        resultado = UsuarioService.obter_usuario_autenticado("0000097")

        assert resultado["diretoria_regional"] == {
            "id": diretoria_regional_centro.id,
            "codigo": diretoria_regional_centro.codigo,
            "nome": diretoria_regional_centro.nome,
            "abreviacao": diretoria_regional_centro.abreviacao,
            "nome_curto": diretoria_regional_centro.nome_curto,
            "dados": None,
            "lote": None,
        }
        assert resultado["unidade_educacional"] is None

    def test_dre_sem_vinculo_retorna_nulo(self, diretoria_regional_centro):
        _criar_usuario(
            "0000095",
            PerfilAcesso.DRE,
            diretoria_regional=diretoria_regional_centro,
            acesso_encerrado=True,
        )

        resultado = UsuarioService.obter_usuario_autenticado("0000095")

        assert resultado["diretoria_regional"] is None

    @pytest.mark.parametrize(
        "perfil", [PerfilAcesso.SME, PerfilAcesso.EMPRESA, None]
    )
    def test_sme_empresa_e_sem_cargo_nao_retornam_vinculo(
        self, perfil, historico_responsavel, empresa
    ):
        # mesmo com RF vinculado a uma unidade, só o perfil UE recebe dados
        rf = historico_responsavel.responsavel.registro_funcional
        _criar_usuario(
            rf,
            perfil,
            empresa=empresa if perfil == PerfilAcesso.EMPRESA else None,
        )

        resultado = UsuarioService.obter_usuario_autenticado(rf)

        assert {
            chave: resultado[chave] for chave in SEM_VINCULO
        } == SEM_VINCULO


class TestMeView:
    def test_me_ue_retorna_nomes(
        self, api_factory, historico_responsavel, unidade_educacional_emef
    ):
        rf = historico_responsavel.responsavel.registro_funcional
        usuario = _criar_usuario(
            rf,
            PerfilAcesso.UE,
            unidade_educacional=unidade_educacional_emef,
        )
        request = api_factory.get("/usuarios/me/")
        force_authenticate(request, user=usuario)

        response = UsuarioViewSet.as_view({"get": "me"})(request)

        assert response.status_code == status.HTTP_200_OK
        unidade = response.data["unidade_educacional"]
        assert unidade["uuid"] == str(unidade_educacional_emef.uuid)
        assert unidade["nome"] == unidade_educacional_emef.nome
        assert unidade["codigo_eol"] == unidade_educacional_emef.codigo_eol
        assert response.data["diretoria_regional"]["id"] == (
            unidade_educacional_emef.diretoria_regional.id
        )

    def test_me_dre_retorna_dados_da_dre(
        self, api_factory, diretoria_regional_centro, usuario_sincronizacao
    ):
        """Usuário DRE recebe os dados cadastrais da sua DRE no /me."""
        DadosDiretoriaRegional.objects.create(
            diretoria_regional=diretoria_regional_centro,
            email="dre@email.com",
            logradouro="AVENIDA JOAO PEDROSO GUIMARAES",
            numero="5214",
            bairro="BELA VISTA",
            cep="09652320",
            municipio="SAO PAULO",
            uf="SP",
            atualizado_por=usuario_sincronizacao,
        )
        usuario = _criar_usuario(
            "0000094",
            PerfilAcesso.DRE,
            diretoria_regional=diretoria_regional_centro,
        )
        request = api_factory.get("/usuarios/me/")
        force_authenticate(request, user=usuario)

        response = UsuarioViewSet.as_view({"get": "me"})(request)

        assert response.status_code == status.HTTP_200_OK
        dre = response.data["diretoria_regional"]
        assert dre["id"] == diretoria_regional_centro.id
        assert dre["dados"] == {
            "logradouro": "AVENIDA JOAO PEDROSO GUIMARAES",
            "numero": "5214",
            "bairro": "BELA VISTA",
            "cep": "09652320",
            "municipio": "SAO PAULO",
            "uf": "SP",
        }

    def test_me_dre_sem_dados_retorna_dados_nulo(
        self, api_factory, diretoria_regional_centro
    ):
        """DRE sem dados cadastrais retorna ``dados`` nulo no /me."""
        usuario = _criar_usuario(
            "0000093",
            PerfilAcesso.DRE,
            diretoria_regional=diretoria_regional_centro,
        )
        request = api_factory.get("/usuarios/me/")
        force_authenticate(request, user=usuario)

        response = UsuarioViewSet.as_view({"get": "me"})(request)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["diretoria_regional"]["dados"] is None

    def test_me_dre_retorna_lote_da_dre(
        self, api_factory, diretoria_regional_centro, lote_centro
    ):
        """Usuário DRE recebe o lote ativo da sua DRE no /me."""
        usuario = _criar_usuario(
            "0000092",
            PerfilAcesso.DRE,
            diretoria_regional=diretoria_regional_centro,
        )
        request = api_factory.get("/usuarios/me/")
        force_authenticate(request, user=usuario)

        response = UsuarioViewSet.as_view({"get": "me"})(request)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["diretoria_regional"]["lote"] == {
            "uuid": str(lote_centro.uuid),
            "nome": lote_centro.nome,
        }

    @pytest.mark.parametrize(
        "perfil", [PerfilAcesso.SME, PerfilAcesso.EMPRESA]
    )
    def test_me_sme_e_empresa_retornam_nulos(
        self, api_factory, perfil, empresa
    ):
        usuario = _criar_usuario(
            "0000096",
            perfil,
            empresa=empresa if perfil == PerfilAcesso.EMPRESA else None,
        )
        request = api_factory.get("/usuarios/me/")
        force_authenticate(request, user=usuario)

        response = UsuarioViewSet.as_view({"get": "me"})(request)

        assert response.status_code == status.HTTP_200_OK
        assert response.data["unidade_educacional"] is None
        assert response.data["diretoria_regional"] is None
