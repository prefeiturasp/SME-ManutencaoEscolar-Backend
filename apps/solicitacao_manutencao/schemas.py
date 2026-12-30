"""Schemas para a API de solicitações de manutenção."""

from typing import Any

from drf_spectacular.helpers import forced_singular_serializer
from drf_spectacular.utils import (
    OpenApiExample,
    OpenApiParameter,
    OpenApiResponse,
    PolymorphicProxySerializer,
    extend_schema,
    extend_schema_view,
    inline_serializer,
)
from rest_framework import serializers

from apps.solicitacao_manutencao.serializers.base_serializer import (
    HistoricoSituacaoSolicitacaoSerializer,
    SolicitacaoManutencaoCriarEditarSerializer,
    SolicitacaoManutencaoListSerializer,
)
from apps.solicitacao_manutencao.serializers.dre_serializer import (
    HistoricoAprovacaoSolicitacaoSerializer,
    HistoricoReprovacaoSolicitacaoSerializer,
    HistoricoRevisaoSolicitacaoSerializer,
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
    SolicitacaoManutencaoUeCriarEditarSerializer,
)

_TAG_SOLICITACAO = "Solicitação de manutenção"
_CREDENCIAIS_INVALIDAS = "Credenciais inválidas."
_ERRO_SERVIDOR = "Erro no servidor."
_DADOS_INVALIDOS = "Dados inválidos."
_SOLICITACAO_NAO_ENCONTRADA = "Solicitação não encontrada."
_SOMENTE_PERFIL_UE = "Acesso permitido somente para usuários do perfil UE."
_SOMENTE_PERFIL_DRE = "Acesso permitido somente para usuários do perfil DRE."
_SOMENTE_PERFIL_SME = (
    "Acesso permitido somente para usuários do perfil GME/SME."
)
_REPARO_PRIORITARIO = "Reparo prioritário."
_DISJUNTOR_DESARMADO = "Disjuntor desarmando constantemente."
_NAO_ENCONTRADA_OU_AGUARDANDO = (
    "Solicitação não encontrada ou não aguardando análise da DRE."
)

_SOLICITACOES_LISTAGEM_SERIALIZER = inline_serializer(
    name="SolicitacoesManutencaoListagemPaginada",
    fields={
        "count": serializers.IntegerField(),
        "next": serializers.URLField(allow_null=True),
        "previous": serializers.URLField(allow_null=True),
        "results": SolicitacaoManutencaoListSerializer(many=True),
    },
)
_SOLICITACOES_LISTAGEM_RESPONSE = forced_singular_serializer(
    _SOLICITACOES_LISTAGEM_SERIALIZER.__class__
)


class SolicitacaoManutencaoDetalheUeRespostaSerializer(
    SolicitacaoManutencaoDetalheUeSerializer
):
    """Documenta a resposta de detalhes com os campos opcionais da análise.

    Os campos da análise só são retornados para o perfil UE quando a
    solicitação está em ``necessidade_revisao_ue``; por isso não constam
    como obrigatórios no schema.
    """

    nome_usuario = serializers.CharField(required=False, allow_null=True)
    username = serializers.CharField(required=False, allow_null=True)
    observacoes_ultima_analise = serializers.CharField(
        required=False, allow_null=True
    )


_SOLICITACAO_DETALHE_RESPONSE = PolymorphicProxySerializer(
    component_name="SolicitacaoManutencaoDetalhe",
    serializers=[
        SolicitacaoManutencaoDetalheUeRespostaSerializer,
        SolicitacaoManutencaoDetalheSmeSerializer,
    ],
    resource_type_field_name=None,
)


_CHOICE_SERIALIZER = inline_serializer(
    name="SolicitacaoManutencaoChoice",
    fields={
        "value": serializers.CharField(),
        "label": serializers.CharField(),
    },
)

_SOLICITACAO_EDICAO_RESPOSTA_SERIALIZER = inline_serializer(
    name="SolicitacaoManutencaoEdicaoResposta",
    fields={
        "uuid": serializers.UUIDField(),
        "codigo": serializers.CharField(),
        "tipo_atendimento": serializers.CharField(),
        "informacoes_adicionais": serializers.CharField(),
        "unidade_educacional": serializers.UUIDField(),
        "situacao": serializers.CharField(),
        "data_envio": serializers.DateTimeField(allow_null=True),
        "fase": serializers.CharField(),
        "servicos": inline_serializer(
            name="ServicoManutencaoEdicaoResposta",
            many=True,
            fields={
                "uuid": serializers.UUIDField(),
                "servico": serializers.UUIDField(allow_null=True),
                "servico_especifico": serializers.CharField(),
                "local_reparo": serializers.CharField(),
                "descricao": serializers.CharField(),
                "arquivos": inline_serializer(
                    name="FotoLocalReparoEdicaoResposta",
                    many=True,
                    fields={
                        "uuid": serializers.UUIDField(),
                        "arquivo": serializers.URLField(),
                        "nome_original": serializers.CharField(),
                    },
                ),
            },
        ),
    },
)

