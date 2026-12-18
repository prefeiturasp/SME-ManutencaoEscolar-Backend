"""Modelos do domínio de materiais e seus preços por período."""

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models.mixins import BaseModel
from apps.material.constants import ANO_MAXIMO, ANO_MINIMO


class Material(BaseModel):
    """Representa a identificação de um material, sem seu preço."""

    codigo = models.CharField(max_length=30)
    nome = models.CharField(max_length=500)
    unidade_medida = models.CharField(max_length=30)

    class Meta:
        """Configurações do modelo Material."""

        verbose_name = "Material"
        verbose_name_plural = "Materiais"
        ordering = ["codigo", "nome"]
        constraints = [
            models.UniqueConstraint(
                fields=["codigo", "nome", "unidade_medida"],
                condition=models.Q(deletado_em__isnull=True),
                name="material_codigo_nome_unidade_unicos",
            ),
        ]
        indexes = [
            models.Index(fields=["codigo"], name="material_codigo_idx"),
            models.Index(fields=["nome"], name="material_nome_idx"),
        ]

    def __str__(self) -> str:
        """Retorna o código e o nome do material."""
        return f"{self.codigo} - {self.nome}"


class Grupo(BaseModel):
    """Representa um grupo de materiais da planilha de insumos."""

    codigo = models.CharField(max_length=30)
    nome = models.CharField(max_length=255)

    class Meta:
        """Configurações do modelo Grupo."""

        verbose_name = "Grupo de materiais"
        verbose_name_plural = "Grupos de materiais"
        ordering = ["codigo"]
        constraints = [
            models.UniqueConstraint(
                fields=["codigo"],
                condition=models.Q(deletado_em__isnull=True),
                name="material_grupo_codigo_unico",
            ),
        ]

    def __str__(self) -> str:
        """Retorna o código e o nome do grupo."""
        return f"{self.codigo} - {self.nome}"


class PrecoMaterial(BaseModel):
    """Armazena o preço de um material em determinado semestre."""

    material = models.ForeignKey(
        Material,
        on_delete=models.PROTECT,
        related_name="precos",
    )
    grupo = models.ForeignKey(
        Grupo,
        on_delete=models.PROTECT,
        related_name="precos_materiais",
    )
    preco = models.DecimalField(max_digits=20, decimal_places=2)
    ano = models.PositiveSmallIntegerField(
        validators=[
            MinValueValidator(ANO_MINIMO),
            MaxValueValidator(ANO_MAXIMO),
        ]
    )
    semestre = models.PositiveSmallIntegerField()

    class Meta:
        """Configurações do modelo PrecoMaterial."""

        verbose_name = "Preço de material"
        verbose_name_plural = "Preços de materiais"
        ordering = ["-ano", "-semestre", "material__codigo"]
        constraints = [
            models.UniqueConstraint(
                fields=["material", "ano", "semestre"],
                condition=models.Q(deletado_em__isnull=True),
                name="preco_material_periodo_unico",
            ),
            models.CheckConstraint(
                condition=models.Q(semestre__in=[1, 2]),
                name="preco_material_semestre_valido",
            ),
            models.CheckConstraint(
                condition=models.Q(ano__gte=ANO_MINIMO, ano__lte=ANO_MAXIMO),
                name="preco_material_ano_quatro_digitos",
            ),
        ]
        indexes = [
            models.Index(
                fields=["ano", "semestre"],
                name="preco_material_periodo_idx",
            ),
        ]

    def __str__(self) -> str:
        """Retorna a identificação do preço por período."""
        return f"{self.material.codigo} - {self.ano}/{self.semestre}º semestre"
