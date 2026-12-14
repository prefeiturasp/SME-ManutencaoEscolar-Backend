"""Modelos do domínio de solicitações de manutenção."""

from django.conf import settings
from django.db import models

from apps.core.models.mixins import AnexoMixin, BaseModel
from apps.solicitacao_manutencao.constants import (
    FaseExecucao,
    FaseSolicitacao,
    FaseVistoria,
    PerfisSolicitacao,
    SituacaoSolicitacao,
    TipoAtendimento,
)

SITUACAO_CHOICES = (
    *SituacaoSolicitacao.choices,
    *FaseVistoria.choices,
    *FaseExecucao.choices,
)


class SolicitacaoManutencao(BaseModel):
    """Representa uma solicitação de manutenção escolar."""

    codigo = models.CharField(max_length=255, unique=True)
    tipo_atendimento = models.CharField(
        max_length=20,
        choices=TipoAtendimento.choices,
    )
    informacoes_adicionais = models.TextField(blank=True, default="")
    unidade_educacional = models.ForeignKey(
        "escola.Unidadeeducacional",
        on_delete=models.PROTECT,
        related_name="solicitacoes_manutencao",
        null=True,
        blank=True,
    )
    diretoria_regional = models.ForeignKey(
        "escola.DiretoriaRegional",
        on_delete=models.PROTECT,
        related_name="solicitacoes_manutencao",
        null=True,
        blank=True,
    )
    servidor_responsavel_ue = models.ForeignKey(
        "escola.ResponsavelUnidade",
        on_delete=models.PROTECT,
        related_name="solicitacoes_manutencao",
        null=True,
        blank=True,
    )
    situacao = models.CharField(
        max_length=30,
        choices=SITUACAO_CHOICES,
        default=SituacaoSolicitacao.NAO_ENVIADO_DRE,
    )
    solicitante = models.CharField(
        max_length=20,
        choices=PerfisSolicitacao.choices,
        default=PerfisSolicitacao.UE,
    )
    data_envio = models.DateTimeField(null=True, blank=True, editable=False)
    fase = models.CharField(
        max_length=20,
        choices=FaseSolicitacao.choices,
        default=FaseSolicitacao.SOLICITACAO,
    )

    class Meta:
        """Configura os metadados da solicitação."""

        verbose_name = "Solicitação de manutenção"
        verbose_name_plural = "Solicitações de manutenção"
        ordering = ["-id"]

    def __str__(self) -> str:
        """Retorna o código da solicitação."""
        return f"{self.codigo} - {self.unidade_educacional}"


class HistoricoAnaliseSolicitacao(BaseModel):
    """Representa o histórico de análises de uma solicitação."""

    solicitacao_manutencao = models.ForeignKey(
        SolicitacaoManutencao,
        on_delete=models.CASCADE,
        related_name="analises_solicitacao",
    )
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="analises_solicitacao",
    )
    decisao = models.CharField(
        max_length=30, choices=SituacaoSolicitacao.choices
    )
    data_alteracao = models.DateTimeField(
        blank=True, null=True, editable=False
    )
    observacoes = models.TextField(blank=True, default="")


class HistoricoSituacaoSolicitacao(BaseModel):
    """Registra cada situação assumida por uma solicitação."""

    solicitacao_manutencao = models.ForeignKey(
        SolicitacaoManutencao,
        on_delete=models.CASCADE,
        related_name="historico_situacoes",
    )
    situacao = models.CharField(max_length=30, choices=SITUACAO_CHOICES)
    fase = models.CharField(max_length=20, choices=FaseSolicitacao.choices)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="historico_situacoes_solicitacao",
    )
    observacoes = models.TextField(blank=True, default="")

    class Meta:
        """Configura os metadados do histórico de situações."""

        verbose_name = "Histórico de situação da solicitação"
        verbose_name_plural = "Histórico de situações das solicitações"
        ordering = ["-criado_em", "-id"]

    def __str__(self) -> str:
        """Retorna a solicitação e a situação registrada."""
        return f"{self.solicitacao_manutencao_id} - {self.situacao}"


class ServicoManutencao(BaseModel):
    """Representa um serviço incluído em uma solicitação."""

    solicitacao_manutencao = models.ForeignKey(
        SolicitacaoManutencao,
        on_delete=models.CASCADE,
        related_name="servicos_manutencao",
    )
    servico = models.ForeignKey(
        "servico.Servico",
        on_delete=models.PROTECT,
        related_name="servicos_manutencao",
        null=True,
        blank=True,
    )
    servico_especifico = models.CharField(
        max_length=255,
        blank=True,
    )
    local_reparo = models.CharField(max_length=255)
    descricao = models.TextField()

    class Meta:
        """Configura os metadados do serviço de manutenção."""

        verbose_name = "Serviço de manutenção"
        verbose_name_plural = "Serviços de manutenção"
        ordering = ["-id"]

    def __str__(self) -> str:
        """Retorna o serviço específico e o local do reparo."""
        return f"{self.servico_especifico} - {self.local_reparo}"


class FotoLocalReparo(AnexoMixin):
    """Representa uma foto associada a um serviço de manutenção."""

    servico_manutencao = models.ForeignKey(
        ServicoManutencao,
        on_delete=models.CASCADE,
        related_name="fotos",
    )
    arquivo = models.FileField(upload_to="solicitacao_manutencao/anexos/")

    class Meta:
        """Configura os metadados da foto do local do reparo."""

        verbose_name = "Foto do local do reparo"
        verbose_name_plural = "Fotos do local do reparo"
        ordering = ["-id"]
