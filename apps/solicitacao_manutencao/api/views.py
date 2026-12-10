"""Views da API de solicitações de manutenção."""

from collections.abc import Callable
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import NotAuthenticated
from rest_framework.mixins import ListModelMixin
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.serializers import ValidationError as DRFValidationError
from rest_framework.viewsets import GenericViewSet

from apps.core.exceptions import AnexoArquivoError
from apps.solicitacao_manutencao.constants import (
    FaseExecucao,
    FaseSolicitacao,
    FaseVistoria,
    SituacaoSolicitacao,
    TipoAtendimento,
)
from apps.solicitacao_manutencao.filters import SolicitacaoManutencaoFilter
from apps.solicitacao_manutencao.schemas import SOLICITACAO_MANUTENCAO_SCHEMA
from apps.solicitacao_manutencao.serializers import (
    HistoricoAnaliseSolicitacaoSerializer,
    HistoricoReprovacaoSolicitacaoSerializer,
    HistoricoRevisaoSolicitacaoSerializer,
    HistoricoSituacaoSolicitacaoSerializer,
    SolicitacaoManutencaoCriarEditarSerializer,
    SolicitacaoManutencaoDetalheDreSmeSerializer,
    SolicitacaoManutencaoDetalheUeSerializer,
    SolicitacaoManutencaoDreCriarSerializer,
    SolicitacaoManutencaoListSerializer,
)
from apps.solicitacao_manutencao.services.dre_services import (
    SolicitacaoManutencaoDreService,
)
from apps.solicitacao_manutencao.services.solicitacao_service import (
    SolicitacaoManutencaoService,
)
from apps.solicitacao_manutencao.services.ue_services import (
    SolicitacaoManutencaoUeService,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import Usuario
from apps.usuarios.permissions import (
    PermissaoPerfilDRE,
    PermissaoPerfilUE,
    PermissaoSolicitacoes,
)

MSG_SOLICITACAO_NAO_ENCONTRADA = "Solicitação não encontrada."
MSG_USUARIO_NAO_IDENTIFICADO = "Usuário não identificado."


@SOLICITACAO_MANUTENCAO_SCHEMA
class SolicitacaoManutencaoViewSet(ListModelMixin, GenericViewSet):
    """Disponibiliza a criação, edição e consulta de solicitações."""

    permission_classes = [PermissaoSolicitacoes]

    http_method_names = ["get", "post", "put", "delete", "options"]
    filter_backends = [DjangoFilterBackend]
    filterset_class = SolicitacaoManutencaoFilter
    lookup_field = "uuid"
    serializer_classes: dict[str, type[BaseSerializer]] = {
        "list": SolicitacaoManutencaoListSerializer,
        "aprovar_solicitacao_pela_dre": HistoricoAnaliseSolicitacaoSerializer,
        "reprovar_solicitacao_pela_dre": (
            HistoricoReprovacaoSolicitacaoSerializer
        ),
        "dre_solicita_revisao": HistoricoRevisaoSolicitacaoSerializer,
        "historico": HistoricoSituacaoSolicitacaoSerializer,
        "dre_cria_solicitacao": SolicitacaoManutencaoDreCriarSerializer,
        "dre_edita_solicitacao": SolicitacaoManutencaoDreCriarSerializer,
    }

    def __init__(self, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.service = SolicitacaoManutencaoService()
        self.ue_service = SolicitacaoManutencaoUeService()
        self.dre_service = SolicitacaoManutencaoDreService()

    def get_serializer_class(self) -> type[BaseSerializer]:
        """Retorna o serializer apropriado para a ação atual.

        Nos detalhes, o serializer é escolhido conforme o perfil do usuário.
        """
        if self.action == "retrieve":
            usuario = self._usuario_logado()
            perfil = usuario.perfil if usuario is not None else None
            if perfil in (PerfilAcesso.DRE, PerfilAcesso.SME):
                return SolicitacaoManutencaoDetalheDreSmeSerializer
            return SolicitacaoManutencaoDetalheUeSerializer

        return self.serializer_classes.get(
            self.action, SolicitacaoManutencaoCriarEditarSerializer
        )

    def _usuario_logado(self) -> Usuario | None:
        """Retorna o usuário autenticado, quando houver."""
        usuario = self.request.user
        return usuario if usuario.is_authenticated else None

    def get_queryset(
        self,
    ) -> Any:
        """Retorna o queryset das solicitações visíveis ao usuário.

        Returns:
            Queryset de solicitações visíveis para o usuário autenticado.
        """
        return self.service.listar_por_usuario(self._usuario_logado())

    def retrieve(self, request: Request, uuid: str) -> Response:
        """Retorna os detalhes de uma solicitação visível pelo UUID.

        Args:
            request: Requisição de consulta.
            uuid: UUID da solicitação.

        Returns:
            Resposta com os dados detalhados da solicitação.

        Raises:
            Http404: Se a solicitação não existir ou não estiver visível.
        """
        solicitacao = self.service.get_detalhes_solicitacao(
            self._usuario_logado(), uuid
        )
        if solicitacao is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        serializer = self.get_serializer(solicitacao)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="historico")
    def historico(self, request: Request, uuid: str) -> Response:
        """Retorna o histórico de situações de uma solicitação visível.

        Args:
            request: Requisição de consulta.
            uuid: UUID da solicitação.

        Returns:
            Resposta com os registros do mais recente ao mais antigo.

        Raises:
            Http404: Se a solicitação não existir ou não estiver visível.
        """
        historico = self.service.listar_historico_situacoes(
            self._usuario_logado(), uuid
        )
        if historico is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        return Response(self.get_serializer(historico, many=True).data)

    @action(detail=False, methods=["get"], url_path="situacoes")
    def situacoes(self, request: Request) -> Response:
        """Retorna as situações disponíveis para uma solicitação.

        Args:
            request: Requisição para consulta das situações.

        Returns:
            Resposta com os valores e rótulos das situações.
        """
        return Response(
            {
                choice.value: [
                    {"value": sub_choice.value, "label": sub_choice.label}
                    for sub_choice in enum_choices
                ]
                for choice, enum_choices in (
                    (FaseSolicitacao.SOLICITACAO, SituacaoSolicitacao),
                    (FaseSolicitacao.VISTORIA, FaseVistoria),
                    (FaseSolicitacao.EXECUCAO, FaseExecucao),
                )
            },
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="fases")
    def fases(self, request: Request) -> Response:
        """Retorna as fases disponíveis para uma solicitação.

        Args:
            request: Requisição para consulta das fases.

        Returns:
            Resposta com os valores e rótulos das fases.
        """
        return Response(
            [
                {"value": choice.value, "label": choice.label}
                for choice in FaseSolicitacao
            ],
            status=status.HTTP_200_OK,
        )

    @action(detail=False, methods=["get"], url_path="tipos-atendimento")
    def tipos_atendimento(self, request: Request) -> Response:
        """Retorna os tipos de atendimento disponíveis.

        Args:
            request: Requisição para consulta dos tipos de atendimento.

        Returns:
            Resposta com os valores e rótulos dos tipos de atendimento.
        """
        return Response(
            [
                {"value": choice.value, "label": choice.label}
                for choice in TipoAtendimento
            ],
            status=status.HTTP_200_OK,
        )

    @action(
        detail=False,
        methods=["post"],
        url_path="solicitacao-ue",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilUE],
    )
    def unidade_cria_solicitacao(self, request: Request) -> Response:
        """Cria uma solicitação de manutenção para uma UE.

        Args:
            request: Requisição com os dados da solicitação.

        Returns:
            Resposta com os dados da solicitação criada.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._criar_solicitacao(request, self.ue_service.criar)

    @action(
        detail=False,
        methods=["post"],
        url_path="solicitacao-dre",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilDRE],
    )
    def dre_cria_solicitacao(self, request: Request) -> Response:
        """Cria uma solicitação de manutenção pela DRE.

        Args:
            request: Requisição com os dados da solicitação.

        Returns:
            Resposta com os dados da solicitação criada.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._criar_solicitacao(request, self.dre_service.criar)

    def _criar_solicitacao(
        self,
        request: Request,
        criar: Callable[..., dict[str, Any]],
    ) -> Response:
        """Executa o fluxo comum de criação de uma solicitação.

        Args:
            request: Requisição com os dados da solicitação e o parâmetro
                ``enviar``.
            criar: Método do serviço que cria a solicitação.

        Returns:
            Resposta com os dados da solicitação criada.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
            DRFValidationError: Se o serviço rejeitar os dados informados.
        """
        usuario = self._usuario_logado()
        if usuario is None:
            raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        enviar = request.query_params.get("enviar") == "true"
        try:
            serializer.instance = criar(
                serializer.validated_data,
                usuario,
                enviar=enviar,
            )
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc

        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(
        detail=False,
        methods=["delete"],
        url_path=r"deletar-solicitacao-ue/(?P<uuid>[^/.]+)",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilUE],
    )
    def unidade_deleta_solicitacao(
        self, request: Request, uuid: str
    ) -> Response:
        """Exclui logicamente uma solicitação visível à unidade.

        Args:
            request: Requisição de exclusão.
            uuid: UUID da solicitação.

        Returns:
            Resposta sem conteúdo após a exclusão.

        Raises:
            NotAuthenticated: Se o usuário não for identificado.
            Http404: Se a solicitação não estiver visível.
        """
        usuario = self._usuario_logado()
        if usuario is None:
            raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
        solicitacao = self.service.get_detalhes_solicitacao(usuario, uuid)
        if solicitacao is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        try:
            self.ue_service.deletar(solicitacao, usuario)
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=False,
        methods=["put"],
        url_path=r"editar-solicitacao-ue/(?P<uuid>[^/.]+)",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilUE],
    )
    def unidade_edita_solicitacao(
        self, request: Request, uuid: str
    ) -> Response:
        """Unidade Educacional atualiza uma solicitação de manutenção.

        Args:
            request: Requisição com os dados atualizados.
            uuid: UUID da solicitação a atualizar.

        Returns:
            Resposta com os dados atualizados da solicitação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._editar_solicitacao(
            request, uuid, self.ue_service.atualizar
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"editar-solicitacao-dre/(?P<uuid>[^/.]+)",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilDRE],
    )
    def dre_edita_solicitacao(self, request: Request, uuid: str) -> Response:
        """DRE atualiza uma solicitação de manutenção criada por ela.

        Args:
            request: Requisição com os dados atualizados.
            uuid: UUID da solicitação a atualizar.

        Returns:
            Resposta com os dados atualizados da solicitação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._editar_solicitacao(
            request, uuid, self.dre_service.atualizar
        )

    def _editar_solicitacao(
        self,
        request: Request,
        uuid: str,
        atualizar: Callable[..., dict[str, Any]],
    ) -> Response:
        """Executa o fluxo comum de edição de uma solicitação.

        Args:
            request: Requisição com os dados atualizados e o parâmetro
                ``enviar``.
            uuid: UUID da solicitação a atualizar.
            atualizar: Método do serviço que atualiza a solicitação.

        Returns:
            Resposta com os dados atualizados da solicitação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
            Http404: Se a solicitação não existir ou não estiver visível.
            DRFValidationError: Se o serviço rejeitar os dados informados.
        """
        try:
            usuario = self._usuario_logado()
            if usuario is None:
                raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
            solicitacao = self.service.get_detalhes_solicitacao(usuario, uuid)
            if solicitacao is None:
                raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
            serializer = self.get_serializer(solicitacao, data=request.data)
            serializer.is_valid(raise_exception=True)
            enviar = request.query_params.get("enviar") == "true"
            serializer.instance = atualizar(
                solicitacao,
                serializer.validated_data,
                usuario,
                enviar=enviar,
            )
            return Response(serializer.data, status=status.HTTP_200_OK)
        except AnexoArquivoError as exc:
            raise DRFValidationError(
                {"title": exc.title, "detail": exc.detail}
            ) from exc
        except DjangoValidationError as exc:
            raise DRFValidationError(exc.message_dict) from exc

    @action(
        detail=False,
        methods=["put"],
        url_path=r"aprovar-solicitacao-pela-dre/(?P<uuid>[^/.]+)",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilDRE],
    )
    def aprovar_solicitacao_pela_dre(
        self, request: Request, uuid: str
    ) -> Response:
        """Aprova uma solicitação pela DRE e a envia para a GME/SME.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a aprovar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao_pela_dre(
            request, uuid, self.ue_service.aprovar
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"reprovar-solicitacao-pela-dre/(?P<uuid>[^/.]+)",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilDRE],
    )
    def reprovar_solicitacao_pela_dre(
        self, request: Request, uuid: str
    ) -> Response:
        """Reprova uma solicitação pela DRE.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a reprovar.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao_pela_dre(
            request, uuid, self.ue_service.reprovar
        )

    @action(
        detail=False,
        methods=["put"],
        url_path=r"solicitar-revisao-pela-dre/(?P<uuid>[^/.]+)",
        permission_classes=[PermissaoSolicitacoes, PermissaoPerfilDRE],
    )
    def dre_solicita_revisao(self, request: Request, uuid: str) -> Response:
        """Solicita revisão de uma solicitação pela DRE.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação a ser revisada.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
        """
        return self._analisar_solicitacao_pela_dre(
            request, uuid, self.ue_service.solicitar_revisao
        )

    def _analisar_solicitacao_pela_dre(
        self,
        request: Request,
        uuid: str,
        analisar: Callable[
            [dict[str, Any], dict[str, Any], Usuario], dict[str, Any]
        ],
    ) -> Response:
        """Executa o fluxo comum de análise de uma solicitação pela DRE.

        Args:
            request: Requisição com os dados da análise.
            uuid: UUID da solicitação analisada.
            analisar: Método do serviço que registra a análise.

        Returns:
            Resposta com os dados da análise e a mensagem de confirmação.

        Raises:
            NotAuthenticated: Se o usuário autenticado não for identificado.
            Http404: Se a solicitação não existir ou não estiver visível.
            DRFValidationError: Se os dados da análise forem inválidos.
        """
        usuario = self._usuario_logado()
        if usuario is None:
            raise NotAuthenticated(MSG_USUARIO_NAO_IDENTIFICADO)
        solicitacao = self.service.get_detalhes_solicitacao(usuario, uuid)
        if solicitacao is None:
            raise Http404(MSG_SOLICITACAO_NAO_ENCONTRADA)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resultado = analisar(solicitacao, serializer.validated_data, usuario)
        serializer.instance = resultado["analise"]
        return Response(
            {"dados": serializer.data, "detail": resultado["mensagem"]},
            status=status.HTTP_200_OK,
        )
