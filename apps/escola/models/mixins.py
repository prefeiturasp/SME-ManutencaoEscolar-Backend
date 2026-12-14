"""Modelos abstratos compartilhados pelo app escola."""

from django.db import models

from apps.core.models.mixins import BaseModel


class DadosContatoEnderecoMixin(BaseModel):
    """Campos de contato e endereço sincronizados com o EOL."""

    email = models.EmailField(
        blank=True,
        default="",
    )
    telefone = models.CharField(
        max_length=30,
        blank=True,
        default="",
    )
    logradouro = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )
    numero = models.CharField(
        max_length=30,
        blank=True,
        default="",
    )
    bairro = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )
    cep = models.CharField(
        max_length=8,
        blank=True,
        default="",
    )
    municipio = models.CharField(
        max_length=255,
        blank=True,
        default="",
    )
    uf = models.CharField(
        max_length=2,
        blank=True,
        default="",
    )

    class Meta:
        """Configura o modelo como abstrato."""

        abstract = True
