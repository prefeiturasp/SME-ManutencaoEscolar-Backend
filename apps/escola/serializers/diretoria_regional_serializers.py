"""Serializers de DiretoriaRegional."""

from rest_framework import serializers

from apps.escola.models import DadosDiretoriaRegional, DiretoriaRegional
from apps.escola.serializers.unidade_educacional_serializers import (
    LoteUnidadeEducacionalSerializer,
)


class DiretoriaRegionalSerializer(serializers.ModelSerializer):
    """Serializa os dados dos tipos de escola."""

    class Meta:
        model = DiretoriaRegional
        fields: tuple[str, ...] = (
            "id",
            "codigo",
            "nome",
            "abreviacao",
            "nome_curto",
        )


class DadosDiretoriaRegionalSerializer(serializers.ModelSerializer):
    """Serializa os dados de endereço da diretoria regional."""

    class Meta:
        model = DadosDiretoriaRegional
        fields = (
            "logradouro",
            "numero",
            "bairro",
            "cep",
            "municipio",
            "uf",
        )


class DiretoriaRegionalComDadosSerializer(DiretoriaRegionalSerializer):
    """Serializa a diretoria regional com seus dados de contato e endereço."""

    dados = DadosDiretoriaRegionalSerializer(allow_null=True, read_only=True)
    lote = LoteUnidadeEducacionalSerializer(allow_null=True, read_only=True)

    class Meta(DiretoriaRegionalSerializer.Meta):
        fields = (*DiretoriaRegionalSerializer.Meta.fields, "dados", "lote")