_SOLICITACAO_EXEMPLO_ENTRADA: dict[str, Any] = {
    "tipo_atendimento": "urgente",
    "informacoes_adicionais": _REPARO_PRIORITARIO,
    "unidade_educacional": "2e7d7d7d-9b8b-4c92-9b3b-123456789abc",
    "servicos": [
        {
            "servico": "3f8e8e8e-0c9c-4da3-ac4c-23456789abcd",
            "servico_especifico": "Troca de disjuntor",
            "local_reparo": "Cozinha",
            "descricao": _DISJUNTOR_DESARMADO,
            "arquivos": [
                {"arquivo": "<arquivo enviado como multipart/form-data>"}
            ],
        }
    ],
}

_SOLICITACAO_EXEMPLO_SAIDA: dict[str, Any] = {
    "uuid": "4a9f9f9f-1d0d-4eb4-bd5d-3456789abcde",
    "codigo": "0000001",
    **_SOLICITACAO_EXEMPLO_ENTRADA,
    "situacao": "aguardando_analise_dre",
    "data_envio": "2026-10-20T14:32:00-03:00",
    "fase": "solicitacao",
    "servicos": [
        {
            **_SOLICITACAO_EXEMPLO_ENTRADA["servicos"][0],
            "arquivos": [
                {
                    "uuid": "5b0a0a0a-2e1e-4fc5-ae6e-456789abcdef",
                    "arquivo": (
                        "http://localhost:9000/arquivos/2026/10/20/reparo.jpg"
                    ),
                    "nome_original": "reparo.jpg",
                }
            ],
        }
    ],
}

_SOLICITACAO_EDICAO_EXEMPLO_SAIDA: dict[str, Any] = {
    "uuid": "4a9f9f9f-1d0d-4eb4-bd5d-3456789abcde",
    "codigo": "0000001",
    "tipo_atendimento": "urgente",
    "informacoes_adicionais": _REPARO_PRIORITARIO,
    "unidade_educacional": "2e7d7d7d-9b8b-4c92-9b3b-123456789abc",
    "situacao": "aguardando_analise_dre",
    "data_envio": "2026-10-20T14:30:00-03:00",
    "fase": "solicitacao",
    "servicos": [
        {
            "uuid": "3f8e8e8e-0c9c-4da3-ac4c-23456789abcd",
            "servico": "3f8e8e8e-0c9c-4da3-ac4c-23456789abcd",
            "servico_especifico": "",
            "local_reparo": "Cozinha",
            "descricao": _DISJUNTOR_DESARMADO,
            "arquivos": [
                {
                    "uuid": "5b0a0a0a-2e1e-4fc5-ae6e-456789abcdef",
                    "arquivo": (
                        "http://localhost:9000/arquivos/2026/10/20/reparo.jpg"
                    ),
                    "nome_original": "reparo.jpg",
                }
            ],
        }
    ],
}

_SOLICITACAO_DETALHE_EXEMPLO: dict[str, Any] = {
    "uuid": "4a9f9f9f-1d0d-4eb4-bd5d-3456789abcde",
    "codigo": "0000001",
    "tipo_atendimento": "urgente",
    "informacoes_adicionais": _REPARO_PRIORITARIO,
    "unidade_educacional": {
        "id": 1,
        "uuid": "2e7d7d7d-9b8b-4c92-9b3b-123456789abc",
        "codigo_eol": "1234567",
        "nome": "Antônia Barros Figueiroa",
        "diretoria_regional": {"id": 1, "nome_curto": "Freguesia/Brasilândia"},
        "tipo_escola": {
            "uuid": "6c1b1b1b-4f4f-4a1a-8c8c-567890abcdef",
            "sigla": "EMEF",
        },
        "subprefeitura": {
            "uuid": "7d2c2c2c-5a5a-4b2b-9d9d-67890abcdef1",
            "nome": "Freguesia/Brasilândia",
        },
        "lote": {
            "uuid": "8e3d3d3d-6b6b-4c3c-aeae-7890abcdef12",
            "nome": "002",
        },
        "status": True,
        "dados": {
            "email": "escola@educacao.sp.gov.br",
            "telefone": "",
            "logradouro": "Avenida João Pedroso Guimarães",
            "numero": "5214",
            "bairro": "Bela Vista",
            "cep": "09652320",
            "municipio": "São Paulo",
            "uf": "SP",
        },
        "responsaveis": [],
    },
    "diretoria_regional": None,
    "servidor_responsavel_ue": None,
    "situacao": "aguardando_analise_dre",
    "solicitante": "UE",
    "data_envio": "2026-10-20T14:31:00-03:00",
    "fase": "solicitacao",
    "servicos": [
        {
            "servico_uuid": "3f8e8e8e-0c9c-4da3-ac4c-23456789abcd",
            "nome_servico": "Elétrica",
            "servico_especifico": "",
            "local_reparo": "Cozinha",
            "descricao": _DISJUNTOR_DESARMADO,
            "arquivos": [
                {
                    "uuid": "5b0a0a0a-2e1e-4fc5-ae6e-456789abcdef",
                    "arquivo": "http://localhost:9000/arquivos/reparo.jpg",
                }
            ],
        }
    ],
    "criado_por_nome": "João Souza",
    "criado_por_username": "7654321",
    "criado_por_perfil": "UE",
    "atualizado_por_nome": "João Souza",
    "atualizado_por_username": "7654321",
    "criado_em": "2026-10-20T14:30:00-03:00",
    "atualizado_em": "2026-10-20T14:31:00-03:00",
}

