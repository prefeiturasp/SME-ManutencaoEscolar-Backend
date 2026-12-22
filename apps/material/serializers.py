"""Serializers da API de materiais."""

from django.core.files.uploadedfile import UploadedFile
from rest_framework import serializers

from apps.material.constants import Semestre
from apps.material.models import Grupo, Material, PrecoMaterial


class GrupoConsultaSerializer(serializers.ModelSerializer):
    """Representa os dados do grupo associado ao preço."""

    class Meta:
        model = Grupo
        fields = ["uuid", "codigo", "nome"]


class PrecoMaterialConsultaSerializer(serializers.ModelSerializer):
    """Representa o preço de um material em determinado período."""

    grupo = GrupoConsultaSerializer(read_only=True)

    class Meta:
        model = PrecoMaterial
        fields = ["uuid", "preco", "ano", "semestre", "grupo"]


class MaterialConsultaSerializer(serializers.Serializer):
    """Representa os dados do material e seus preços associados."""

    id = serializers.IntegerField()
    uuid = serializers.UUIDField()
    nome = serializers.CharField()
    codigo = serializers.CharField()
    unidade_medida = serializers.CharField()
    precos = PrecoMaterialConsultaSerializer(many=True, read_only=True)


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
        choices=Semestre.choices,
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


class MaterialListaSerializer(serializers.ModelSerializer):
    """Representa os dados básicos do material na listagem."""

    class Meta:
        model = Material
        fields = ["uuid", "nome", "codigo", "unidade_medida"]
