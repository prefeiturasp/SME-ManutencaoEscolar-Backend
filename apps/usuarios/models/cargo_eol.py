"""Modelo referentes ao cargos que tem acesso ao sistema."""

from django.db import models


class CargoEOL(models.Model):
    """
    Modelo responsável por representar os cargos permitidos pelo sistema.

    O cadastro contém somente os dados de identificação e atividade do cargo.
    """

    codigo = models.CharField(unique=True)

    nome = models.CharField(
        max_length=255,
    )

    ativo = models.BooleanField(default=True)

    class Meta:
        verbose_name = "Cargo EOL"
        verbose_name_plural = "Cargos EOL"
        ordering = ["nome"]

    def __str__(self) -> str:
        return f"{self.codigo} - {self.nome}"

    def desativar_cargo(self) -> None:
        self.ativo = False
        self.save(update_fields=["ativo"])

    def ativar_cargo(self) -> None:
        self.ativo = True
        self.save(update_fields=["ativo"])
