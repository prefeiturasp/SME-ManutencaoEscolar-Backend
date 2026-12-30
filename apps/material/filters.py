"""Filtros do app Material."""

import django_filters
from django.db.models import Q, QuerySet

from apps.material.models import Material


class MaterialFilter(django_filters.FilterSet):
    """Define os filtros disponíveis para consulta de materiais."""

    nome_ou_codigo = django_filters.CharFilter(
        method="filtrar_por_termo",
        label="Nome ou código do material",
    )

    codigo = django_filters.CharFilter(
        field_name="codigo",
        lookup_expr="icontains",
        label="Código do material",
    )
    nome = django_filters.CharFilter(
        field_name="nome",
        lookup_expr="icontains",
        label="Nome do material",
    )
    grupo_codigo = django_filters.CharFilter(
        field_name="precos__grupo__codigo",
        lookup_expr="icontains",
        label="Código do grupo do material",
    )
    grupo_nome = django_filters.CharFilter(
        field_name="precos__grupo__nome",
        lookup_expr="icontains",
        label="Nome do grupo do material",
    )
    ano = django_filters.NumberFilter(
        field_name="precos__ano",
        label="Ano",
    )
    semestre = django_filters.NumberFilter(
        field_name="precos__semestre",
        label="Semestre",
    )

    class Meta:
        model = Material
        fields = [
            "nome_ou_codigo",
            "codigo",
            "nome",
            "grupo_codigo",
            "grupo_nome",
            "ano",
            "semestre",
        ]

    def filtrar_por_termo(
        self, queryset: QuerySet, name: str, value: str
    ) -> QuerySet:
        """Filtra materiais pelo nome ou código.

        Args:
            queryset (QuerySet): Conjunto de materiais disponíveis para
                consulta.
            name (str): Nome do campo utilizado no filtro
            value (str): Termo informado para pesquisa no nome ou código.

        Returns:
            QuerySet: Materiais cujo nome ou código contém o termo informado,
                sem diferenciar letras maiúsculas e minúsculas.
        """
        return queryset.filter(
            Q(nome__icontains=value) | Q(codigo__icontains=value)
        )
