"""Serializers da API de materiais."""

from django.core.files.uploadedfile import UploadedFile
from rest_framework import serializers

from apps.material.constants import ANO_MAXIMO, ANO_MINIMO


class MaterialConsultaSerializer(serializers.Serializer):
    """Representa os campos retornados na consulta de materiais."""

    nome = serializers.CharField()
    codigo = serializers.CharField()
    unidade_medida = serializers.CharField()


class ImportarMaterialSerializer(serializers.Serializer):
    """Valida o arquivo e o período opcional da importação."""

    arquivo = serializers.FileField()
    ano = serializers.IntegerField(
        required=False, min_value=ANO_MINIMO, max_value=ANO_MAXIMO
    )
    semestre = serializers.IntegerField(
        required=False, min_value=1, max_value=2
    )

    def validate_arquivo(self, arquivo: UploadedFile) -> UploadedFile:
        """Aceita somente arquivos Excel no formato XLSX."""
        nome = getattr(arquivo, "name", "")
        if not nome.lower().endswith(".xlsx"):
            raise serializers.ValidationError(
                "Envie um arquivo Excel com extensão .xlsx."
            )
        return arquivo
