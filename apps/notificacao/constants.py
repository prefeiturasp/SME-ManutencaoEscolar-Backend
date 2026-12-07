"""Escolhas e mensagens do domínio de notificações."""

from django.db import models

MSG_NOTIFICACAO_NAO_ENCONTRADA = "Notificação não encontrada."
MSG_SOLICITACAO_ENVIADA_PARA_ANALISE = (
    "Usuário {nome} RF {rf} registrou a solicitação de manutenção "
    "n° {codigo} para análise."
)
MSG_CONFERIR_SOLICITACAO = (
    "Clique AQUI para conferir todos os dados da solicitação realizada."
)
MSG_SOLICITACAO_APROVADA_PELA_DRE = (
    "Usuário {nome} RF {rf} alterou a manutenção n° {codigo} para a "
    'situação "Aprovada (DRE)".'
)
MSG_ACESSAR_SOLICITACAO = "Acesse AQUI a solicitação para acompanhamento."


class EventoWebhook(models.TextChoices):
    """Define os eventos publicados no webhook de notificações."""

    SOLICITACAO_ENVIADA_PARA_DRE = (
        "solicitacao.enviada_para_dre",
        "Solicitação enviada para a DRE",
    )
    SOLICITACAO_APROVADA_PELA_DRE = (
        "solicitacao.aprovada_pela_dre",
        "Solicitação aprovada pela DRE",
    )


class TipoNotificacao(models.TextChoices):
    """Define os tipos de notificação."""

    SOLICITACAO_MANUTENCAO = (
        "solicitacao_manutencao",
        "Solicitação de Manutenção",
    )


class CategoriaNotificacao(models.TextChoices):
    """Define as categorias de notificação."""

    AVISO = "aviso", "Aviso"


class SituacaoNotificacao(models.TextChoices):
    """Define as situações de leitura de uma notificação."""

    NAO_LIDA = "nao_lida", "Não lida"
    LIDA = "lida", "Lida"
