"""
URL configuration for apps project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.permissions import AllowAny

BASE_URL_API = "api/v1/"

urlpatterns = [
    path(
        "api/v1/schema/",
        SpectacularAPIView.as_view(
            authentication_classes=[],
            permission_classes=[AllowAny],
        ),
        name="schema",
    ),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(
            url_name="schema",
            authentication_classes=[],
            permission_classes=[AllowAny],
        ),
        name="swagger-ui",
    ),
    path(BASE_URL_API, include("apps.core.api.urls")),
    path(BASE_URL_API, include("apps.empresa.api.urls")),
    path(BASE_URL_API, include("apps.servico.api.urls")),
    path(BASE_URL_API, include("apps.usuarios.api.urls")),
    path(BASE_URL_API, include("apps.escola.api.urls")),
    path(BASE_URL_API, include("apps.lote.api.urls")),
    path(BASE_URL_API, include("apps.cargo.api.urls")),
    path(BASE_URL_API, include("apps.profissional.api.urls")),
    path(BASE_URL_API, include("apps.equipe.api.urls")),
    path(BASE_URL_API, include("apps.solicitacao_manutencao.api.urls")),
    path(BASE_URL_API, include("apps.notificacao.api.urls")),
    path(BASE_URL_API, include("apps.material.api.urls")),
]
