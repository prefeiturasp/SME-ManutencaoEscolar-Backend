"""Serializers do domínio de solicitações de manutenção."""

from typing import Any, cast

from rest_framework import serializers

from apps.escola.models import ResponsavelUnidade
from apps.escola.models.diretoria_regional import DiretoriaRegional
from apps.escola.models.unidade_educacional import Unidadeeducacional
from apps.escola.serializers.diretoria_regional_serializers import (
    DiretoriaRegionalComDadosSerializer,
)
from apps.escola.serializers.unidade_educacional_serializers import (
    UnidadeEducacionalResumoSerializer,
    UnidadeEducacionalSerializer,
)
from apps.servico.models import Servico
from apps.solicitacao_manutencao.constants import (
    MSG_DECISAO_DRE_DEVE_SER_APROVADA,
    MSG_DECISAO_DRE_DEVE_SER_REPROVADA,
    MSG_DECISAO_DRE_DEVE_SER_REVISAO,
    MSG_DECISAO_GME_SME_DEVE_SER_APROVADA,
    MSG_DECISAO_GME_SME_DEVE_SER_REPROVADA,
    MSG_SERVIDOR_RESPONSAVEL_UE_OBRIGATORIO,
    MSG_SERVIDOR_RESPONSAVEL_UE_SEM_UNIDADE,
    PerfisSolicitacao,
    SituacaoSolicitacao,
)
from apps.solicitacao_manutencao.models import (
    FotoLocalReparo,
    HistoricoAnaliseSolicitacao,
    ServicoManutencao,
    SolicitacaoManutencao,
)


class FotoLocalReparoSerializer(serializers.ModelSerializer):
    """Serializa o cadastro de documentos de funções profissionais."""

    uuid: serializers.UUIDField = serializers.UUIDField(required=False)
    arquivo: serializers.FileField = serializers.FileField(required=False)

    class Meta:
        """Configura os campos da foto do reparo."""

        model = FotoLocalReparo
        fields = (
            "uuid",
            "nome_original",
            "arquivo",
            "tipo",
            "tipo_mime",
            "tamanho_bytes",
        )
        read_only_fields = (
            "nome_original",
            "tipo",
            "tipo_mime",
            "tamanho_bytes",
        )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Exige arquivo apenas quando não há documento existente.

        Args:
            attrs: Dados do documento a serem validados.

        Returns:
            Dados validados do documento.
        """
        if not attrs.get("uuid") and not attrs.get("arquivo"):
            raise serializers.ValidationError(
                {"arquivo": self.fields["arquivo"].error_messages["required"]}
            )
        return attrs


class ServicoManutencaoSerializer(serializers.ModelSerializer):
    """Valida um serviço durante a criação e atualização de uma solicitação."""

    servico = serializers.SlugRelatedField(
        slug_field="uuid",
        queryset=Servico.objects.all(),
        required=False,
        allow_null=True,
        allow_empty=True,
    )
    servico_especifico = serializers.CharField(
        required=False,
        allow_blank=True,
    )
    uuid = serializers.UUIDField(required=False)
    arquivos = FotoLocalReparoSerializer(
        many=True,
        required=True,
        allow_empty=False,
    )

    class Meta:
        """Configura os campos de criação do serviço."""

        model = ServicoManutencao
        fields = (
            "uuid",
            "servico",
            "servico_especifico",
            "local_reparo",
            "descricao",
            "arquivos",
        )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Impede informar serviço catalogado e específico juntos.

        Args:
            attrs: Dados do serviço de manutenção.

        Returns:
            Dados validados do serviço de manutenção.

        Raises:
            serializers.ValidationError: Se as duas formas de serviço forem
                informadas simultaneamente.
        """
        if attrs.get("servico") == "":
            attrs["servico"] = None
        if attrs.get("servico") and attrs.get("servico_especifico"):
            raise serializers.ValidationError(
                {
                    "servico_especifico": (
                        "Não informe um serviço específico quando um serviço "
                        "catalogado for selecionado."
                    )
                }
            )
        return attrs


class SolicitacaoManutencaoListSerializer(serializers.ModelSerializer):
    """Serializa uma solicitação de manutenção para listagem."""

    solicitante = serializers.SerializerMethodField()

    def get_solicitante(self, obj: dict[str, Any]) -> str:
        """Retorna o rótulo do perfil que abriu a solicitação."""
        return PerfisSolicitacao(obj["solicitante"]).label

    class Meta:
        """Configura os campos exibidos na listagem de solicitações."""

        model = SolicitacaoManutencao
        fields = (
            "uuid",
            "codigo",
            "tipo_atendimento",
            "solicitante",
            "situacao",
            "data_envio",
            "fase",
        )


