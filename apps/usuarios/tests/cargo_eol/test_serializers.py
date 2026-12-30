from django.test import TestCase

from apps.usuarios.models import CargoEOL
from apps.usuarios.serializers.cargo_eol_serializer import CargoEOLSerializer


class TestCargoEOLSerializer(TestCase):
    """Testa o serializer de CargoEOL."""

    def test_deve_serializar_todos_os_campos(self):
        cargo = CargoEOL.objects.create(
            codigo="4444",
            nome="RESPONSAVEL UNIDADE",
            ativo=True,
        )
        serializer = CargoEOLSerializer(cargo)
        assert serializer.data == {
            "id": cargo.id,
            "codigo": "4444",
            "nome": "RESPONSAVEL UNIDADE",
            "ativo": True,
        }

    def test_deve_serializar_cargo_inativo(self):
        cargo = CargoEOL.objects.create(
            codigo="9998",
            nome="COORDENADOR II - ENS MED",
            ativo=False,
        )
        serializer = CargoEOLSerializer(cargo)
        assert serializer.data["ativo"] is False

    def test_nao_deve_permitir_criacao_sem_codigo(self):
        serializer = CargoEOLSerializer(
            data={"nome": "DIRETOR DE ESCOLA", "ativo": True}
        )
        assert not serializer.is_valid()
        assert "codigo" in serializer.errors

    def test_nao_deve_permitir_criacao_sem_nome(self):
        serializer = CargoEOLSerializer(data={"codigo": "3360", "ativo": True})
        assert not serializer.is_valid()
        assert "nome" in serializer.errors
