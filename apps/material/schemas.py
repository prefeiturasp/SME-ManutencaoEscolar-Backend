"""Schemas OpenAPI dos endpoints de materiais."""

from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    extend_schema,
    extend_schema_view,
)

from apps.material.serializers import (
    ImportacaoMaterialResultadoSerializer,
    ImportarMaterialSerializer,
    MaterialConsultaSerializer,
    MaterialListaSerializer,
)

_TAG_MATERIAL = "Material"
MENSAGEM_ERRO_401 = "Credenciais inválidas."
MENSAGEM_ERRO_500 = "Erro interno no servidor."

MATERIAL_SCHEMA = extend_schema_view(
    list=extend_schema(
        tags=[_TAG_MATERIAL],
        summary="Consulta materiais por nome ou código",
        description=(
            "Retorna materiais cujo nome ou código contenha o termo informado."
            " A resposta contém somente nome, código e unidade de medida."
        ),
        operation_id="consultarMateriais",
        parameters=[
            OpenApiParameter(
                name="busca",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                required=False,
                description="Parte do nome ou código do material.",
            ),
        ],
        responses={
            200: MaterialListaSerializer(many=True),
            401: OpenApiResponse(description=MENSAGEM_ERRO_401),
            500: OpenApiResponse(description=MENSAGEM_ERRO_500),
        },
    ),
    retrieve=extend_schema(
        tags=["Material"],
        summary="Consulta material por ID",
        description="Retorna os dados de um material específico.",
        operation_id="consultarMaterialPorId",
        responses={
            200: MaterialConsultaSerializer,
            401: OpenApiResponse(description=MENSAGEM_ERRO_401),
            404: OpenApiResponse(description="Material não encontrado."),
            500: OpenApiResponse(description=MENSAGEM_ERRO_500),
        },
    ),
    importar=extend_schema(
        tags=[_TAG_MATERIAL],
        summary="Importa materiais e preços de uma planilha Excel",
        description=(
            "Importa materiais, grupos e preços a partir de uma planilha "
            "Excel. O arquivo XLSX é obrigatório. Ano e semestre são opcionais"
            " e, quando não informados, são identificados pela DATA-BASE da "
            "planilha."
        ),
        operation_id="importarMateriais",
        request={
            "multipart/form-data": ImportarMaterialSerializer,
        },
        responses={
            200: ImportacaoMaterialResultadoSerializer,
            400: OpenApiResponse(description="Arquivo ou dados inválidos."),
            401: OpenApiResponse(description=MENSAGEM_ERRO_401),
            500: OpenApiResponse(description=MENSAGEM_ERRO_500),
        },
    ),
)