class SolicitacaoManutencaoCriarEditarSerializer(serializers.ModelSerializer):
    """Valida e serializa a criação e atualização de uma solicitação."""

    unidade_educacional = serializers.SlugRelatedField(
        slug_field="uuid",
        queryset=Unidadeeducacional.objects.all(),
        required=False,
    )
    servicos = ServicoManutencaoSerializer(many=True)

    class Meta:
        """Configura os campos de entrada da solicitação."""

        model = SolicitacaoManutencao
        fields: tuple[str, ...] = (
            "uuid",
            "codigo",
            "tipo_atendimento",
            "informacoes_adicionais",
            "unidade_educacional",
            "situacao",
            "data_envio",
            "fase",
            "servicos",
        )
        read_only_fields = ("uuid", "situacao", "data_envio", "fase", "codigo")

    def validate_servicos(
        self, value: list[dict[str, object]]
    ) -> list[dict[str, object]]:
        """Exige ao menos um serviço na solicitação."""
        if not value:
            raise serializers.ValidationError(
                "Informe ao menos um serviço de manutenção."
            )
        return value


class SolicitacaoManutencaoDreCriarSerializer(
    SolicitacaoManutencaoCriarEditarSerializer
):
    """Valida e serializa a criação e edição de solicitação pela DRE."""

    diretoria_regional = serializers.SlugRelatedField(
        slug_field="codigo",
        queryset=DiretoriaRegional.objects.all(),
        required=False,
        allow_null=True,
    )
    servidor_responsavel_ue = serializers.SlugRelatedField(
        slug_field="uuid",
        queryset=ResponsavelUnidade.objects.all(),
        required=False,
        allow_null=True,
    )

    class Meta(SolicitacaoManutencaoCriarEditarSerializer.Meta):
        """Inclui os campos exclusivos da DRE nos campos de entrada."""

        fields = (
            *SolicitacaoManutencaoCriarEditarSerializer.Meta.fields,
            "diretoria_regional",
            "servidor_responsavel_ue",
        )

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        """Valida o servidor responsável conforme a unidade informada.

        O servidor responsável é obrigatório quando a unidade educacional é
        informada e deve ser nulo quando ela não é informada.

        Args:
            attrs: Dados validados da solicitação.

        Returns:
            Os dados validados da solicitação.

        Raises:
            serializers.ValidationError: Quando a unidade educacional é
                informada sem o servidor responsável da UE, ou quando o
                servidor é informado sem a unidade educacional.
        """
        possui_unidade = bool(attrs.get("unidade_educacional"))
        possui_servidor = bool(attrs.get("servidor_responsavel_ue"))
        if possui_unidade and not possui_servidor:
            raise serializers.ValidationError(
                {
                    "servidor_responsavel_ue": [
                        MSG_SERVIDOR_RESPONSAVEL_UE_OBRIGATORIO
                    ]
                }
            )
        if possui_servidor and not possui_unidade:
            raise serializers.ValidationError(
                {
                    "servidor_responsavel_ue": [
                        MSG_SERVIDOR_RESPONSAVEL_UE_SEM_UNIDADE
                    ]
                }
            )
        return attrs


class HistoricoSituacaoSolicitacaoSerializer(serializers.Serializer):
    """Serializa um registro do histórico de situações da solicitação."""

    uuid = serializers.UUIDField(read_only=True)
    situacao = serializers.CharField(read_only=True)
    fase = serializers.CharField(read_only=True)
    data_hora = serializers.DateTimeField(read_only=True)
    nome = serializers.CharField(read_only=True, allow_null=True)
    registro_funcional = serializers.CharField(read_only=True, allow_null=True)
    observacoes = serializers.CharField(read_only=True, allow_blank=True)


