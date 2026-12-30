"""Testes do serviço de importação de planilhas de materiais."""

from decimal import Decimal
from io import BytesIO

import pandas as pd
import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.material.constants import Semestre
from apps.material.models import Grupo, Material, PrecoMaterial
from apps.material.repository.material_repository import MaterialRepository
from apps.material.services.importacao_material_service import (
    ImportacaoMaterialService,
)


@pytest.mark.django_db
class TestImportacaoMaterialService:
    """Testa leitura, validação, conversão e importação de planilhas."""

    @staticmethod
    def criar_arquivo_planilha(
        linhas: list[list],
        nome: str = "materiais.xlsx",
    ) -> SimpleUploadedFile:
        """Gera um arquivo Excel real para os testes de importação."""
        conteudo = BytesIO()
        with pd.ExcelWriter(conteudo, engine="openpyxl") as escritor:
            pd.DataFrame(linhas).to_excel(
                escritor,
                index=False,
                header=False,
            )
        return SimpleUploadedFile(
            nome,
            conteudo.getvalue(),
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet"
            ),
        )

    def test_deve_inicializar_dependencias_padrao(self) -> None:
        """Deve instanciar o repositório e o serviço de anexos padrão."""
        service = ImportacaoMaterialService()

        assert isinstance(service.repository, MaterialRepository)
        assert service.anexo_service is not None

    def test_deve_importar_com_periodo_informado(
        self,
        usuario_ativo,
    ) -> None:
        """Deve importar grupos, materiais e preços com período informado."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                ["01", "Construção", None, None],
                ["100", "Cimento", "SC", "12,50"],
            ]
        )

        resultado = ImportacaoMaterialService().importar(
            arquivo,
            usuario_ativo,
            ano=2026,
            semestre=2,
        )

        assert resultado == {
            "ano": 2026,
            "semestre": 2,
            "grupos_criados": 1,
            "materiais_criados": 1,
            "precos_criados": 1,
            "precos_atualizados": 0,
            "total_materiais": 1,
        }
        assert Grupo.objects.filter(codigo="01", nome="Construção").exists()
        assert Material.objects.filter(
            codigo="100",
            nome="Cimento",
            unidade_medida="SC",
        ).exists()
        assert PrecoMaterial.objects.filter(
            material__codigo="100",
            preco=Decimal("12.50"),
            ano=2026,
            semestre=Semestre.SEGUNDO_SEMESTRE,
        ).exists()

    def test_deve_obter_periodo_da_planilha(self, usuario_ativo) -> None:
        """Deve identificar ano e semestre pela DATA-BASE do Excel."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["DATA-BASE: JAN/2025", None, None, None],
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                ["01", "Construção", None, None],
                ["100", "Cimento", "SC", "12,50"],
            ]
        )

        resultado = ImportacaoMaterialService().importar(
            arquivo, usuario_ativo
        )

        assert resultado["ano"] == 2025
        assert resultado["semestre"] == Semestre.PRIMEIRO_SEMESTRE
        assert PrecoMaterial.objects.filter(ano=2025, semestre=1).exists()

    def test_deve_complementar_periodo_com_valores_da_planilha(
        self,
        usuario_ativo,
    ) -> None:
        """Deve combinar o ano informado com o semestre da DATA-BASE."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["DATA-BASE: JUL/2025", None, None, None],
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                ["01", "Construção", None, None],
                ["100", "Cimento", "SC", "12,50"],
            ]
        )

        resultado = ImportacaoMaterialService().importar(
            arquivo,
            usuario_ativo,
            ano=2026,
        )

        assert (resultado["ano"], resultado["semestre"]) == (2026, 2)

    def test_deve_rejeitar_periodo_ausente(self, usuario_ativo) -> None:
        """Deve exigir período quando não houver DATA-BASE na planilha."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                ["01", "Construção", None, None],
                ["100", "Cimento", "SC", "12,50"],
            ]
        )

        with pytest.raises(ValidationError, match="Informe ano e semestre"):
            ImportacaoMaterialService().importar(arquivo, usuario_ativo)

    @pytest.mark.parametrize("ano", [999, 10000])
    def test_deve_rejeitar_ano_fora_do_intervalo(
        self,
        usuario_ativo,
        ano: int,
    ) -> None:
        """Deve aceitar somente anos com quatro dígitos."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                ["01", "Construção", None, None],
                ["100", "Cimento", "SC", "12,50"],
            ]
        )

        with pytest.raises(ValidationError):
            ImportacaoMaterialService().importar(
                arquivo,
                usuario_ativo,
                ano=ano,
                semestre=1,
            )

    def test_deve_rejeitar_semestre_invalido(self, usuario_ativo) -> None:
        """Deve rejeitar semestre que não pertença ao enum."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                ["01", "Construção", None, None],
                ["100", "Cimento", "SC", "12,50"],
            ]
        )

        with pytest.raises(ValidationError):
            ImportacaoMaterialService().importar(
                arquivo,
                usuario_ativo,
                ano=2026,
                semestre=3,
            )

    def test_deve_rejeitar_planilha_sem_materiais(self, usuario_ativo) -> None:
        """Deve impedir importação quando a planilha não possuir materiais."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                ["01", "Construção", None, None],
            ]
        )

        with pytest.raises(ValidationError, match="não contém materiais"):
            ImportacaoMaterialService().importar(
                arquivo,
                usuario_ativo,
                ano=2026,
                semestre=1,
            )

    def test_deve_converter_erro_de_leitura_em_validation_error(
        self, monkeypatch
    ) -> None:
        """Deve informar quando o Excel não puder ser lido."""
        service = ImportacaoMaterialService()

        def falhar_leitura(*args, **kwargs):
            raise OSError("arquivo inválido")

        monkeypatch.setattr(
            "apps.material.services.importacao_material_service.pd.read_excel",
            falhar_leitura,
        )

        with pytest.raises(ValidationError, match="Não foi possível ler"):
            service._ler_planilha("arquivo")

    def test_deve_identificar_cabecalho_e_data_base(self) -> None:
        """Deve localizar cabeçalho após linhas iniciais e extrair período."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["DATA-BASE: JAN/2026", None, None, None],
                ["Relatório", None, None, None],
                ["Código", "Descrição", "Unidade", "Custo Unitário R$"],
                [100, "Cimento", "SC", 12.5],
            ]
        )

        dataframe, periodo = ImportacaoMaterialService()._ler_planilha(arquivo)

        assert list(dataframe.columns) == [
            "codigo",
            "descricao",
            "unidade",
            "preco",
        ]
        assert periodo == (2026, Semestre.PRIMEIRO_SEMESTRE)
        assert dataframe.index.tolist() == [4]

    def test_deve_normalizar_rotulos_do_cabecalho(self) -> None:
        """Deve reconhecer cabeçalho com acentos e espaços não separáveis."""
        arquivo = self.criar_arquivo_planilha(
            [
                ["CÓDIGO", "DESCRIÇÃO", "UNIDADE", "CUSTO UNITÁRIO R$"],
                [100, "Cimento", "SC", 12.5],
            ]
        )

        dataframe, periodo = ImportacaoMaterialService()._ler_planilha(arquivo)

        assert dataframe.iloc[0]["descricao"] == "Cimento"
        assert periodo == (None, None)

    def test_deve_rejeitar_cabecalho_incompleto(self) -> None:
        """Deve apontar as colunas obrigatórias ausentes."""
        arquivo = self.criar_arquivo_planilha(
            [["Código", "Descrição"], [100, "Cimento"]]
        )

        with pytest.raises(ValidationError, match="colunas obrigatórias"):
            ImportacaoMaterialService()._ler_planilha(arquivo)

    @pytest.mark.parametrize(
        ("rotulo", "esperado"),
        [
            ("DATA-BASE: JAN/2026", (2026, 1)),
            ("DATA-BASE: JUL/2025", (2025, 2)),
            ("sem data", (None, None)),
        ],
    )
    def test_deve_extrair_periodo_da_data_base(self, rotulo, esperado) -> None:
        """Deve identificar semestre pelo mês ou retornar período ausente."""
        dataframe = pd.DataFrame([[None], [rotulo]])

        assert (
            ImportacaoMaterialService()._extrair_periodo(dataframe) == esperado
        )

    def test_deve_rejeitar_mes_invalido_na_data_base(self) -> None:
        """Deve rejeitar abreviação de mês desconhecida."""
        with pytest.raises(ValidationError, match="mês informado"):
            ImportacaoMaterialService()._extrair_periodo(
                pd.DataFrame([["DATA-BASE: XYZ/2026"]])
            )

    def test_deve_extrair_grupo_e_material(self) -> None:
        """Deve associar material ao último grupo identificado."""
        dataframe = pd.DataFrame(
            [
                {
                    "codigo": "01",
                    "descricao": "Construção",
                    "unidade": "",
                    "preco": None,
                },
                {
                    "codigo": "100",
                    "descricao": "Cimento",
                    "unidade": "SC",
                    "preco": "12,50",
                },
            ],
            index=[2, 3],
        )

        grupos, registros = ImportacaoMaterialService()._extrair_registros(
            dataframe
        )

        assert grupos == [{"codigo": "01", "nome": "Construção"}]
        assert registros[0]["grupo_codigo"] == "01"
        assert registros[0]["preco"] == Decimal("12.50")

    def test_deve_ignorar_linha_vazia(self) -> None:
        """Deve ignorar linhas sem código e descrição."""
        dataframe = pd.DataFrame(
            [
                {
                    "codigo": None,
                    "descricao": None,
                    "unidade": None,
                    "preco": None,
                }
            ]
        )

        assert ImportacaoMaterialService()._extrair_registros(dataframe) == (
            [],
            [],
        )

    def test_deve_ignorar_linha_sem_codigo_e_descricao(self) -> None:
        """Deve retornar None quando os campos estiverem vazios."""
        linha = pd.Series(
            {"codigo": None, "descricao": "", "unidade": "", "preco": None}
        )

        assert (
            ImportacaoMaterialService()._validar_dados_linha(linha, 2) is None
        )

    def test_deve_rejeitar_linha_com_codigo_ou_descricao_ausente(self) -> None:
        """Deve rejeitar linha parcialmente preenchida."""
        linha = pd.Series(
            {"codigo": "100", "descricao": None, "unidade": "SC", "preco": 1}
        )

        with pytest.raises(ValidationError, match="código ou descrição vazio"):
            ImportacaoMaterialService()._validar_dados_linha(linha, 2)

    def test_deve_rejeitar_codigo_de_grupo_com_nomes_diferentes(self) -> None:
        """Deve impedir descrições divergentes para o mesmo grupo."""
        service = ImportacaoMaterialService()
        grupos = [{"codigo": "01", "nome": "Construção"}]

        with pytest.raises(ValidationError, match="descrições diferentes"):
            service._registrar_grupo(
                "01", "Elétrica", 3, grupos, {"01": "Construção"}
            )

    def test_deve_reutilizar_grupo_repetido(self) -> None:
        """Deve retornar grupo repetido sem duplicá-lo na lista."""
        grupos = [{"codigo": "01", "nome": "Construção"}]
        encontrados = {"01": "Construção"}

        resultado = ImportacaoMaterialService()._registrar_grupo(
            "01", "Construção", 3, grupos, encontrados
        )

        assert resultado == ("01", "Construção")
        assert len(grupos) == 1

    def test_deve_rejeitar_material_sem_grupo(self) -> None:
        """Deve rejeitar material antes da identificação de um grupo."""
        with pytest.raises(ValidationError, match="não possui um grupo"):
            ImportacaoMaterialService()._registrar_material(
                "100", "Cimento", "SC", 4, None, [], {}, 10
            )

    def test_deve_ignorar_material_duplicado_com_mesmos_dados(self) -> None:
        """Deve ignorar repetição idêntica do material na planilha."""
        service = ImportacaoMaterialService()
        registros = []
        encontrados = {("100", "Cimento", "SC"): (Decimal("10"), "01")}

        service._registrar_material(
            "100",
            "Cimento",
            "SC",
            4,
            ("01", "Construção"),
            registros,
            encontrados,
            10,
        )

        assert registros == []

    def test_deve_rejeitar_material_duplicado_com_preco_diferente(
        self,
    ) -> None:
        """Deve rejeitar repetição do material com preço divergente."""
        with pytest.raises(ValidationError, match="preço ou grupo diferente"):
            ImportacaoMaterialService()._registrar_material(
                "100",
                "Cimento",
                "SC",
                4,
                ("01", "Construção"),
                [],
                {("100", "Cimento", "SC"): (Decimal("10"), "01")},
                12,
            )

    def test_deve_rejeitar_material_duplicado_com_grupo_diferente(
        self,
    ) -> None:
        """Deve rejeitar repetição do material vinculada a outro grupo."""
        with pytest.raises(ValidationError, match="preço ou grupo diferente"):
            ImportacaoMaterialService()._registrar_material(
                "100",
                "Cimento",
                "SC",
                4,
                ("02", "Outro"),
                [],
                {("100", "Cimento", "SC"): (Decimal("10"), "01")},
                10,
            )

    def test_deve_normalizar_rotulo_com_acentos_e_espacos(self) -> None:
        """Deve normalizar o texto, removendo acentos e espaços extras."""
        assert (
            ImportacaoMaterialService._normalizar_rotulo(
                "  DESCRIÇÃO\xa0 DO  ITEM "
            )
            == "descricao do item"
        )

    @pytest.mark.parametrize("valor", [None, float("nan"), "", "   "])
    def test_deve_identificar_valores_vazios(self, valor) -> None:
        """Deve identificar valores nulos, NaN e textos em branco."""
        assert ImportacaoMaterialService._vazio(valor) is True

    @pytest.mark.parametrize("valor", ["texto", [1, 2], {}])
    def test_deve_tratar_valores_nao_escalares_na_verificacao_de_vazio(
        self, valor
    ) -> None:
        """Deve retornar falso quando pd.isna não produzir valor booleano."""
        assert ImportacaoMaterialService._vazio(valor) is False

    def test_deve_normalizar_texto_e_unidade(self) -> None:
        """Deve normalizar espaços e preservar acentuação dos textos."""
        service = ImportacaoMaterialService()
        assert (
            service._normalizar_texto("  Cimento\xa0  Portland ")
            == "Cimento Portland"
        )
        assert service._normalizar_texto(None) == ""
        assert service._normalizar_unidade("  KG  ") == "KG"
        assert service._normalizar_codigo("ABC-1") == "ABC-1"

    def test_deve_normalizar_codigo_numerico(self) -> None:
        """Deve converter código numérico inteiro para texto sem decimal."""
        service = ImportacaoMaterialService()
        assert service._normalizar_codigo(100.0) == "100"
        assert service._normalizar_codigo(100.5) == "100.5"
        assert service._normalizar_codigo(None) == ""

    def test_deve_converter_preco_numerico_e_monetario(self) -> None:
        """Deve converter preços numéricos e no padrão monetário brasileiro."""
        service = ImportacaoMaterialService()
        assert service._converter_preco(12.5, 2) == Decimal("12.5")
        assert service._converter_preco("R$ 1.234,56", 2) == Decimal("1234.56")
        assert service._converter_preco("12.50", 2) == Decimal("12.50")

    @pytest.mark.parametrize("valor", [None, "", "  "])
    def test_deve_rejeitar_preco_ausente(self, valor) -> None:
        """Deve informar quando custo unitário não foi preenchido."""
        with pytest.raises(ValidationError, match="não foi informado"):
            ImportacaoMaterialService()._converter_preco(valor, 5)

    @pytest.mark.parametrize("valor", ["abc", "NaN", "Infinity", "-1"])
    def test_deve_rejeitar_preco_invalido(self, valor) -> None:
        """Deve rejeitar preço não numérico, infinito ou negativo."""
        with pytest.raises(ValidationError, match="é inválido"):
            ImportacaoMaterialService()._converter_preco(valor, 5)
