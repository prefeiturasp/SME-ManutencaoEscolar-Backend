"""Views da API do domínio Material."""

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q, QuerySet
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated
from rest_framework.exceptions import ValidationError as DRFValidationError
from rest_framework.mixins import ListModelMixin, RetrieveModelMixin
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer

from apps.core.pagination import PaginacaoPadrao
from apps.material.filters import MaterialFilter
from apps.material.models import Material
from apps.material.schemas import MATERIAL_SCHEMA
from apps.material.serializers import (
    ImportacaoMaterialResultadoSerializer,
    ImportarMaterialSerializer,
    MaterialConsultaSerializer,
    MaterialListaSerializer,
)
from apps.material.services.importacao_material_service import (
    ImportacaoMaterialService,
)
from apps.usuarios.models import Usuario
from apps.usuarios.permissions import PermissaoCadastros


@MATERIAL_SCHEMA
class MaterialViewSet(
    RetrieveModelMixin,
    ListModelMixin,
    viewsets.GenericViewSet,
):
    """Disponibiliza consulta e importação de materiais."""

    lookup_field = "uuid"
    permission_classes = [PermissaoCadastros]
    pagination_class = PaginacaoPadrao
    serializer_class = MaterialConsultaSerializer
    queryset = Material.objects.prefetch_related(
        "precos",
        "precos__grupo",
    )
    filter_backends = [DjangoFilterBackend]
    filterset_class = MaterialFilter

    http_method_names = ["get", "post", "options"]

    def __init__(self, **kwargs: Any) -> None:
        """Inicializa os serviços utilizados pela view."""
        super().__init__(**kwargs)
        self.importacao_service = ImportacaoMaterialService()

    def get_queryset(self) -> QuerySet[Material]:
        """Retorna os materiais filtrados pelo nome ou código.

        Returns:
            QuerySet: Consulta dos materiais, filtrada pelo termo informado no
                parâmetro `nome_ou_codigo`, quando fornecido.
        """
        queryset = super().get_queryset()
        nome_ou_codigo = self.request.query_params.get(
            "nome_ou_codigo", ""
        ).strip()

        if nome_ou_codigo:
            queryset = queryset.filter(
                Q(nome__icontains=nome_ou_codigo)
                | Q(codigo__icontains=nome_ou_codigo)
            )

        return queryset

    def get_serializer_class(self) -> type[BaseSerializer]:
        """Define o serializer conforme a operação solicitada.

        Returns:
            type[BaseSerializer]: Serializer resumido para listagem de
            materiais ou serializer padrão para as demais operações.
        """
        if self.action == "list":
            return MaterialListaSerializer

        return super().get_serializer_class()

    @action(
        detail=False,
        methods=["post"],
        url_path="importar",
        parser_classes=[MultiPartParser, FormParser],
    )
    def importar(self, request: Request) -> Response:
        """Importa uma planilha e persiste grupos, materiais e preços."""
        serializer = ImportarMaterialSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        usuario = self._obter_usuario()

        try:
            resultado = self.importacao_service.importar(
                arquivo=serializer.validated_data["arquivo"],
                ano=serializer.validated_data.get("ano"),
                semestre=serializer.validated_data.get("semestre"),
                usuario=usuario,
            )
        except DjangoValidationError as exc:
            if hasattr(exc, "message_dict"):
                raise DRFValidationError(exc.message_dict) from exc
            raise DRFValidationError(exc.messages) from exc
        except ValueError as exc:
            raise DRFValidationError(str(exc)) from exc

        resposta = ImportacaoMaterialResultadoSerializer(instance=resultado)
        return Response(resposta.data, status=status.HTTP_200_OK)

    def _obter_usuario(self) -> Usuario:
        """Retorna o usuário autenticado responsável pela importação."""
        usuario = self.request.user
        if not isinstance(usuario, Usuario):
            raise NotAuthenticated("Usuário não identificado.")
        return usuario
