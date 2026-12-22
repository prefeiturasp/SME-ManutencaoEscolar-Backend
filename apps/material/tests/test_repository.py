"""Testes do repositório responsável pela persistência de materiais."""

from decimal import Decimal

import pytest

from apps.material.models import Grupo, Material, PrecoMaterial
from apps.material.repository.material_repository import MaterialRepository


@pytest.mark.django_db
class TestMaterialRepository:
    """Testa a criação e atualização de grupos, materiais e preços."""

    @staticmethod
    def criar_registro(
        codigo: str = "100",
        grupo_codigo: str = "01",
        preco: str = "12.50",
        nome: str = "Cimento",
        unidade: str = "SC",
    ) -> dict:
        """Monta um registro no formato consumido pelo repositório."""
        return {
            "codigo": codigo,
            "nome": nome,
            "unidade_medida": unidade,
            "grupo_codigo": grupo_codigo,
            "grupo_nome": "Construção",
            "preco": Decimal(preco),
        }

    def test_deve_criar_grupo_material_e_preco(self, usuario_ativo) -> None:
        """Deve persistir todos os registros novos da importação."""
        repository = MaterialRepository()

        resultado = repository.importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        grupo = Grupo.objects.get(codigo="01")
        material = Material.objects.get(codigo="100")
        preco = PrecoMaterial.objects.get(material=material)

        assert resultado == {
            "grupos_criados": 1,
            "materiais_criados": 1,
            "precos_criados": 1,
            "precos_atualizados": 0,
            "total_materiais": 1,
        }
        assert grupo.criado_por == usuario_ativo
        assert material.criado_por == usuario_ativo
        assert preco.criado_por == usuario_ativo
        assert grupo.atualizado_por is None
        assert material.atualizado_por is None
        assert preco.atualizado_por is None

    def test_deve_ignorar_grupo_duplicado_com_mesmo_nome(
        self, usuario_ativo
    ) -> None:
        """Deve consolidar grupos repetidos com a mesma descrição."""
        repository = MaterialRepository()
        resultado = repository.importar(
            registros=[self.criar_registro()],
            grupos=[
                {"codigo": "01", "nome": "Construção"},
                {"codigo": "01", "nome": "Construção"},
            ],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        assert resultado["grupos_criados"] == 1
        assert Grupo.objects.filter(codigo="01").count() == 1

    def test_deve_rejeitar_grupo_com_descricoes_conflitantes(
        self, usuario_ativo
    ) -> None:
        """Deve interromper importação quando código possui nomes distintos."""
        with pytest.raises(ValueError, match="mais de uma descrição"):
            MaterialRepository().importar(
                registros=[],
                grupos=[
                    {"codigo": "01", "nome": "Construção"},
                    {"codigo": "01", "nome": "Elétrica"},
                ],
                ano=2026,
                semestre=1,
                usuario=usuario_ativo,
            )

    def test_deve_atualizar_nome_de_grupo_existente(
        self, usuario_ativo
    ) -> None:
        """Deve atualizar nome e auditoria do grupo já cadastrado."""
        grupo = Grupo.objects.create(codigo="01", nome="Nome antigo")

        resultado = MaterialRepository().importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        grupo.refresh_from_db()
        assert grupo.nome == "Construção"
        assert grupo.atualizado_por == usuario_ativo
        assert grupo.atualizado_em is not None
        assert resultado["grupos_criados"] == 0

    def test_nao_deve_atualizar_grupo_quando_nome_nao_mudar(
        self, usuario_ativo
    ) -> None:
        """Deve preservar auditoria quando a descrição permanece igual."""
        grupo = Grupo.objects.create(
            codigo="01", nome="Construção", criado_por=usuario_ativo
        )
        data_atualizacao = grupo.atualizado_em

        MaterialRepository().importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        grupo.refresh_from_db()
        assert grupo.atualizado_em == data_atualizacao
        assert grupo.atualizado_por is None

    def test_deve_reutilizar_material_existente(self, usuario_ativo) -> None:
        """Deve evitar duplicar material com código, nome e unidade iguais."""
        material = Material.objects.create(
            codigo="100", nome="Cimento", unidade_medida="SC"
        )

        resultado = MaterialRepository().importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        assert Material.objects.filter(codigo="100").count() == 1
        assert resultado["materiais_criados"] == 0
        assert material.pk == Material.objects.get(codigo="100").pk

    def test_deve_criar_materiais_distintos_com_mesmo_codigo(
        self, usuario_ativo
    ) -> None:
        """Deve considerar nome e unidade na identificação do material."""
        registros = [
            self.criar_registro(nome="Cimento"),
            self.criar_registro(nome="Argamassa", unidade="KG"),
        ]
        resultado = MaterialRepository().importar(
            registros=registros,
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        assert resultado["materiais_criados"] == 2
        assert Material.objects.filter(codigo="100").count() == 2

    def test_deve_criar_preco_para_periodo_diferente(
        self, usuario_ativo
    ) -> None:
        """Deve criar novo preço quando o período ainda não existe."""
        MaterialRepository().importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )
        resultado = MaterialRepository().importar(
            registros=[self.criar_registro(preco="13.00")],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=2,
            usuario=usuario_ativo,
        )

        assert resultado["precos_criados"] == 1
        assert PrecoMaterial.objects.count() == 2

    def test_deve_atualizar_preco_existente(self, usuario_ativo) -> None:
        """Deve atualizar preço e dados de auditoria quando valor mudar."""
        MaterialRepository().importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )
        resultado = MaterialRepository().importar(
            registros=[self.criar_registro(preco="15.00")],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )
        preco = PrecoMaterial.objects.get()

        assert resultado["precos_atualizados"] == 1
        assert preco.preco == Decimal("15.00")
        assert preco.atualizado_por == usuario_ativo
        assert preco.atualizado_em is not None

    def test_nao_deve_atualizar_preco_quando_valor_nao_mudar(
        self, usuario_ativo
    ) -> None:
        """Deve preservar auditoria quando o preço permanece igual."""
        MaterialRepository().importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )
        preco = PrecoMaterial.objects.get()
        atualizado_em = preco.atualizado_em

        resultado = MaterialRepository().importar(
            registros=[self.criar_registro()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )
        preco.refresh_from_db()

        assert resultado["precos_atualizados"] == 0
        assert preco.atualizado_em == atualizado_em
        assert preco.atualizado_por is None

    def test_deve_processar_registro_repetido_apenas_uma_vez(
        self, usuario_ativo
    ) -> None:
        """Deve ignorar repetição do mesmo material na lista de registros."""
        registro = self.criar_registro()
        resultado = MaterialRepository().importar(
            registros=[registro, registro.copy()],
            grupos=[{"codigo": "01", "nome": "Construção"}],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        assert resultado["total_materiais"] == 1
        assert resultado["precos_criados"] == 1

    def test_deve_retornar_zeros_quando_nao_houver_dados(
        self, usuario_ativo
    ) -> None:
        """Deve aceitar importação sem grupos ou materiais."""
        resultado = MaterialRepository().importar(
            registros=[],
            grupos=[],
            ano=2026,
            semestre=1,
            usuario=usuario_ativo,
        )

        assert resultado == {
            "grupos_criados": 0,
            "materiais_criados": 0,
            "precos_criados": 0,
            "precos_atualizados": 0,
            "total_materiais": 0,
        }

    def test_deve_falhar_quando_material_nao_possuir_pk(
        self, usuario_ativo
    ) -> None:
        """Deve sinalizar falha quando não recuperar material persistido."""
        repository = MaterialRepository()
        material = Material(codigo="100", nome="Cimento", unidade_medida="SC")
        grupo = Grupo.objects.create(codigo="01", nome="Construção")

        with pytest.raises(RuntimeError, match="recuperar o material"):
            repository._importar_precos(
                registros=[self.criar_registro()],
                grupos={"01": grupo},
                materiais={("100", "Cimento", "SC"): material},
                ano=2026,
                semestre=1,
                usuario=usuario_ativo,
            )
