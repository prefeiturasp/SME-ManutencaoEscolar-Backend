"""Fixtures compartilhadas para os testes da aplicação Material."""

from decimal import Decimal
from typing import Any

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.material.constants import Semestre
from apps.material.models import Grupo, Material, PrecoMaterial
from apps.usuarios.models import Usuario


@pytest.fixture
def grupo_cadastrado(usuario_ativo: Usuario) -> Grupo:
    """Cria um grupo de materiais para os testes."""
    return Grupo.objects.create(
        codigo="01",
        nome="Construção",
        criado_por=usuario_ativo,
    )


@pytest.fixture
def material_cadastrado(usuario_ativo: Usuario) -> Material:
    """Cria um material para os testes."""
    return Material.objects.create(
        codigo="123",
        nome="Cimento",
        unidade_medida="SC",
        criado_por=usuario_ativo,
    )


@pytest.fixture
def preco_material_cadastrado(
    material_cadastrado: Material,
    grupo_cadastrado: Grupo,
    usuario_ativo: Usuario,
) -> PrecoMaterial:
    """Cria um preço associado a um material e a um grupo."""
    return PrecoMaterial.objects.create(
        material=material_cadastrado,
        grupo=grupo_cadastrado,
        preco=Decimal("35.50"),
        ano=2026,
        semestre=Semestre.PRIMEIRO_SEMESTRE,
        criado_por=usuario_ativo,
    )


@pytest.fixture
def arquivo_xlsx() -> SimpleUploadedFile:
    """Retorna um arquivo XLSX simples para validar os serializers."""
    return SimpleUploadedFile(
        "materiais.xlsx",
        b"conteudo",
        content_type="application/octet-stream",
    )


@pytest.fixture
def criar_registro_material() -> dict[str, Any]:
    """Cria registros no formato esperado pelo repositório de materiais."""
    return {
        "codigo": "100",
        "nome": "Cimento",
        "unidade_medida": "SC",
        "grupo_codigo": "01",
        "grupo_nome": "Construção",
        "preco": Decimal(12.50),
    }


@pytest.fixture
def grupo_importacao() -> list[dict[str, str]]:
    """Retorna a lista de grupos usada nos cenários de importação."""
    return [{"codigo": "01", "nome": "Construção"}]
