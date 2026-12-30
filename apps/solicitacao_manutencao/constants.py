"""Escolhas do domínio de solicitações de manutenção."""

from django.db import models

ROTA_VISUALIZAR_SOLICITACAO = "/solicitacao_manutencao/visualizar/{uuid}"

MSG_SOLICITACAO_APROVADA_DRE = (
    "A solicitação nº {codigo} foi aprovada e enviada para a GME/SME."
)
MSG_SOLICITACAO_REPROVADA_DRE = "A solicitação nº {codigo} foi reprovada."
MSG_SOLICITACAO_REVISAO_DRE = (
    "Solicitação de manutenção cód: {codigo} foi enviada para a revisão da UE."
)
MSG_SOLICITACAO_APROVADA_GME_SME = (
    "A solicitação nº {codigo} foi aprovada e enviada para a vistoria."
)
MSG_SOLICITACAO_REPROVADA_GME_SME = "A solicitação nº {codigo} foi reprovada."
MSG_SOLICITACAO_REVISAO_GME_SME = (
    "Solicitação de manutenção cód: {codigo} foi enviada para revisão da DRE."
)
MSG_SITUACAO_GME_SME_DEVE_SER_APROVADA = (
    "A decisão informada deve ser de aprovação da GME/SME."
)
MSG_SITUACAO_GME_SME_DEVE_SER_REPROVADA = (
    "A situação informada deve ser de reprovação da GME/SME."
)
MSG_SITUACAO_GME_SME_DEVE_SER_REVISAO = (
    "A decisão informada deve ser de necessidade de revisão da GME/SME."
)
MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_GME_SME = (
    "Apenas solicitações aguardando análise da GME/SME podem ser analisadas."
)
MSG_SOLICITACAO_NAO_AGUARDA_ANALISE_DRE = (
    "Apenas solicitações da UE aguardando análise da DRE podem ser "
    "analisadas."
)
MSG_SITUACAO_DRE_DEVE_SER_APROVADA = (
    "A decisão informada deve ser de aprovação da DRE."
)
MSG_SITUACAO_DRE_DEVE_SER_REPROVADA = (
    "A decisão informada deve ser de reprovação da DRE."
)
MSG_SITUACAO_DRE_DEVE_SER_REVISAO = (
    "A decisão informada deve ser de necessidade de revisão da UE."
)
MSG_DRE_DIFERENTE_DO_USUARIO = (
    "A diretoria regional informada não corresponde à DRE do usuário."
)
MSG_UNIDADE_FORA_DA_DRE_DO_USUARIO = (
    "A unidade educacional informada não pertence à DRE do usuário."
)
MSG_EDICAO_PERMITIDA_APENAS_A_MESMA_DRE = (
    "Apenas usuários da DRE que criou a solicitação podem editá-la."
)
MSG_EXCLUSAO_PERMITIDA_APENAS_NAO_ENVIADA_GME_SME = (
    "Apenas solicitações não enviadas para a GME/SME podem ser excluídas."
)
MSG_SOLICITACAO_COM_REGISTRO_DE_ENVIO_GME_SME = (
    "Solicitações com registro de envio para a GME/SME não podem ser "
    "excluídas."
)
MSG_SERVIDOR_RESPONSAVEL_UE_OBRIGATORIO = (
    "Informe o servidor responsável da unidade educacional."
)
MSG_SERVIDOR_RESPONSAVEL_UE_SEM_UNIDADE = (
    "O servidor responsável só pode ser informado com a unidade educacional."
)


class TipoAtendimento(models.TextChoices):
    """Define os tipos de atendimento de uma solicitação."""

    COMUM = "comum", "Comum"
    URGENTE = "urgente", "Urgente"


class PerfisSolicitacao(models.TextChoices):
    """Define os perfis de usuários solicitantes."""

    UE = "ue", "UE"
    DRE = "dre", "DRE"


class FaseSolicitacao(models.TextChoices):
    """Define as fases de uma solicitação."""

    SOLICITACAO = "solicitacao", "Solicitação"
    VISTORIA = "vistoria", "Vistoria"
    EXECUCAO = "execucao", "Execução"


class SituacaoSolicitacao(models.TextChoices):
    """Define as situações de uma solicitação."""

    NAO_ENVIADO_DRE = "nao_enviado_dre", "Não enviada para a DRE"
    AGUARDANDO_ANALISE_DRE = (
        "aguardando_analise_dre",
        "Aguardando Análise da DRE",
    )
    APROVADA_DRE = "aprovada_dre", "Aprovada (DRE)"
    REPROVADA_DRE = "reprovada_dre", "Reprovada (DRE)"
    NECESSIDADE_REVISAO_UE = (
        "necessidade_revisao_ue",
        "Necessidade de revisão (UE)",
    )
    NAO_ENVIADO_GME_SME = (
        "nao_enviado_gme_sme",
        "Não enviada para a GME/SME",
    )
    AGUARDANDO_ANALISE_GME_SME = (
        "aguardando_analise_gme_sme",
        "Aguardando análise GME/SME",
    )
    APROVADA_GME_SME = "aprovada_gme_sme", "Aprovada (GME/SME)"
    REPROVADA_GME_SME = "reprovada_gme_sme", "Reprovada (GME/SME)"
    NECESSIDADE_REVISAO_DRE = (
        "necessidade_revisao_dre",
        "Necessidade de revisão (DRE)",
    )


class FaseVistoria(models.TextChoices):
    """Define as fases de vistoria de uma solicitação."""

    VISTORIA_AGUARDANDO = (
        "aguardando_vistoria",
        "Vistoria aguardando agendamento",
    )
    VISTORIA_AGENDADA = "vistoria_agendada", "Vistoria agendada"
    VISTORIA_ATRASADA = "vistoria_atrasada", "Vistoria atrasada"
    VISTORIA_REALIZADA = "vistoria_realizada", "Vistoria realizada"
    VISTORIA_APROVADA = "vistoria_aprovada", "Vistoria aprovada"
    VISTORIA_EM_REVISAO = "vistoria_em_revisao", "Vistoria em revisão"


class FaseExecucao(models.TextChoices):
    """Define as fases de execução de uma solicitação."""

    EXECUCAO_AGUARDANDO = (
        "execucao_aguardando",
        "Execução aguardando agendamento",
    )
    EXECUCAO_AGENDADA = "execucao_agendada", "Execução agendada"
    EXECUCAO_EM_ANDAMENTO = "execucao_em_andamento", "Execução em andamento"
    EXECUCAO_ATRASADA = "execucao_atrasada", "Execução atrasada"
    EXECUCAO_REALIZADA = "execucao_realizada", "Execução realizada"
    EXECUCAO_COM_ATESTE_UE = "execucao_com_ateste_ue", "Execução com ateste UE"


SITUACOES_VISIVEIS_GME_SME = (
    SituacaoSolicitacao.AGUARDANDO_ANALISE_GME_SME,
    SituacaoSolicitacao.APROVADA_GME_SME,
    SituacaoSolicitacao.REPROVADA_GME_SME,
    SituacaoSolicitacao.NECESSIDADE_REVISAO_DRE,
)

FASES_VISIVEIS_GME_SME = (
    FaseSolicitacao.VISTORIA,
    FaseSolicitacao.EXECUCAO,
)
