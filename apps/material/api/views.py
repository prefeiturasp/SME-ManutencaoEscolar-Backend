"""Views da API do domínio Material."""

from rest_framework import viewsets


class MaterialViewSet(viewsets.GenericViewSet):
    """Disponibiliza consulta e importação de materiais."""