class HistoricoAnaliseSolicitacaoSerializer(serializers.ModelSerializer):
    """Valida e serializa a análise de uma solicitação pelo perfil DRE."""

    usuario = serializers.IntegerField(read_only=True)
    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.APROVADA_DRE.value,
                SituacaoSolicitacao.APROVADA_DRE.label,
            )
        ],
        error_messages={"invalid_choice": MSG_DECISAO_DRE_DEVE_SER_APROVADA},
    )

    class Meta:
        """Configura os campos da análise da DRE."""

        model = HistoricoAnaliseSolicitacao
        fields = (
            "uuid",
            "usuario",
            "decisao",
            "observacoes",
            "data_alteracao",
        )
        read_only_fields = ("uuid", "usuario")


class HistoricoReprovacaoSolicitacaoSerializer(
    HistoricoAnaliseSolicitacaoSerializer
):
    """Valida e serializa a reprovação de uma solicitação pela DRE."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.REPROVADA_DRE.value,
                SituacaoSolicitacao.REPROVADA_DRE.label,
            )
        ],
        error_messages={"invalid_choice": MSG_DECISAO_DRE_DEVE_SER_REPROVADA},
    )


class HistoricoRevisaoSolicitacaoSerializer(
    HistoricoAnaliseSolicitacaoSerializer
):
    """Valida e serializa a solicitação de revisão da DRE para a UE."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.NECESSIDADE_REVISAO_UE.value,
                SituacaoSolicitacao.NECESSIDADE_REVISAO_UE.label,
            )
        ],
        error_messages={"invalid_choice": MSG_DECISAO_DRE_DEVE_SER_REVISAO},
    )