_SOLICITACAO_DETALHE_UE_EXEMPLO: dict[str, Any] = {
    **_SOLICITACAO_DETALHE_EXEMPLO,
    "unidade_educacional": {
        campo: valor
        for campo, valor in _SOLICITACAO_DETALHE_EXEMPLO[
            "unidade_educacional"
        ].items()
        if campo not in ("id", "status", "responsaveis")
    },
}

_SOLICITACAO_DETALHE_REVISAO_UE_EXEMPLO: dict[str, Any] = {
    **_SOLICITACAO_DETALHE_UE_EXEMPLO,
    "situacao": "necessidade_revisao_ue",
    "nome_usuario": "Maria da Silva",
    "username": "1234567",
    "observacoes_ultima_analise": "Informe o local exato do reparo.",
}

_ANALISE_DRE_EXEMPLO_ENTRADA: dict[str, Any] = {
    "situacao": "aprovada_dre",
    "observacoes": "Serviço necessário.",
}

_ANALISE_DRE_EXEMPLO_SAIDA: dict[str, Any] = {
    "dados": {
        "uuid": "9f4e4e4e-7c7c-4d4d-bfbf-890abcdef123",
        "usuario": 1,
        **_ANALISE_DRE_EXEMPLO_ENTRADA,
        "data_alteracao": None,
    },
    "detail": "A solicitação nº 123 foi aprovada e enviada para a GME/SME.",
}

_ANALISE_DRE_RESPOSTA_SERIALIZER = inline_serializer(
    name="SituacaoSolicitacaoResposta",
    fields={
        "dados": HistoricoAprovacaoSolicitacaoSerializer(),
        "detail": serializers.CharField(),
    },
)

_REPROVACAO_DRE_EXEMPLO_ENTRADA: dict[str, Any] = {
    "situacao": "reprovada_dre",
    "observacoes": "Serviço não procede.",
    "data_alteracao": "2026-10-20T14:32:00-03:00",
}

_REPROVACAO_DRE_EXEMPLO_SAIDA: dict[str, Any] = {
    "dados": {
        "uuid": "9f4e4e4e-7c7c-4d4d-bfbf-890abcdef123",
        "usuario": 1,
        **_REPROVACAO_DRE_EXEMPLO_ENTRADA,
        "data_alteracao": None,
    },
    "detail": "A solicitação nº 123 foi reprovada.",
}

_REPROVACAO_DRE_RESPOSTA_SERIALIZER = inline_serializer(
    name="HistoricoReprovacaoSolicitacaoResposta",
    fields={
        "dados": HistoricoReprovacaoSolicitacaoSerializer(),
        "detail": serializers.CharField(),
    },
)

_REVISAO_DRE_EXEMPLO_ENTRADA: dict[str, Any] = {
    "situacao": "necessidade_revisao_ue",
    "observacoes": "Detalhar melhor o local do reparo.",
}

_REVISAO_DRE_EXEMPLO_SAIDA: dict[str, Any] = {
    "dados": {
        "uuid": "9f4e4e4e-7c7c-4d4d-bfbf-890abcdef123",
        "usuario": 1,
        **_REVISAO_DRE_EXEMPLO_ENTRADA,
        "data_alteracao": None,
    },
    "detail": "A solicitação nº 123 foi enviada para revisão da UE.",
}

