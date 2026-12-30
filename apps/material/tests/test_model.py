"""Testes dos modelos da aplicação Material."""

from decimal import Decimal

import pytest

from apps.material.constants import Semestre
from apps.material.models import PrecoMaterial


@pytest.mark.django_db
class TestMaterial:
    """Testa o modelo Material."""

    def test_deve_retornar_codigo_e_nome(self, material_cadastrado):
        """Deve apresentar o código e o nome do material."""
        assert str(material_cadastrado) == "123 - Cimento"


@pytest.mark.django_db
class TestGrupo:
    """Testa o modelo Grupo."""

    def test_deve_retornar_codigo_e_nome(self, grupo_cadastrado):
        """Deve apresentar o código e o nome do grupo."""
        assert str(grupo_cadastrado) == "01 - Materiais"


@pytest.mark.django_db
class TestPrecoMaterial:
    """Testa o modelo PrecoMaterial."""

    def test_deve_retornar_descricao_do_preco(
        self,
        material_cadastrado,
        grupo_cadastrado,
        usuario_ativo,
    ):
        """Deve apresentar material, período e valor do preço."""
        preco = PrecoMaterial.objects.create(
            material=material_cadastrado,
            grupo=grupo_cadastrado,
            preco=Decimal("35.50"),
            ano=2026,
            semestre=Semestre.PRIMEIRO_SEMESTRE,
            criado_por=usuario_ativo,
        )

        assert str(preco) == ("123 - Cimento - 2026/1º semestre - R$ 35,50")
