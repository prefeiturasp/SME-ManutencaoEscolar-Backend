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
MSG_SOLICITACAO_REPROVADA_PELA_DRE = (
    "Usuário {nome} RF {rf} alterou a manutenção n° {codigo} para a "
    'situação "Reprovada (DRE)".'
)
MSG_ACESSAR_SOLICITACAO_PARA_ANALISE = (
    "Acesse AQUI a solicitação para análise."
)
MSG_SOLICITACAO_ENVIADA_PARA_GME = (
    "Usuário {nome} RF {rf} enviou para análise a solicitação de "
    "manutenção n° {codigo}."
)
MSG_SOLICITACAO_ENVIADA_PARA_SUA_ANALISE = (
    "Usuário {nome} RF {rf} enviou para sua análise a solicitação de "
    "manutenção n° {codigo}."
)
MSG_SOLICITACAO_DEVOLVIDA_PARA_REVISAO = (
    "Usuário {nome} RF {rf} alterou a solicitação de manutenção n° {codigo} "
    "para a situação Necessidade de revisão (UE)."
)
MSG_DETALHE_SOLICITACAO_DEVOLVIDA_PARA_REVISAO = (
    "Usuário {nome} RF {rf} alterou a situação da solicitação de manutenção "
    "n° {codigo} para Necessidade de revisão (UE)."
)
MSG_SOLICITACAO_APROVADA_PELA_GME = (
    "Usuário {nome} RF {rf} aprovou a solicitação de manutenção n° {codigo}."
)
MSG_SOLICITACAO_REPROVADA_PELA_GME = (
    "Usuário {nome} RF {rf} reprovou a solicitação de manutenção n° {codigo}."
)
MSG_SOLICITACAO_REVISAO_SOLICITADA_PELA_GME = (
    "Usuário {nome} RF {rf} alterou a solicitação de manutenção n° {codigo} "
    "para a situação Necessidade de revisão (DRE)."
)
MSG_DETALHE_SOLICITACAO_REVISAO_SOLICITADA_PELA_GME = (
    "Usuário {nome} RF {rf} alterou a situação da solicitação de manutenção "
    "n° {codigo} para Necessidade de revisão (DRE)."
)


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
    SOLICITACAO_REPROVADA_PELA_DRE = (
        "solicitacao.reprovada_pela_dre",
        "Solicitação reprovada pela DRE",
    )
    SOLICITACAO_ENVIADA_PARA_GME = (
        "solicitacao.enviada_para_gme_sme",
        "Solicitação enviada para a GME/SME",
    )
    SOLICITACAO_DEVOLVIDA_PARA_REVISAO = (
        "solicitacao.devolvida_para_revisao",
        "Solicitação devolvida para revisão",
    )
    SOLICITACAO_APROVADA_PELA_GME = (
        "solicitacao.aprovada_pela_gme_sme",
        "Solicitação aprovada pela GME/SME",
    )
    SOLICITACAO_REPROVADA_PELA_GME = (
        "solicitacao.reprovada_pela_gme_sme",
        "Solicitação reprovada pela GME/SME",
    )
    SOLICITACAO_REVISAO_SOLICITADA_PELA_GME = (
        "solicitacao.revisao_solicitada_pela_gme_sme",
        "Revisão da solicitação pedida pela GME/SME",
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