_REVISAO_DRE_RESPOSTA_SERIALIZER = inline_serializer(
    name="HistoricoRevisaoSolicitacaoResposta",
    fields={
        "dados": HistoricoRevisaoSolicitacaoSerializer(),
        "detail": serializers.CharField(),
    },
)

_APROVACAO_GME_SME_EXEMPLO_ENTRADA: dict[str, Any] = {
    "situacao": "aprovada_gme_sme",
    "observacoes": "Aprovada para vistoria.",
}

_APROVACAO_GME_SME_EXEMPLO_SAIDA: dict[str, Any] = {
    "dados": {
        "uuid": "9f4e4e4e-7c7c-4d4d-bfbf-890abcdef123",
        "usuario": 1,
        **_APROVACAO_GME_SME_EXEMPLO_ENTRADA,
        "data_alteracao": None,
    },
    "detail": "A solicitação nº 123 foi aprovada e enviada para a vistoria.",
}

_APROVACAO_GME_SME_RESPOSTA_SERIALIZER = inline_serializer(
    name="HistoricoAprovacaoGmeSmeResposta",
    fields={
        "dados": HistoricoAprovacaoGmeSmeSerializer(),
        "detail": serializers.CharField(),
    },
)

_REPROVACAO_GME_SME_EXEMPLO_ENTRADA: dict[str, Any] = {
    "situacao": "reprovada_gme_sme",
    "observacoes": "Serviço não procede.",
}

_REPROVACAO_GME_SME_EXEMPLO_SAIDA: dict[str, Any] = {
    "dados": {
        "uuid": "9f4e4e4e-7c7c-4d4d-bfbf-890abcdef123",
        "usuario": 1,
        **_REPROVACAO_GME_SME_EXEMPLO_ENTRADA,
        "data_alteracao": None,
    },
    "detail": "A solicitação nº 123 foi reprovada.",
}

_REPROVACAO_GME_SME_RESPOSTA_SERIALIZER = inline_serializer(
    name="HistoricoReprovacaoGmeSmeResposta",
    fields={
        "dados": HistoricoReprovacaoGmeSmeSerializer(),
        "detail": serializers.CharField(),
    },
)

_REVISAO_GME_SME_EXEMPLO_ENTRADA: dict[str, Any] = {
    "situacao": "necessidade_revisao_dre",
    "observacoes": "Complementar as informações da solicitação.",
}
_REVISAO_GME_SME_EXEMPLO_SAIDA: dict[str, Any] = {
    "dados": {
        "uuid": "00000000-0000-0000-0000-000000000001",
        "usuario": 123,
        **_REVISAO_GME_SME_EXEMPLO_ENTRADA,
        "data_alteracao": None,
    },
    "detail": "Solicitação de manutenção cód: 123 foi enviada para revisão.",
}
_REVISAO_GME_SME_RESPOSTA_SERIALIZER = inline_serializer(
    name="HistoricoRevisaoGmeSmeResposta",
    fields={
        "dados": HistoricoRevisaoGmeSmeSerializer(),
        "detail": serializers.CharField(),
    },
)

