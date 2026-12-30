import pytest

from apps.usuarios.models import CargoEOL


@pytest.mark.django_db
class TestCargoEOLModel:
    def test_str(self):
        cargo = CargoEOL.objects.create(codigo="9999", nome="Diretor")
        assert str(cargo) == "9999 - Diretor"

    def test_desativar_cargo(self):
        cargo = CargoEOL.objects.create(
            codigo="9999", nome="Diretor", ativo=True
        )
        cargo.desativar_cargo()
        cargo.refresh_from_db()
        assert cargo.ativo is False

    def test_ativar_cargo(self):
        cargo = CargoEOL.objects.create(
            codigo="9999", nome="Diretor", ativo=False
        )
        cargo.ativar_cargo()
        cargo.refresh_from_db()
        assert cargo.ativo is True
