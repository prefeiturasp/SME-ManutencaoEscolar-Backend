"""Testes dos serializers da aplicação Material."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import serializers

from apps.material.constants import Semestre
from apps.material.serializers import (
    GrupoConsultaSerializer,
    ImportacaoMaterialResultadoSerializer,
    ImportarMaterialSerializer,
    MaterialConsultaSerializer,
    MaterialListaSerializer,
    PrecoMaterialConsultaSerializer,
)


@pytest.mark.django_db
class TestGrupoConsultaSerializer:
    """Testa a serialização dos dados de um grupo."""

    def test_deve_retornar_campos_do_grupo(self, grupo_cadastrado) -> None:
        """Deve expor UUID, código e nome do grupo."""
        grupo = grupo_cadastrado

        resultado = GrupoConsultaSerializer(grupo).data

        assert resultado["uuid"] == str(grupo.uuid)
        assert resultado["codigo"] == "01"
        assert resultado["nome"] == "Materiais"


@pytest.mark.django_db
class TestPrecoMaterialConsultaSerializer:
    """Testa a serialização dos preços e do grupo relacionado."""

    def test_deve_retornar_preco_com_grupo(
        self, preco_material_cadastrado
    ) -> None:
        """Deve incluir período, valor e dados do grupo."""
        preco = preco_material_cadastrado
        grupo = preco.grupo

        resultado = PrecoMaterialConsultaSerializer(preco).data

        assert resultado == {
            "uuid": str(preco.uuid),
            "preco": "35.50",
            "ano": 2026,
            "semestre": 1,
            "grupo": {
                "uuid": str(grupo.uuid),
                "codigo": "01",
                "nome": "Materiais",
            },
        }


@pytest.mark.django_db
class TestMaterialConsultaSerializer:
    """Testa a consulta completa de um material."""

    def test_deve_retornar_material_com_precos_e_grupos(
        self, material_cadastrado, preco_material_cadastrado
    ) -> None:
        """Deve incluir os preços e seus respectivos grupos."""
        material = material_cadastrado
        grupo = preco_material_cadastrado.grupo

        resultado = MaterialConsultaSerializer(material).data

        assert resultado["id"] == material.pk
        assert resultado["uuid"] == str(material.uuid)
        assert resultado["nome"] == material.nome
        assert resultado["codigo"] == material.codigo
        assert resultado["unidade_medida"] == material.unidade_medida
        assert resultado["precos"][0]["grupo"]["uuid"] == str(grupo.uuid)

    def test_deve_retornar_lista_vazia_quando_nao_houver_precos(
        self, material_cadastrado
    ) -> None:
        """Deve retornar preços vazios para material sem histórico."""
        material = material_cadastrado

        assert MaterialConsultaSerializer(material).data["precos"] == []


class TestImportarMaterialSerializer:
    """Testa a validação do arquivo e do período de importação."""

    def test_deve_aceitar_arquivo_xlsx_e_periodo_opcional(
        self, arquivo_xlsx
    ) -> None:
        """Deve aceitar arquivo XLSX sem exigir ano ou semestre."""
        arquivo = arquivo_xlsx
        serializer = ImportarMaterialSerializer(data={"arquivo": arquivo})

        assert serializer.is_valid(), serializer.errors
        assert serializer.validated_data["arquivo"].name == "materiais.xlsx"

    @pytest.mark.parametrize("nome", ["MATERIAIS.XLSX", "dados.xlsx"])
    def test_deve_aceitar_extensao_xlsx_sem_diferenciar_maiusculas(
        self, nome: str
    ) -> None:
        """Deve aceitar a extensão XLSX independentemente da caixa."""
        serializer = ImportarMaterialSerializer()
        arquivo = SimpleUploadedFile(nome, b"arquivo")

        assert serializer.validate_arquivo(arquivo) is arquivo

    @pytest.mark.parametrize(
        "nome",
        ["dados.xls", "dados.csv", "dados.pdf", "dados.png", "sem_extensao"],
    )
    def test_deve_rejeitar_extensao_diferente_de_xlsx(self, nome: str) -> None:
        """Deve rejeitar arquivos que não sejam XLSX."""
        serializer = ImportarMaterialSerializer()
        arquivo = SimpleUploadedFile(nome, b"arquivo")

        with pytest.raises(serializers.ValidationError, match=".xlsx"):
            serializer.validate_arquivo(arquivo)

    def test_deve_validar_ano_e_semestre(self) -> None:
        """Deve aceitar ano mínimo e os semestres cadastrados."""
        arquivo = SimpleUploadedFile("dados.xlsx", b"arquivo")
        serializer = ImportarMaterialSerializer(
            data={"arquivo": arquivo, "ano": 1000, "semestre": 2}
        )

        assert serializer.is_valid(), serializer.errors
        assert (
            serializer.validated_data["semestre"] == Semestre.SEGUNDO_SEMESTRE
        )

    def test_deve_aceitar_periodo_nulo(self) -> None:
        """Deve aceitar ano e semestre nulos para usar DATA-BASE."""
        arquivo = SimpleUploadedFile("dados.xlsx", b"arquivo")
        serializer = ImportarMaterialSerializer(
            data={"arquivo": arquivo, "ano": None, "semestre": None}
        )

        assert serializer.is_valid(), serializer.errors

    def test_deve_rejeitar_ano_inferior_ao_minimo(self) -> None:
        """Deve rejeitar ano com menos de quatro dígitos."""
        arquivo = SimpleUploadedFile("dados.xlsx", b"arquivo")
        serializer = ImportarMaterialSerializer(
            data={"arquivo": arquivo, "ano": 999}
        )

        assert not serializer.is_valid()
        assert "ano" in serializer.errors

    def test_deve_rejeitar_semestre_invalido(self) -> None:
        """Deve aceitar somente os valores definidos em Semestre."""
        arquivo = SimpleUploadedFile("dados.xlsx", b"arquivo")
        serializer = ImportarMaterialSerializer(
            data={"arquivo": arquivo, "semestre": 3}
        )

        assert not serializer.is_valid()
        assert "semestre" in serializer.errors

    def test_deve_exigir_arquivo(self) -> None:
        """Deve exigir o envio de um arquivo."""
        serializer = ImportarMaterialSerializer(data={})

        assert not serializer.is_valid()
        assert "arquivo" in serializer.errors


class TestImportacaoMaterialResultadoSerializer:
    """Testa a serialização do resumo da importação."""

    def test_deve_serializar_resultado_da_importacao(self) -> None:
        """Deve retornar todos os quantitativos da importação."""
        dados = {
            "ano": 2026,
            "semestre": 1,
            "grupos_criados": 2,
            "materiais_criados": 3,
            "precos_criados": 3,
            "precos_atualizados": 1,
            "total_materiais": 4,
        }

        serializer = ImportacaoMaterialResultadoSerializer(instance=dados)

        assert serializer.data == dados

    def test_deve_identificar_campo_obrigatorio_ausente(self) -> None:
        """Deve apontar campo ausente no resultado recebido."""
        serializer = ImportacaoMaterialResultadoSerializer(
            instance={"ano": 2026}
        )

        with pytest.raises(KeyError):
            _ = serializer.data


@pytest.mark.django_db
class TestMaterialListaSerializer:
    """Testa a serialização resumida dos dados do material."""

    def test_deve_retornar_campos_basicos_do_material(
        self,
        material_cadastrado,
    ) -> None:
        """Deve retornar UUID, nome, código e unidade de medida."""
        material = material_cadastrado

        resultado = MaterialListaSerializer(material).data

        assert resultado == {
            "uuid": str(material.uuid),
            "nome": "Cimento",
            "codigo": "123",
            "unidade_medida": "SC",
        }

    def test_nao_deve_retornar_campos_adicionais(
        self,
        material_cadastrado,
    ) -> None:
        """Deve retornar somente os campos definidos para a listagem."""
        resultado = MaterialListaSerializer(material_cadastrado).data

        assert set(resultado.keys()) == {
            "uuid",
            "nome",
            "codigo",
            "unidade_medida",
        }

    def test_deve_serializar_varios_materiais(
        self, material_cadastrado
    ) -> None:
        """Deve serializar uma lista de materiais."""
        material = material_cadastrado

        resultado = MaterialListaSerializer(
            [material],
            many=True,
        ).data

        assert resultado == [
            {
                "uuid": str(material.uuid),
                "nome": "Cimento",
                "codigo": "123",
                "unidade_medida": "SC",
            }
        ]