SOLICITACAO_MANUTENCAO_SCHEMA = extend_schema_view(
    list=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Lista as solicitações de manutenção",
        description=(
            "Retorna a lista paginada de solicitações de manutenção "
            "visíveis ao usuário autenticado. A DRE consulta somente as "
            "solicitações com situação `aguardando_analise_dre` das unidades "
            "da sua diretoria regional; a GME/SME consulta as solicitações "
            "de todas as unidades a partir da situação "
            "`aguardando_analise_gme_sme`; a UE consulta as solicitações "
            "vinculadas ao seu RF."
        ),
        operation_id="listarSolicitacoesManutencao",
        parameters=[
            OpenApiParameter(name="codigo", type=str),
            OpenApiParameter(name="tipo_atendimento", type=str),
            OpenApiParameter(
                name="data_envio_after",
                type=str,
                description="Data inicial do intervalo de envio (YYYY-MM-DD).",
            ),
            OpenApiParameter(
                name="data_envio_before",
                type=str,
                description="Data final do intervalo de envio (YYYY-MM-DD).",
            ),
            OpenApiParameter(name="fase", type=str),
            OpenApiParameter(name="situacao", type=str),
            OpenApiParameter(
                name="servico",
                type=str,
                description=(
                    "Filtra pelos UUIDs dos serviços de manutenção, "
                    "separados por vírgula."
                ),
            ),
            OpenApiParameter(
                name="solicitante",
                type=str,
                description=(
                    "Filtra pelo perfil solicitante, utilizando os valores "
                    "`ue` ou `dre`, separados por vírgula."
                ),
            ),
            OpenApiParameter(
                name="unidade_educacional",
                type=str,
                description=(
                    "Filtra pelos UUIDs das unidades educacionais, "
                    "separados por vírgula."
                ),
            ),
        ],
        responses={
            200: _SOLICITACOES_LISTAGEM_RESPONSE,
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(
                description="Perfil sem acesso às solicitações."
            ),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
    ),
    retrieve=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Busca uma solicitação de manutenção",
        description=(
            "Retorna os dados de uma solicitação pelo UUID. A visibilidade "
            "segue as mesmas regras da listagem para cada perfil. Para o "
            "perfil UE, quando a situação for `necessidade_revisao_ue`, "
            "inclui os dados da análise mais recente: `nome_usuario`, "
            "`username` e `observacoes_ultima_analise`. Nos demais casos, "
            "esses campos "
            "não são retornados. Para o perfil DRE, inclui "
            "`observacoes_ultima_analise` quando houver análise. Para o "
            "perfil UE, `unidade_educacional` "
            "não inclui `id`, `status` e `responsaveis`."
        ),
        operation_id="buscarSolicitacaoManutencao",
        responses={
            200: _SOLICITACAO_DETALHE_RESPONSE,
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Detalhes da solicitação para DRE e SME",
                response_only=True,
                status_codes=["200"],
                value=_SOLICITACAO_DETALHE_EXEMPLO,
            ),
            OpenApiExample(
                name="Detalhes da solicitação para UE",
                response_only=True,
                status_codes=["200"],
                value=_SOLICITACAO_DETALHE_UE_EXEMPLO,
            ),
            OpenApiExample(
                name="Detalhes da solicitação em revisão pela UE",
                response_only=True,
                status_codes=["200"],
                value=_SOLICITACAO_DETALHE_REVISAO_UE_EXEMPLO,
            ),
        ],
    ),
    historico=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Lista o histórico de situações da solicitação",
        description=(
            "Retorna os registros de situação da solicitação, do mais "
            "recente ao mais antigo, com a fase, a data e hora, o usuário "
            "(nome e registro funcional) e o texto gravado na devolução."
        ),
        operation_id="listarHistoricoSituacoesSolicitacaoManutencao",
        responses={
            200: HistoricoSituacaoSolicitacaoSerializer(many=True),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
    ),
    situacoes=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Lista as situações das solicitações de manutenção",
        operation_id="listarSituacoesSolicitacaoManutencao",
        responses={
            200: _CHOICE_SERIALIZER.__class__(many=True),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
    ),
    fases=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Lista as fases das solicitações de manutenção",
        operation_id="listarFasesSolicitacaoManutencao",
        responses={
            200: _CHOICE_SERIALIZER.__class__(many=True),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
    ),
    tipos_atendimento=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Lista os tipos de atendimento",
        operation_id="listarTiposAtendimentoSolicitacaoManutencao",
        responses={
            200: _CHOICE_SERIALIZER.__class__(many=True),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
    ),
)

SOLICITACAO_MANUTENCAO_UE_SCHEMA = extend_schema_view(
    criar_solicitacao_ue=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Cria uma solicitação de manutenção",
        description=(
            "Cadastra uma solicitação com ao menos um serviço de "
            "manutenção. Quando `enviar=true`, a solicitação é enviada "
            "para análise da DRE; caso contrário, permanece como não enviada."
        ),
        operation_id="criarSolicitacaoManutencao",
        parameters=[
            OpenApiParameter(
                name="enviar",
                type=bool,
                location=OpenApiParameter.QUERY,
                required=False,
                description=(
                    "Indica se a solicitação deve ser enviada para análise "
                    "da DRE. O valor padrão é `false`."
                ),
            )
        ],
        request=SolicitacaoManutencaoUeCriarEditarSerializer,
        responses={
            201: SolicitacaoManutencaoCriarEditarSerializer,
            400: OpenApiResponse(description=_DADOS_INVALIDOS),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_UE),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Exemplo de criação de solicitação",
                request_only=True,
                value=_SOLICITACAO_EXEMPLO_ENTRADA,
            ),
            OpenApiExample(
                name="Solicitação criada e enviada para a DRE",
                response_only=True,
                status_codes=["201"],
                value=_SOLICITACAO_EXEMPLO_SAIDA,
            ),
        ],
    ),
    editar_solicitacao_ue=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Edita uma solicitação de manutenção",
        description=(
            "Atualiza integralmente uma solicitação e sincroniza seus "
            "serviços e anexos. Informe o UUID de cada serviço e anexo "
            "existente que deve ser mantido ou atualizado; itens sem UUID "
            "serão criados e itens omitidos serão removidos."
        ),
        operation_id="editarSolicitacaoManutencao",
        parameters=[
            OpenApiParameter(
                name="enviar",
                type=bool,
                location=OpenApiParameter.QUERY,
                required=False,
                description=(
                    "Indica se a solicitação deve ser enviada para análise "
                    "da DRE. O valor padrão é `false`."
                ),
            )
        ],
        request=SolicitacaoManutencaoUeCriarEditarSerializer,
        responses={
            200: _SOLICITACAO_EDICAO_RESPOSTA_SERIALIZER,
            400: OpenApiResponse(description=_DADOS_INVALIDOS),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_UE),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Exemplo de edição de solicitação pela UE",
                request_only=True,
                value={
                    **_SOLICITACAO_EXEMPLO_ENTRADA,
                    "devolutiva": "Informações complementadas pela UE.",
                },
            ),
            OpenApiExample(
                name="Solicitação editada",
                response_only=True,
                status_codes=["200"],
                value=_SOLICITACAO_EDICAO_EXEMPLO_SAIDA,
            ),
        ],
    ),
    deletar_solicitacao_ue=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Exclui uma solicitação de manutenção",
        description=(
            "Realiza a exclusão lógica de uma solicitação visível à UE."
        ),
        responses={
            204: OpenApiResponse(description="Solicitação excluída."),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_UE),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
        },
    ),
)

