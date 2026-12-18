"""Rotas da API do domínio Material."""

from rest_framework.routers import DefaultRouter

from apps.material.api.views import MaterialViewSet

router = DefaultRouter()
router.trailing_slash = "/?"
router.register(r"materiais", MaterialViewSet, basename="materiais")

urlpatterns = router.urls
