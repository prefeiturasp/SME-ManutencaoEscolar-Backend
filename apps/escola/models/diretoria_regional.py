"""Modelo de diretoria regional."""

from django.db import models

from apps.escola.models.mixins import DadosContatoEnderecoMixin


class DiretoriaRegional(models.Model):
    """Modelo que representa uma Diretoria Regional de Educação (DRE)."""

    codigo = models.CharField(max_length=20, unique=True)
    nome = models.CharField(max_length=255)
    abreviacao = models.CharField(max_length=50)

    class Meta:
        ordering = ("nome",)
        verbose_name = "Diretoria Regional"
        verbose_name_plural = "Diretorias Regionais"

    def __str__(self) -> str:
        return f"{self.abreviacao} - {self.nome}"

    @property
    def nome_curto(self) -> str:
        """Retorna o nome da Diretoria regional  de forma abreviada."""
        if self.nome and self.nome.startswith(
            "DIRETORIA REGIONAL DE EDUCACAO"
        ):
            return self.nome.replace(
                "DIRETORIA REGIONAL DE EDUCACAO", "DRE"
            ).strip()
        return self.nome


class DadosDiretoriaRegional(DadosContatoEnderecoMixin):
    """Armazena dados de contato e endereço de uma diretoria regional."""

    diretoria_regional = models.OneToOneField(
        "escola.DiretoriaRegional",
        on_delete=models.CASCADE,
        related_name="dados",
    )

    class Meta:
        verbose_name = "Dados da Diretoria Regional"
        verbose_name_plural = "Dados das Diretorias Regionais"

    def __str__(self) -> str:
        return f"Dados de {self.diretoria_regional}"