SOLICITACAO_MANUTENCAO_DRE_SCHEMA = extend_schema_view(
    criar_solicitacao_dre=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Cria uma solicitação de manutenção pela DRE",
        description=(
            "Cadastra, pelo perfil DRE, uma solicitação com ao menos um "
            "serviço de manutenção, vinculada à diretoria regional do "
            "usuário. O `diretoria_regional` deve conter o código da DRE "
            "do usuário. A `unidade_educacional` é opcional: sem ela, a "
            "solicitação é da própria DRE. Quando `enviar=true`, a "
            "solicitação é enviada para análise da GME/SME "
            "(`aguardando_analise_gme_sme`); caso contrário, permanece como "
            "não enviada (`nao_enviado_gme_sme`)."
        ),
        operation_id="criarSolicitacaoManutencaoDre",
        parameters=[
            OpenApiParameter(
                name="enviar",
                type=bool,
                location=OpenApiParameter.QUERY,
                required=False,
                description=(
                    "Indica se a solicitação deve ser enviada para análise "
                    "da GME/SME. O valor padrão é `false`."
                ),
            )
        ],
        request=SolicitacaoManutencaoDreCriarSerializer,
        responses={
            201: SolicitacaoManutencaoDreCriarSerializer,
            400: OpenApiResponse(description=_DADOS_INVALIDOS),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_DRE),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Exemplo de criação de solicitação pela DRE",
                request_only=True,
                value={
                    **_SOLICITACAO_EXEMPLO_ENTRADA,
                    "diretoria_regional": "108100",
                },
            ),
        ],
    ),
    deletar_solicitacao_dre=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Exclui uma solicitação de manutenção (DRE)",
        description=(
            "Realiza a exclusão lógica de uma solicitação visível à DRE. "
            'Só é permitida quando a situação é "Não enviada para a '
            'GME/SME" e não há registro de envio para a GME/SME. Os '
            "serviços, as fotos e os arquivos associados também são "
            "removidos."
        ),
        responses={
            204: OpenApiResponse(description="Solicitação excluída."),
            400: OpenApiResponse(
                description=(
                    "Situação ou registro de envio não permitem a exclusão."
                )
            ),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_DRE),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
        },
    ),
    editar_solicitacao_dre=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Edita uma solicitação de manutenção pela DRE",
        description=(
            "Atualiza integralmente, pelo perfil DRE, uma solicitação criada "
            "pelo próprio usuário com situação `nao_enviado_gme_sme` ou "
            "`necessidade_revisao_dre`, e sincroniza seus serviços e anexos. "
            "Informe o UUID de cada serviço e anexo existente que deve ser "
            "mantido ou atualizado; itens sem UUID serão criados e itens "
            "omitidos serão removidos. Quando `enviar=true`, a solicitação é "
            "enviada para análise da GME/SME (`aguardando_analise_gme_sme`) "
            "e o envio é registrado no histórico de análises; caso "
            "contrário, permanece como não enviada (`nao_enviado_gme_sme`)."
        ),
        operation_id="editarSolicitacaoManutencaoDre",
        parameters=[
            OpenApiParameter(
                name="enviar",
                type=bool,
                location=OpenApiParameter.QUERY,
                required=False,
                description=(
                    "Indica se a solicitação deve ser enviada para análise "
                    "da GME/SME. O valor padrão é `false`."
                ),
            )
        ],
        request=SolicitacaoManutencaoDreCriarSerializer,
        examples=[
            OpenApiExample(
                name="Exemplo de edição de solicitação pela DRE",
                request_only=True,
                value={
                    **_SOLICITACAO_EXEMPLO_ENTRADA,
                    "diretoria_regional": "108100",
                    "devolutiva": "Ajustes realizados conforme solicitado.",
                },
            ),
        ],
        responses={
            200: SolicitacaoManutencaoDreCriarSerializer,
            400: OpenApiResponse(description=_DADOS_INVALIDOS),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(
                description=(
                    f"{_SOMENTE_PERFIL_DRE} Também retornado quando o "
                    "usuário não é o criador da solicitação."
                )
            ),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
    ),
    aprovar_solicitacao_pela_dre=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Aprova uma solicitação pela DRE",
        description=(
            "Registra a aprovação do perfil DRE para uma solicitação com "
            "situação `aguardando_analise_dre` da sua diretoria regional e "
            "a envia para análise da GME/SME (`aguardando_analise_gme_sme`). "
            "A `situacao` informada deve ser `aprovada_dre`. Retorna os dados "
            "da análise registrada em `dados` e a confirmação para o usuário "
            "em `detail`."
        ),
        operation_id="aprovarSolicitacaoManutencaoPelaDre",
        request=HistoricoAprovacaoSolicitacaoSerializer,
        responses={
            200: _ANALISE_DRE_RESPOSTA_SERIALIZER,
            400: OpenApiResponse(
                description=(
                    f"{_DADOS_INVALIDOS} Também retornado quando a decisão "
                    "não é de aprovação."
                )
            ),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_DRE),
            404: OpenApiResponse(description=(_NAO_ENCONTRADA_OU_AGUARDANDO)),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Análise da DRE",
                request_only=True,
                value=_ANALISE_DRE_EXEMPLO_ENTRADA,
            ),
            OpenApiExample(
                name="Análise registrada",
                response_only=True,
                status_codes=["200"],
                value=_ANALISE_DRE_EXEMPLO_SAIDA,
            ),
        ],
    ),
    reprovar_solicitacao_pela_dre=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Reprova uma solicitação pela DRE",
        description=(
            "Registra a reprovação do perfil DRE para uma solicitação com "
            "situação `aguardando_analise_dre` da sua diretoria regional, "
            "alterando sua situação para `reprovada_dre`. A `situacao` "
            "informada deve ser `reprovada_dre`. Retorna os dados da análise "
            "registrada em `dados` e a confirmação para o usuário em `detail`."
        ),
        operation_id="reprovarSolicitacaoManutencaoPelaDre",
        request=HistoricoReprovacaoSolicitacaoSerializer,
        responses={
            200: _REPROVACAO_DRE_RESPOSTA_SERIALIZER,
            400: OpenApiResponse(
                description=(
                    f"{_DADOS_INVALIDOS} Também retornado quando a decisão "
                    "não é de reprovação."
                )
            ),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_DRE),
            404: OpenApiResponse(description=_NAO_ENCONTRADA_OU_AGUARDANDO),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Reprovação da DRE",
                request_only=True,
                value=_REPROVACAO_DRE_EXEMPLO_ENTRADA,
            ),
            OpenApiExample(
                name="Reprovação registrada",
                response_only=True,
                status_codes=["200"],
                value=_REPROVACAO_DRE_EXEMPLO_SAIDA,
            ),
        ],
    ),
    solicitar_revisao_pela_dre=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Solicita revisão de uma solicitação pela DRE",
        description=(
            "Registra a solicitação de revisão do perfil DRE para uma "
            "solicitação com situação `aguardando_analise_dre` da sua "
            "diretoria regional, alterando sua situação para "
            "`necessidade_revisao_ue`. A `situacao` informada deve ser "
            "`necessidade_revisao_ue`. Retorna os dados da análise "
            "registrada em `dados` e a confirmação para o usuário em `detail`."
        ),
        operation_id="solicitarRevisaoSolicitacaoManutencaoPelaDre",
        request=HistoricoRevisaoSolicitacaoSerializer,
        responses={
            200: _REVISAO_DRE_RESPOSTA_SERIALIZER,
            400: OpenApiResponse(
                description=(
                    f"{_DADOS_INVALIDOS} Também retornado quando a decisão "
                    "não é de necessidade de revisão."
                )
            ),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_DRE),
            404: OpenApiResponse(description=_NAO_ENCONTRADA_OU_AGUARDANDO),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Revisão solicitada pela DRE",
                request_only=True,
                value=_REVISAO_DRE_EXEMPLO_ENTRADA,
            ),
            OpenApiExample(
                name="Revisão registrada",
                response_only=True,
                status_codes=["200"],
                value=_REVISAO_DRE_EXEMPLO_SAIDA,
            ),
        ],
    ),
)

