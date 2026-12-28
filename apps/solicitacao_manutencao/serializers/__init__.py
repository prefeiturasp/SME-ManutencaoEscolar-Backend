"""Serializers de solicitações de manutenção organizados por perfil."""

from apps.solicitacao_manutencao.serializers.base_serializer import (
    AnaliseSolicitacaoSerializer,
    FotoLocalReparoSerializer,
    HistoricoSituacaoSolicitacaoSerializer,
    ServicoManutencaoDetalhesSerializer,
    ServicoManutencaoSerializer,
    SolicitacaoManutencaoCriarEditarSerializer,
    SolicitacaoManutencaoDetalheSerializer,
    SolicitacaoManutencaoListSerializer,
)
from apps.solicitacao_manutencao.serializers.dre_serializer import (
    HistoricoAprovacaoSolicitacaoSerializer,
    HistoricoReprovacaoSolicitacaoSerializer,
    HistoricoRevisaoSolicitacaoSerializer,
    SolicitacaoManutencaoDetalheDreSerializer,
    SolicitacaoManutencaoDreCriarSerializer,
)
from apps.solicitacao_manutencao.serializers.sme_serializer import (
    HistoricoAprovacaoGmeSmeSerializer,
    HistoricoReprovacaoGmeSmeSerializer,
    HistoricoRevisaoGmeSmeSerializer,
    SolicitacaoManutencaoDetalheSmeSerializer,
)
from apps.solicitacao_manutencao.serializers.ue_serializer import (
    SolicitacaoManutencaoDetalheUeSerializer,
)

__all__ = [
    "FotoLocalReparoSerializer",
    "AnaliseSolicitacaoSerializer",
    "HistoricoAprovacaoGmeSmeSerializer",
    "HistoricoAprovacaoSolicitacaoSerializer",
    "HistoricoReprovacaoGmeSmeSerializer",
    "HistoricoReprovacaoSolicitacaoSerializer",
    "HistoricoRevisaoGmeSmeSerializer",
    "HistoricoRevisaoSolicitacaoSerializer",
    "HistoricoSituacaoSolicitacaoSerializer",
    "ServicoManutencaoDetalhesSerializer",
    "ServicoManutencaoSerializer",
    "SolicitacaoManutencaoCriarEditarSerializer",
    "SolicitacaoManutencaoDetalheSmeSerializer",
    "SolicitacaoManutencaoDetalheDreSerializer",
    "SolicitacaoManutencaoDetalheSerializer",
    "SolicitacaoManutencaoDetalheUeSerializer",
    "SolicitacaoManutencaoDreCriarSerializer",
    "SolicitacaoManutencaoListSerializer",
]
