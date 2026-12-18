"""Serializers da API de materiais."""

from django.core.files.uploadedfile import UploadedFile
from rest_framework import serializers


class MaterialConsultaSerializer(serializers.Serializer):
    """Representa os campos retornados na consulta de materiais."""

    nome = serializers.CharField()
    codigo = serializers.CharField()
    unidade_medida = serializers.CharField()


class ImportarMaterialSerializer(serializers.Serializer):
    """Valida o arquivo e o período opcional da importação."""

    arquivo = serializers.FileField(
        required=True,
        allow_empty_file=False,
    )
    ano = serializers.IntegerField(
        required=False,
        allow_null=True,
        min_value=1000,
    )
    semestre = serializers.ChoiceField(
        choices=[1, 2],
        required=False,
        allow_null=True,
    )

    def validate_arquivo(self, arquivo: UploadedFile) -> UploadedFile:
        """Aceita somente arquivos Excel no formato XLSX."""
        nome = getattr(arquivo, "name", "")
        if not nome.lower().endswith(".xlsx"):
            raise serializers.ValidationError(
                "Envie um arquivo Excel com extensão .xlsx."
            )
        return arquivo


class ImportacaoMaterialResultadoSerializer(serializers.Serializer):
    """Representa o resumo da importação realizada."""

    ano = serializers.IntegerField()
    semestre = serializers.IntegerField()
    grupos_criados = serializers.IntegerField()
    materiais_criados = serializers.IntegerField()
    precos_criados = serializers.IntegerField()
    precos_atualizados = serializers.IntegerField()
    total_materiais = serializers.IntegerField()