SOLICITACAO_MANUTENCAO_SME_SCHEMA = extend_schema_view(
    solicitar_revisao_pela_sme=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Solicita revisão de uma solicitação pela GME/SME",
        description=(
            "Registra a solicitação de revisão para uma solicitação com "
            "situação `aguardando_analise_gme_sme`, alterando sua situação "
            "para `necessidade_revisao_dre`. A `situacao` informada deve ser "
            "`necessidade_revisao_dre`. Retorna os dados da análise em "
            "`dados` e a confirmação em `detail`."
        ),
        operation_id="solicitarRevisaoSolicitacaoManutencaoPelaSme",
        request=HistoricoRevisaoGmeSmeSerializer,
        responses={
            200: _REVISAO_GME_SME_RESPOSTA_SERIALIZER,
            400: OpenApiResponse(description=_DADOS_INVALIDOS),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_SME),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Revisão solicitada pela GME/SME",
                request_only=True,
                value=_REVISAO_GME_SME_EXEMPLO_ENTRADA,
            ),
            OpenApiExample(
                name="Revisão registrada",
                response_only=True,
                status_codes=["200"],
                value=_REVISAO_GME_SME_EXEMPLO_SAIDA,
            ),
        ],
    ),
    aprovar_solicitacao_pela_sme=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Aprova uma solicitação pela GME/SME",
        description=(
            "Registra a aprovação do perfil GME/SME para uma solicitação com "
            "situação `aguardando_analise_gme_sme` e a envia para a fase de "
            "vistoria (`vistoria`), com situação `aguardando_vistoria`. A "
            "`situacao` informada deve ser `aprovada_gme_sme`. Retorna os "
            "dados da análise registrada em `dados` e a confirmação para o "
            "usuário em `detail`."
        ),
        operation_id="aprovarSolicitacaoManutencaoPelaSme",
        request=HistoricoAprovacaoGmeSmeSerializer,
        responses={
            200: _APROVACAO_GME_SME_RESPOSTA_SERIALIZER,
            400: OpenApiResponse(
                description=(
                    f"{_DADOS_INVALIDOS} Também retornado quando a decisão "
                    "não é de aprovação ou quando a solicitação não está "
                    "aguardando análise da GME/SME."
                )
            ),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_SME),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Aprovação da GME/SME",
                request_only=True,
                value=_APROVACAO_GME_SME_EXEMPLO_ENTRADA,
            ),
            OpenApiExample(
                name="Aprovação registrada",
                response_only=True,
                status_codes=["200"],
                value=_APROVACAO_GME_SME_EXEMPLO_SAIDA,
            ),
        ],
    ),
    reprovar_solicitacao_pela_sme=extend_schema(
        tags=[_TAG_SOLICITACAO],
        summary="Reprova uma solicitação pela GME/SME",
        description=(
            "Registra a reprovação do perfil GME/SME para uma solicitação "
            "com situação `aguardando_analise_gme_sme`, que passa para a "
            "situação `reprovada_gme_sme`. A `situacao` informada deve ser "
            "`reprovada_gme_sme`. Retorna os dados da análise registrada em "
            "`dados` e a confirmação para o usuário em `detail`."
        ),
        operation_id="reprovarSolicitacaoManutencaoPelaSme",
        request=HistoricoReprovacaoGmeSmeSerializer,
        responses={
            200: _REPROVACAO_GME_SME_RESPOSTA_SERIALIZER,
            400: OpenApiResponse(
                description=(
                    f"{_DADOS_INVALIDOS} Também retornado quando a decisão "
                    "não é de reprovação ou quando a solicitação não está "
                    "aguardando análise da GME/SME."
                )
            ),
            401: OpenApiResponse(description=_CREDENCIAIS_INVALIDAS),
            403: OpenApiResponse(description=_SOMENTE_PERFIL_SME),
            404: OpenApiResponse(description=_SOLICITACAO_NAO_ENCONTRADA),
            500: OpenApiResponse(description=_ERRO_SERVIDOR),
        },
        examples=[
            OpenApiExample(
                name="Reprovação da GME/SME",
                request_only=True,
                value=_REPROVACAO_GME_SME_EXEMPLO_ENTRADA,
            ),
            OpenApiExample(
                name="Reprovação registrada",
                response_only=True,
                status_codes=["200"],
                value=_REPROVACAO_GME_SME_EXEMPLO_SAIDA,
            ),
        ],
    ),
)