class HistoricoAprovacaoGmeSmeSerializer(
    HistoricoAnaliseSolicitacaoSerializer
):
    """Valida e serializa a aprovação de uma solicitação pela GME/SME."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.APROVADA_GME_SME.value,
                SituacaoSolicitacao.APROVADA_GME_SME.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_DECISAO_GME_SME_DEVE_SER_APROVADA
        },
    )


class HistoricoReprovacaoGmeSmeSerializer(
    HistoricoAnaliseSolicitacaoSerializer
):
    """Valida e serializa a reprovação de uma solicitação pela GME/SME."""

    decisao = serializers.ChoiceField(
        choices=[
            (
                SituacaoSolicitacao.REPROVADA_GME_SME.value,
                SituacaoSolicitacao.REPROVADA_GME_SME.label,
            )
        ],
        error_messages={
            "invalid_choice": MSG_DECISAO_GME_SME_DEVE_SER_REPROVADA
        },
    )


class ServicoManutencaoDetalhesSerializer(serializers.ModelSerializer):
    """Serializa os dados de leitura de um serviço da solicitação."""

    arquivos = FotoLocalReparoSerializer(
        source="fotos", many=True, read_only=True
    )
    servico_uuid: serializers.SlugRelatedField = serializers.SlugRelatedField(
        source="servico", slug_field="uuid", read_only=True, allow_null=True
    )
    nome_servico = serializers.CharField(
        source="servico.nome", read_only=True, allow_null=True
    )

    class Meta:
        """Configura os campos exibidos do serviço de manutenção."""

        model = ServicoManutencao
        fields = (
            "uuid",
            "servico_uuid",
            "nome_servico",
            "servico_especifico",
            "local_reparo",
            "descricao",
            "arquivos",
        )
        read_only_fields = fields


class ServidorResponsavelUeSerializer(serializers.ModelSerializer):
    """Serializa o servidor responsável da UE vinculado à solicitação."""

    class Meta:
        """Configura os campos exibidos do servidor responsável."""

        model = ResponsavelUnidade
        fields = ("uuid", "nome")


class SolicitacaoManutencaoDetalheSerializer(serializers.ModelSerializer):
    """Serializa os dados de uma solicitação comuns a todos os perfis."""

    # Serializer usado para a unidade educacional; definido por perfil.
    serializer_unidade_educacional: type[serializers.ModelSerializer] = (
        UnidadeEducacionalSerializer
    )

    unidade_educacional = serializers.SerializerMethodField()
    diretoria_regional = serializers.SerializerMethodField()
    servicos = serializers.SerializerMethodField()
    solicitante = serializers.CharField(
        source="get_solicitante_display", read_only=True
    )
    criado_por_nome = serializers.CharField(read_only=True, allow_null=True)
    criado_por_username = serializers.CharField(
        read_only=True, allow_null=True
    )
    atualizado_por_nome = serializers.CharField(
        read_only=True, allow_null=True
    )
    atualizado_por_username = serializers.CharField(
        read_only=True, allow_null=True
    )
    criado_por_perfil = serializers.CharField(read_only=True, allow_null=True)
    servidor_responsavel_ue = serializers.SerializerMethodField()

    def get_unidade_educacional(
        self, obj: dict[str, Any] | SolicitacaoManutencao
    ) -> dict[str, Any] | None:
        """Serializa a unidade educacional associada à solicitação.

        Retorna ``None`` quando a solicitação foi aberta pela DRE para ela
        mesma, sem unidade educacional.
        """
        unidade_id = (
            obj["unidade_educacional_id"]
            if isinstance(obj, dict)
            else obj.unidade_educacional_id
        )
        if unidade_id is None:
            return None
        unidade = (
            Unidadeeducacional.objects.select_related(
                "diretoria_regional", "tipo_escola", "subprefeitura"
            )
            .prefetch_related("diretoria_regional__vinculo_lote__lote")
            .get(pk=unidade_id)
        )
        return cast(
            dict[str, Any], self.serializer_unidade_educacional(unidade).data
        )

    def get_diretoria_regional(
        self, obj: dict[str, Any] | SolicitacaoManutencao
    ) -> dict[str, Any] | None:
        """Serializa a diretoria regional associada à solicitação.

        Retorna ``None`` quando a solicitação não possui diretoria regional.
        """
        diretoria_id = (
            obj["diretoria_regional_id"]
            if isinstance(obj, dict)
            else obj.diretoria_regional_id
        )
        if diretoria_id is None:
            return None
        diretoria = DiretoriaRegional.objects.select_related("dados").get(
            pk=diretoria_id
        )
        return cast(
            dict[str, Any], DiretoriaRegionalComDadosSerializer(diretoria).data
        )

    def get_servicos(
        self, obj: dict[str, Any] | SolicitacaoManutencao
    ) -> list[dict[str, Any]]:
        """Serializa os serviços associados à solicitação."""
        solicitacao_id = obj["id"] if isinstance(obj, dict) else obj.id
        servicos = (
            ServicoManutencao.objects.select_related("servico")
            .prefetch_related("fotos")
            .filter(solicitacao_manutencao_id=solicitacao_id)
        )
        return cast(
            list[dict[str, Any]],
            ServicoManutencaoDetalhesSerializer(servicos, many=True).data,
        )

    def get_servidor_responsavel_ue(
        self, obj: dict[str, Any] | SolicitacaoManutencao
    ) -> dict[str, Any] | None:
        """Serializa o servidor responsável da UE associado à solicitação.

        Retorna ``None`` quando a solicitação não possui servidor responsável.
        """
        responsavel_id = (
            obj["servidor_responsavel_ue_id"]
            if isinstance(obj, dict)
            else obj.servidor_responsavel_ue_id
        )
        if responsavel_id is None:
            return None
        responsavel = ResponsavelUnidade.objects.get(pk=responsavel_id)
        return cast(
            dict[str, Any], ServidorResponsavelUeSerializer(responsavel).data
        )

    class Meta:
        """Configura os campos exibidos da solicitação."""

        model = SolicitacaoManutencao
        fields: tuple[str, ...] = (
            "uuid",
            "codigo",
            "tipo_atendimento",
            "informacoes_adicionais",
            "unidade_educacional",
            "diretoria_regional",
            "servidor_responsavel_ue",
            "situacao",
            "data_envio",
            "fase",
            "servicos",
            "solicitante",
            "criado_por_nome",
            "criado_por_username",
            "criado_por_perfil",
            "atualizado_por_nome",
            "atualizado_por_username",
            "criado_em",
            "atualizado_em",
        )


class SolicitacaoManutencaoDetalheUeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para o perfil UE.

    A unidade educacional é retornada sem identificador, status e
    responsáveis.
    """

    serializer_unidade_educacional = UnidadeEducacionalResumoSerializer

    nome_usuario = serializers.CharField(read_only=True)
    username = serializers.CharField(read_only=True)
    observacoes = serializers.CharField(read_only=True)

    class Meta(SolicitacaoManutencaoDetalheSerializer.Meta):
        """Inclui os dados da análise mais recente."""

        fields = (
            *SolicitacaoManutencaoDetalheSerializer.Meta.fields,
            "nome_usuario",
            "username",
            "observacoes",
        )


class SolicitacaoManutencaoDetalheDreSmeSerializer(
    SolicitacaoManutencaoDetalheSerializer
):
    """Serializa os detalhes de uma solicitação para os perfis DRE e SME."""
