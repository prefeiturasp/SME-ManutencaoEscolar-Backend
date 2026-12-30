"""Model responsável pelo histórico de acesso dos usuários."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models.mixins import BaseModel
from apps.usuarios.constants import PerfilAcesso


class HistoricoAcessoUsuario(BaseModel):
    """Representa o histórico de perfis e vínculos de acesso do usuário."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="historicos_acesso",
    )

    perfil = models.CharField(
        max_length=70,
        choices=PerfilAcesso.choices,
    )

    unidade_educacional = models.ForeignKey(
        "escola.Unidadeeducacional",
        on_delete=models.PROTECT,
        related_name="historicos_acesso",
        null=True,
        blank=True,
    )

    diretoria_regional = models.ForeignKey(
        "escola.DiretoriaRegional",
        on_delete=models.PROTECT,
        related_name="historicos_acesso",
        null=True,
        blank=True,
    )

    empresa = models.ForeignKey(
        "empresa.Empresa",
        on_delete=models.PROTECT,
        related_name="historicos_acesso",
        null=True,
        blank=True,
    )

    data_inicio = models.DateTimeField(default=timezone.now)

    data_fim = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        verbose_name = "Histórico de acesso do usuário"
        verbose_name_plural = "Históricos de acesso dos usuários"
        ordering = ("-data_inicio",)
        constraints = [
            models.UniqueConstraint(
                fields=["usuario"],
                condition=Q(
                    data_fim__isnull=True,
                    deletado_em__isnull=True,
                ),
                name="unique_usuario_acesso_ativo",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        perfil=PerfilAcesso.UE,
                        unidade_educacional__isnull=False,
                        diretoria_regional__isnull=True,
                        empresa__isnull=True,
                    )
                    | Q(
                        perfil=PerfilAcesso.DRE,
                        unidade_educacional__isnull=True,
                        diretoria_regional__isnull=False,
                        empresa__isnull=True,
                    )
                    | Q(
                        perfil=PerfilAcesso.EMPRESA,
                        unidade_educacional__isnull=True,
                        diretoria_regional__isnull=True,
                        empresa__isnull=False,
                    )
                    | Q(
                        perfil=PerfilAcesso.SME,
                        unidade_educacional__isnull=True,
                        diretoria_regional__isnull=True,
                        empresa__isnull=True,
                    )
                ),
                name="historico_acesso_perfil_vinculo_valido",
            ),
            models.CheckConstraint(
                condition=(
                    Q(data_fim__isnull=True)
                    | Q(data_fim__gte=models.F("data_inicio"))
                ),
                name="historico_acesso_periodo_valido",
            ),
        ]

    def __str__(self) -> str:
        return (
            f"{self.usuario} - {self.get_perfil_display()} "
            f"({self.data_inicio:%d/%m/%Y})"
        )

    def clean(self) -> None:
        """Valida os vínculos institucionais conforme o perfil."""
        super().clean()

        vinculos = {
            "unidade_educacional": self.unidade_educacional_id,
            "diretoria_regional": self.diretoria_regional_id,
            "empresa": self.empresa_id,
        }

        vinculo_esperado = {
            PerfilAcesso.UE.value: "unidade_educacional",
            PerfilAcesso.DRE.value: "diretoria_regional",
            PerfilAcesso.EMPRESA.value: "empresa",
            PerfilAcesso.SME.value: None,
        }

        erros = {}

        if self.perfil not in vinculo_esperado:
            erros["perfil"] = "Perfil de acesso inválido."
        else:
            esperado = vinculo_esperado[self.perfil]

            for campo, valor in vinculos.items():
                if campo == esperado and valor is None:
                    erros[campo] = (
                        "Este vínculo é obrigatório para o perfil informado."
                    )
                elif campo != esperado and valor is not None:
                    erros[campo] = (
                        "Este vínculo não é permitido para o perfil informado."
                    )

        if (
            self.data_fim
            and self.data_inicio
            and self.data_fim < self.data_inicio
        ):
            erros["data_fim"] = (
                "A data de encerramento não pode ser anterior "
                "à data de início."
            )
        if erros:
            raise ValidationError(erros)
