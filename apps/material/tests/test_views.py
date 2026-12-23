"""Testes das views da API de materiais."""

from decimal import Decimal
from io import BytesIO
from types import SimpleNamespace

import pandas as pd
import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status

from apps.core.pagination import PaginacaoPadrao
from apps.material.api.views import MaterialViewSet
from apps.material.constants import Semestre
from apps.material.models import Grupo, Material, PrecoMaterial
from apps.material.serializers import MaterialConsultaSerializer
from apps.material.services.importacao_material_service import (
    ImportacaoMaterialService,
)


@pytest.mark.django_db
class TestMaterialViewSet:
    """Testa consulta e importação de materiais pela API."""

    @staticmethod
    def criar_arquivo_planilha(
        linhas: list[list],
        nome: str = "materiais.xlsx",
    ) -> SimpleUploadedFile:
        """Gera uma planilha Excel válida para os testes da API."""
        conteudo = BytesIO()
        with pd.ExcelWriter(conteudo, engine="openpyxl") as escritor:
            pd.DataFrame(linhas).to_excel(
                escritor,
                index=False,
                header=False,
            )

        return SimpleUploadedFile(
            nome,
            conteudo.getvalue(),
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )

    @staticmethod
    def linhas_planilha() -> list[list]:
        """Retorna uma planilha com um grupo e um material."""
        return [
            ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
            ["01", "Construção", None, None],
            ["100", "Cimento", "SC", "12,50"],
        ]

    def test_deve_instanciar_service_ao_criar_view(self) -> None:
        """Deve inicializar o serviço real de importação."""
        view = MaterialViewSet()

        assert isinstance(view.importacao_service, ImportacaoMaterialService)

    def test_deve_possuir_configuracoes_esperadas(self) -> None:
        """Deve configurar UUID, permissões, paginação e métodos HTTP."""
        view = MaterialViewSet()

        assert view.lookup_field == "uuid"
        assert view.permission_classes
        assert view.pagination_class is PaginacaoPadrao
        assert view.serializer_class is MaterialConsultaSerializer
        assert view.http_method_names == ["get", "post", "options"]
        assert "precos" in view.queryset._prefetch_related_lookups
        assert "precos__grupo" in view.queryset._prefetch_related_lookups

    def test_deve_retornar_usuario_autenticado(self, usuario_ativo) -> None:
        """Deve retornar o usuário autenticado associado à requisição."""
        view = MaterialViewSet()
        view.request = SimpleNamespace(user=usuario_ativo)

        assert view._obter_usuario() is usuario_ativo

    @pytest.mark.parametrize("usuario", [None, object()])
    def test_deve_rejeitar_usuario_nao_identificado(self, usuario) -> None:
        """Deve rejeitar usuário ausente ou que não seja do modelo Usuario."""
        from rest_framework.exceptions import NotAuthenticated

        view = MaterialViewSet()
        view.request = SimpleNamespace(user=usuario)

        with pytest.raises(NotAuthenticated, match="Usuário não identificado"):
            view._obter_usuario()

    def test_deve_importar_planilha_com_sucesso(
        self,
        api_cliente,
        usuario_ativo,
    ) -> None:
        """Deve importar a planilha e persistir grupos, materiais e preços."""
        arquivo = self.criar_arquivo_planilha(self.linhas_planilha())

        resposta = api_cliente.post(
            "/api/v1/materiais/importar/",
            {
                "arquivo": arquivo,
                "ano": 2026,
                "semestre": Semestre.SEGUNDO_SEMESTRE,
            },
            format="multipart",
        )

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data == {
            "ano": 2026,
            "semestre": Semestre.SEGUNDO_SEMESTRE,
            "grupos_criados": 1,
            "materiais_criados": 1,
            "precos_criados": 1,
            "precos_atualizados": 0,
            "total_materiais": 1,
        }

        grupo = Grupo.objects.get(codigo="01")
        material = Material.objects.get(codigo="100")
        preco = PrecoMaterial.objects.get(material=material, grupo=grupo)

        assert grupo.nome == "Construção"
        assert material.nome == "Cimento"
        assert material.unidade_medida == "SC"
        assert preco.preco == Decimal("12.50")
        assert preco.ano == 2026
        assert preco.semestre == Semestre.SEGUNDO_SEMESTRE
        assert grupo.criado_por == usuario_ativo
        assert material.criado_por == usuario_ativo
        assert preco.criado_por == usuario_ativo

    def test_deve_rejeitar_requisicao_sem_arquivo(self, api_cliente) -> None:
        """Deve retornar erro quando o arquivo não for enviado."""
        resposta = api_cliente.post(
            "/api/v1/materiais/importar/",
            {"ano": 2026, "semestre": 1},
            format="multipart",
        )

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert "arquivo" in resposta.data

    def test_deve_rejeitar_arquivo_com_extensao_invalida(
        self,
        api_cliente,
    ) -> None:
        """Deve rejeitar arquivos que não possuam extensão XLSX."""
        arquivo = SimpleUploadedFile("materiais.csv", b"conteudo")

        resposta = api_cliente.post(
            "/api/v1/materiais/importar/",
            {
                "arquivo": arquivo,
                "ano": 2026,
                "semestre": 1,
            },
            format="multipart",
        )

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert "arquivo" in resposta.data

    def test_deve_converter_erro_de_validacao_com_detalhe_em_campo(
        self,
        api_cliente,
    ) -> None:
        """Deve converter validação do ano em erro de campo do DRF."""
        arquivo = self.criar_arquivo_planilha(self.linhas_planilha())

        resposta = api_cliente.post(
            "/api/v1/materiais/importar/",
            {
                "arquivo": arquivo,
                "ano": 10000,
                "semestre": 1,
            },
            format="multipart",
        )

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == {
            "ano": ["O ano deve possuir exatamente quatro dígitos."]
        }
        assert not Grupo.objects.exists()
        assert not Material.objects.exists()

    def test_deve_converter_erro_de_validacao_geral_do_service(
        self,
        api_cliente,
    ) -> None:
        """Deve converter validação geral do serviço em erro do DRF."""
        arquivo = self.criar_arquivo_planilha(self.linhas_planilha())

        resposta = api_cliente.post(
            "/api/v1/materiais/importar/",
            {"arquivo": arquivo},
            format="multipart",
        )

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == [
            "Informe ano e semestre ou utilize uma planilha com DATA-BASE."
        ]

    def test_deve_converter_value_error_do_service(
        self,
        api_cliente,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Deve converter ValueError inesperado do serviço em erro do DRF."""
        arquivo = self.criar_arquivo_planilha(self.linhas_planilha())

        def importar_com_erro(*args, **kwargs):
            raise ValueError("Grupo inválido.")

        monkeypatch.setattr(
            ImportacaoMaterialService,
            "importar",
            importar_com_erro,
        )

        resposta = api_cliente.post(
            "/api/v1/materiais/importar/",
            {
                "arquivo": arquivo,
                "ano": 2026,
                "semestre": 1,
            },
            format="multipart",
        )

        assert resposta.status_code == status.HTTP_400_BAD_REQUEST
        assert resposta.data == ["Grupo inválido."]
        assert not Grupo.objects.exists()
        assert not Material.objects.exists()

    def test_deve_listar_materiais_sem_filtro(
        self,
        api_cliente,
        material_cadastrado,
    ) -> None:
        """Deve retornar os dados básicos dos materiais cadastrados."""
        resposta = api_cliente.get("/api/v1/materiais/")

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["count"] == 1
        assert resposta.data["results"] == [
            {
                "uuid": str(material_cadastrado.uuid),
                "nome": material_cadastrado.nome,
                "codigo": material_cadastrado.codigo,
                "unidade_medida": material_cadastrado.unidade_medida,
            }
        ]

    @pytest.mark.parametrize(
        "nome_ou_codigo",
        ["Cimento", "cimento", "123"],
    )
    def test_deve_filtrar_materiais_por_nome_ou_codigo(
        self,
        api_cliente,
        material_cadastrado,
        nome_ou_codigo: str,
    ) -> None:
        """Deve localizar materiais pelo nome ou código."""
        resposta = api_cliente.get(
            "/api/v1/materiais/",
            {"nome_ou_codigo": nome_ou_codigo},
        )

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["count"] == 1
        assert resposta.data["results"][0] == {
            "uuid": str(material_cadastrado.uuid),
            "nome": material_cadastrado.nome,
            "codigo": material_cadastrado.codigo,
            "unidade_medida": material_cadastrado.unidade_medida,
        }

    def test_deve_retornar_lista_vazia_quando_nao_encontrar_material(
        self,
        api_cliente,
    ) -> None:
        """Deve retornar uma lista vazia quando não houver correspondências."""
        resposta = api_cliente.get(
            "/api/v1/materiais/",
            {"nome_ou_codigo": "material inexistente"},
        )

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["count"] == 0
        assert resposta.data["results"] == []

    def test_deve_retornar_serializer_padrao_para_outras_acoes(self) -> None:
        """Deve retornar o serializer padrão para ações diferentes de list."""
        view = MaterialViewSet()
        view.action = "retrieve"

        assert view.get_serializer_class() is MaterialConsultaSerializer

    @pytest.mark.parametrize(
        ("parametro", "valor"),
        [
            ("codigo", "123"),
            ("nome", "cimento"),
            ("grupo_codigo", "01"),
            ("grupo_nome", "Materiais"),
            ("ano", "2026"),
            ("semestre", "1"),
        ],
    )
    def test_deve_filtrar_materiais_pelos_filtros_disponiveis(
        self,
        api_cliente,
        preco_material_cadastrado,
        parametro: str,
        valor: str,
    ) -> None:
        """Deve filtrar materiais pelos campos disponíveis na consulta."""
        resposta = api_cliente.get(
            "/api/v1/materiais/",
            {parametro: valor},
        )

        material = preco_material_cadastrado.material

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["count"] == 1
        assert resposta.data["results"][0] == {
            "uuid": str(material.uuid),
            "nome": material.nome,
            "codigo": material.codigo,
            "unidade_medida": material.unidade_medida,
        }

    def test_deve_combinar_filtros_de_material_grupo_e_preco(
        self,
        api_cliente,
        preco_material_cadastrado,
    ) -> None:
        """Deve aplicar simultaneamente os filtros informados."""
        resposta = api_cliente.get(
            "/api/v1/materiais/",
            {
                "nome": "cimento",
                "grupo_codigo": "01",
                "ano": 2026,
                "semestre": 1,
            },
        )

        material = preco_material_cadastrado.material

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["count"] == 1
        assert resposta.data["results"][0]["uuid"] == str(material.uuid)

    @pytest.mark.parametrize(
        ("parametro", "valor"),
        [
            ("codigo", "999"),
            ("nome", "material inexistente"),
            ("grupo_codigo", "99"),
            ("grupo_nome", "grupo inexistente"),
            ("ano", "2020"),
            ("semestre", "2"),
        ],
    )
    def test_deve_retornar_lista_vazia_quando_filtro_nao_encontrar_resultado(
        self,
        api_cliente,
        preco_material_cadastrado,
        parametro: str,
        valor: str,
    ) -> None:
        """Deve retornar lista vazia quando não encontrar materiais."""
        resposta = api_cliente.get(
            "/api/v1/materiais/",
            {parametro: valor},
        )

        assert resposta.status_code == status.HTTP_200_OK
        assert resposta.data["count"] == 0
        assert resposta.data["results"] == []
