"""Filtros da API de notificações."""

from typing import Any

import django_filters
from django.db.models import CharField, QuerySet
from django.db.models.functions import Cast

from apps.notificacao.constants import (
    CategoriaNotificacao,
    SituacaoNotificacao,
    TipoNotificacao,
)
from apps.notificacao.models import Notificacao


class NotificacaoFilter(django_filters.FilterSet):
    """Filtra notificações pelos campos exibidos na listagem."""

    codigo = django_filters.CharFilter(method="filtrar_codigo")
    tipo = django_filters.ChoiceFilter(choices=TipoNotificacao.choices)
    categoria = django_filters.ChoiceFilter(
        choices=CategoriaNotificacao.choices
    )
    titulo = django_filters.CharFilter(lookup_expr="icontains")
    situacao = django_filters.ChoiceFilter(
        choices=SituacaoNotificacao.choices, method="filtrar_situacao"
    )

    class Meta:
        """Configura os filtros de notificação."""

        model = Notificacao
        fields = ("codigo", "tipo", "categoria", "titulo", "situacao")

    def filtrar_codigo(self, queryset: QuerySet, name: str, value: str) -> Any:
        """Filtra pelo número da notificação, ignorando zeros à esquerda."""
        numero = value.strip().lstrip("0")
        if not numero:
            return queryset
        return queryset.annotate(
            codigo_texto=Cast("id", output_field=CharField())
        ).filter(codigo_texto__icontains=numero)

    def filtrar_situacao(
        self, queryset: QuerySet, name: str, value: str
    ) -> QuerySet:
        """Filtra pelas notificações lidas ou não lidas."""
        return queryset.filter(lida=value == SituacaoNotificacao.LIDA)
