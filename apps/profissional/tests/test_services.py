"""Testes dos serviços do domínio Profissional."""

from unittest.mock import Mock
from uuid import uuid4

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.cargo.models import Cargo, DocumentoCargo
from apps.core.constants import TipoArquivo
from apps.profissional.constants import ProfissionalErrorMessages
from apps.profissional.exceptions import ProfissionalJaCadastradoError
from apps.profissional.models import (
    DocumentoExigidoFuncao,
    DocumentoFuncaoProfissional,
    FuncaoProfissional,
    Profissional,
)
from apps.profissional.repository.documento_exigido_repository import (
    DocumentoExigidoFuncaoRepository,
)
from apps.profissional.services.documento_funcao_services import (
    DocumentoFuncaoProfissionalService,
)
from apps.profissional.services.funcao_profissional_services import (
    FuncaoProfissionalService,
)
from apps.profissional.services.profissional_services import (
    ProfissionalService,
)

pytestmark = pytest.mark.django_db


def criar_profissional(sufixo: str = "") -> Profissional:
    """Cria um profissional persistido com documentos únicos."""
    return Profissional.objects.create(
        nome=f"José da Silva{sufixo}",
        cpf=f"123456789{sufixo:0>2}",
        rg=f"987654321{sufixo}",
    )


def criar_documento(
    funcao: FuncaoProfissional,
    nome: str,
) -> DocumentoFuncaoProfissional:
    """Cria um documento persistido para uma função profissional."""
    conteudo = b"conteudo"
    return DocumentoFuncaoProfissional.objects.create(
        nome_original=nome,
        arquivo=SimpleUploadedFile(nome, conteudo),
        tipo=TipoArquivo.DOCUMENTO,
        tipo_mime="application/pdf",
        tamanho_bytes=len(conteudo),
        funcao_profissional=funcao,
    )


def test_documento_service_valida_e_cria_documentos(
    cargo_profissional,
    usuario_ativo,
):
    """Valida o arquivo e persiste o documento com seus metadados."""
    profissional = criar_profissional()
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    arquivo = SimpleUploadedFile(
        "nr10.pdf", b"conteudo", content_type="application/pdf"
    )

    resultado = DocumentoFuncaoProfissionalService().sincronizar(
        funcao.id, [{"arquivo": arquivo}], usuario_ativo
    )

    documento = DocumentoFuncaoProfissional.objects.get(
        funcao_profissional=funcao
    )
    assert resultado[0]["uuid"] == str(documento.uuid)
    assert documento.nome_original == "nr10.pdf"
    assert documento.tipo == TipoArquivo.DOCUMENTO
    assert documento.tipo_mime == "application/pdf"
    assert documento.tamanho_bytes == len(b"conteudo")
    assert documento.criado_por == usuario_ativo


def test_documento_service_preserva_existentes_e_exclui_ausentes(
    cargo_profissional,
):
    """Preserva os UUIDs informados e remove documentos omitidos."""
    profissional = criar_profissional()
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    preservado = criar_documento(funcao, "preservado.pdf")
    ausente = criar_documento(funcao, "ausente.pdf")

    resultado = DocumentoFuncaoProfissionalService().sincronizar(
        funcao.id, [{"uuid": str(preservado.uuid)}]
    )

    assert resultado == []
    assert DocumentoFuncaoProfissional.objects.filter(
        pk=preservado.pk
    ).exists()
    assert not DocumentoFuncaoProfissional.objects.filter(
        pk=ausente.pk
    ).exists()


def test_documento_service_rejeita_uuid_de_outra_funcao(
    cargo_profissional,
):
    """Impede preservar documento que não pertence à função."""
    profissional = criar_profissional()
    outro_cargo = Cargo.objects.create(nome="Encanador")
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    outra_funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=outro_cargo
    )
    documento = criar_documento(outra_funcao, "outro.pdf")

    with pytest.raises(ValidationError) as exc_info:
        DocumentoFuncaoProfissionalService().sincronizar(
            funcao.id, [{"uuid": str(documento.uuid)}]
        )

    assert exc_info.value.message_dict == {
        "documentos": [
            ProfissionalErrorMessages.DOCUMENTO_FUNCAO_NAO_ENCONTRADO
        ]
    }
    assert DocumentoFuncaoProfissional.objects.filter(pk=documento.pk).exists()


def test_funcao_service_cria_funcao_e_documentos(
    cargo_profissional,
    usuario_ativo,
):
    """Cria uma função e persiste seus documentos."""
    profissional = criar_profissional()
    arquivo = SimpleUploadedFile(
        "novo.pdf", b"conteudo", content_type="application/pdf"
    )

    resultado = FuncaoProfissionalService().sincronizar(
        profissional.id,
        [{"cargo": cargo_profissional, "documentos": [{"arquivo": arquivo}]}],
        usuario_ativo,
    )

    funcao = FuncaoProfissional.objects.get(profissional=profissional)
    documento = DocumentoFuncaoProfissional.objects.get(
        funcao_profissional=funcao
    )
    assert resultado[0]["id"] == funcao.id
    assert resultado[0]["documentos"][0]["id"] == documento.id
    assert funcao.criado_por == usuario_ativo
    assert documento.criado_por == usuario_ativo


def test_funcao_service_exige_documento_quando_configurado():
    """Impede função sem documento quando o cargo o exige."""
    profissional = criar_profissional()
    cargo = Cargo.objects.create(nome="Eletricista", exige_documento=True)

    with pytest.raises(ValidationError) as exc_info:
        FuncaoProfissionalService().sincronizar(
            profissional.id, [{"cargo": cargo}]
        )

    assert exc_info.value.message_dict == {
        "documentos": [
            ProfissionalErrorMessages.DOCUMENTOS_FUNCAO_PROFISSIONAL_OBRIGATORIOS
        ]
    }
    assert not FuncaoProfissional.objects.filter(
        profissional=profissional
    ).exists()


def test_funcao_service_sincroniza_por_uuid_e_remove_ausentes(
    cargo_profissional,
    usuario_ativo,
):
    """Atualiza por UUID, cria novas funções e remove as ausentes."""
    profissional = criar_profissional()
    cargo_ausente = Cargo.objects.create(nome="Encanador")
    cargo_novo = Cargo.objects.create(nome="Pedreiro")
    funcao_existente = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    funcao_ausente = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_ausente
    )
    documento = criar_documento(funcao_existente, "existente.pdf")

    resultado = FuncaoProfissionalService().sincronizar(
        profissional.id,
        [
            {
                "uuid": str(funcao_existente.uuid),
                "cargo": cargo_profissional,
                "documentos": [{"uuid": str(documento.uuid)}],
            },
            {"cargo": cargo_novo, "documentos": []},
        ],
        usuario_ativo,
    )

    assert [item["cargo"] for item in resultado] == [
        cargo_profissional,
        cargo_novo,
    ]
    assert resultado[0]["documentos"] == []
    assert FuncaoProfissional.objects.filter(pk=funcao_existente.pk).exists()
    assert not FuncaoProfissional.objects.filter(pk=funcao_ausente.pk).exists()
    assert FuncaoProfissional.objects.filter(
        profissional=profissional,
        cargo=cargo_novo,
        criado_por=usuario_ativo,
    ).exists()
    assert DocumentoFuncaoProfissional.objects.filter(pk=documento.pk).exists()


def test_funcao_service_rejeita_uuid_de_outro_profissional(
    cargo_profissional,
):
    """Impede a sincronização de função alheia ao profissional."""
    profissional = criar_profissional()
    outro_profissional = criar_profissional("2")
    funcao_alheia = FuncaoProfissional.objects.create(
        profissional=outro_profissional, cargo=cargo_profissional
    )

    with pytest.raises(ValidationError) as exc_info:
        FuncaoProfissionalService().sincronizar(
            profissional.id,
            [{"uuid": str(funcao_alheia.uuid), "cargo": cargo_profissional}],
        )

    assert exc_info.value.message_dict == {
        "funcoes": [
            ProfissionalErrorMessages.FUNCAO_PROFISSIONAL_NAO_ENCONTRADA
        ]
    }
    assert FuncaoProfissional.objects.filter(pk=funcao_alheia.pk).exists()
    assert not FuncaoProfissional.objects.filter(
        profissional=profissional
    ).exists()


def test_funcao_service_remove_funcoes_por_profissional(
    cargo_profissional,
    usuario_ativo,
):
    """Remove os documentos e exclui logicamente cada função."""
    profissional = criar_profissional()
    outro_cargo = Cargo.objects.create(nome="Encanador")
    funcoes = [
        FuncaoProfissional.objects.create(
            profissional=profissional, cargo=cargo
        )
        for cargo in (cargo_profissional, outro_cargo)
    ]
    documentos = [
        criar_documento(funcao, f"documento-{indice}.pdf")
        for indice, funcao in enumerate(funcoes)
    ]
    FuncaoProfissionalService().remover_por_profissional(
        profissional.id, usuario_ativo
    )

    assert not FuncaoProfissional.objects.filter(
        pk__in=[funcao.pk for funcao in funcoes]
    ).exists()
    assert not DocumentoFuncaoProfissional.objects.filter(
        pk__in=[documento.pk for documento in documentos]
    ).exists()
    assert (
        FuncaoProfissional.dm_objects.filter(
            pk__in=[funcao.pk for funcao in funcoes],
            deletado_por=usuario_ativo,
        ).count()
        == 2
    )


def test_profissional_service_cria_agregado(
    cargo_profissional,
    usuario_ativo,
):
    """Cria o profissional e sincroniza suas funções."""
    arquivo = SimpleUploadedFile(
        "certificado.pdf", b"conteudo", content_type="application/pdf"
    )
    resultado = ProfissionalService().criar(
        {
            "nome": "José",
            "cpf": "12345678901",
            "rg": "123456789",
            "funcoes": [
                {
                    "cargo": cargo_profissional,
                    "documentos": [{"arquivo": arquivo}],
                }
            ],
        },
        usuario_ativo,
    )

    profissional = Profissional.objects.get(pk=resultado["id"])
    funcao = FuncaoProfissional.objects.get(profissional=profissional)
    assert profissional.criado_por == usuario_ativo
    assert resultado["funcoes"][0]["id"] == funcao.id
    assert funcao.cargo == cargo_profissional
    assert funcao.criado_por == usuario_ativo


def test_profissional_service_atualiza_agregado(
    cargo_profissional,
    usuario_ativo,
):
    """Atualiza o profissional e sincroniza suas funções."""
    profissional = criar_profissional()
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    documento = criar_documento(funcao, "certificado.pdf")

    resultado = ProfissionalService().atualizar(
        profissional,
        {
            "nome": "Nome atualizado",
            "funcoes": [
                {
                    "uuid": str(funcao.uuid),
                    "cargo": cargo_profissional,
                    "documentos": [{"uuid": str(documento.uuid)}],
                }
            ],
        },
        usuario_ativo,
    )

    profissional.refresh_from_db()
    funcao.refresh_from_db()
    assert resultado["nome"] == "Nome atualizado"
    assert resultado["funcoes"][0]["id"] == funcao.id
    assert profissional.nome == "Nome atualizado"
    assert profissional.atualizado_por == usuario_ativo
    assert funcao.atualizado_por == usuario_ativo


def test_profissional_service_deleta_agregado(
    cargo_profissional,
    usuario_ativo,
):
    """Remove funções e documentos antes de excluir o profissional."""
    profissional = criar_profissional()
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    documento = criar_documento(funcao, "documento.pdf")

    ProfissionalService().deletar(profissional, usuario_ativo)

    assert not Profissional.objects.filter(pk=profissional.pk).exists()
    assert not FuncaoProfissional.objects.filter(pk=funcao.pk).exists()
    assert not DocumentoFuncaoProfissional.objects.filter(
        pk=documento.pk
    ).exists()
    profissional_excluido = Profissional.dm_objects.get(pk=profissional.pk)
    assert profissional_excluido.deletado_por == usuario_ativo


@pytest.mark.parametrize(
    ("cpf", "rg", "esperado"),
    [
        ("12345678901", "000", {"cpf": True, "rg": False}),
        ("000", "123456789", {"cpf": False, "rg": True}),
        ("12345678901", "123456789", {"cpf": True, "rg": True}),
    ],
    ids=["cpf", "rg", "cpf_e_rg"],
)
def test_service_criar_rejeita_duplicidade_informando_quais(
    cargo_profissional, cpf, rg, esperado
):
    """Informa quais documentos (CPF, RG ou ambos) estão duplicados."""
    Profissional.objects.create(
        nome="Existente", cpf="12345678901", rg="123456789"
    )
    dados = {"nome": "Novo", "cpf": cpf, "rg": rg, "funcoes": []}

    with pytest.raises(ProfissionalJaCadastradoError) as exc_info:
        ProfissionalService().criar(dados)

    assert exc_info.value.duplicidade == esperado
    assert exc_info.value.detail == esperado
    assert Profissional.objects.count() == 1


def test_service_atualizar_permite_manter_cpf_e_rg_proprios(
    cargo_profissional,
):
    """Não acusa duplicidade contra o próprio profissional."""
    profissional = Profissional.objects.create(
        nome="José", cpf="12345678901", rg="123456789"
    )

    resultado = ProfissionalService().atualizar(
        profissional,
        {
            "nome": "José Atualizado",
            "cpf": profissional.cpf,
            "rg": profissional.rg,
            "funcoes": [],
        },
    )

    assert resultado["nome"] == "José Atualizado"


def test_service_atualizar_rejeita_rg_de_outro_profissional(
    cargo_profissional,
):
    """Informa o RG duplicado ao editar com o RG de outro profissional."""
    Profissional.objects.create(
        nome="Existente", cpf="12345678901", rg="123456789"
    )
    profissional = Profissional.objects.create(
        nome="Outro", cpf="10987654321", rg="987654321"
    )

    with pytest.raises(ProfissionalJaCadastradoError) as exc_info:
        ProfissionalService().atualizar(
            profissional, {"rg": "123456789", "funcoes": []}
        )

    assert exc_info.value.duplicidade == {"cpf": False, "rg": True}


def _cargo_com_documentos(*nomes: str) -> Cargo:
    """Cria um cargo que exige documentos, na ordem informada."""
    cargo = Cargo.objects.create(
        nome=f"Cargo {uuid4().hex[:8]}", exige_documento=True
    )
    DocumentoCargo.objects.bulk_create(
        [DocumentoCargo(cargo=cargo, nome=nome) for nome in nomes]
    )
    return cargo


def _pdf(nome: str) -> SimpleUploadedFile:
    """Cria um arquivo PDF em memória."""
    return SimpleUploadedFile(
        nome, b"conteudo", content_type="application/pdf"
    )


def _nova_funcao(cargo: Cargo, usuario) -> FuncaoProfissional:
    """Vincula o cargo a um profissional e grava o snapshot."""
    funcao = FuncaoProfissional.objects.create(
        profissional=criar_profissional(), cargo=cargo
    )
    DocumentoExigidoFuncaoRepository().criar_documentos(
        funcao.id,
        DocumentoExigidoFuncaoRepository.nomes_documentos_cargo(cargo),
        usuario,
    )
    return funcao


def test_documento_service_vincula_arquivo_ao_documento_exigido_pelo_nome(
    usuario_ativo,
):
    """Associa o arquivo ao documento exigido pelo nome, não pela posição."""
    funcao = _nova_funcao(
        _cargo_com_documentos("RG", "CPF", "Senai"), usuario_ativo
    )

    resultado = DocumentoFuncaoProfissionalService().sincronizar(
        funcao.id,
        [
            {"arquivo": _pdf("a.pdf"), "nome_documento": "senai"},
            {"arquivo": _pdf("b.pdf"), "nome_documento": "  RG "},
            {"arquivo": _pdf("c.pdf"), "nome_documento": "CPF"},
        ],
        usuario_ativo,
        funcao_nova=True,
    )

    por_nome = {
        d.documento_exigido.nome: d.nome_original
        for d in DocumentoFuncaoProfissional.objects.filter(
            funcao_profissional=funcao
        ).select_related("documento_exigido")
    }
    assert por_nome == {"Senai": "a.pdf", "RG": "b.pdf", "CPF": "c.pdf"}
    assert len(resultado) == 3


def test_documento_service_preenche_vagas_livres_na_ordem(usuario_ativo):
    """Arquivos sem nome ocupam, em ordem, os documentos ainda livres."""
    funcao = _nova_funcao(_cargo_com_documentos("RG", "CPF"), usuario_ativo)

    DocumentoFuncaoProfissionalService().sincronizar(
        funcao.id,
        [{"arquivo": _pdf("1.pdf")}, {"arquivo": _pdf("2.pdf")}],
        usuario_ativo,
        funcao_nova=True,
    )

    nomes = [
        d.documento_exigido.nome
        for d in DocumentoFuncaoProfissional.objects.filter(
            funcao_profissional=funcao
        )
        .select_related("documento_exigido")
        .order_by("id")
    ]
    assert nomes == ["RG", "CPF"]


def test_documento_service_exige_todos_os_documentos_na_funcao_nova(
    usuario_ativo,
):
    """Função nova precisa cobrir todos os documentos exigidos."""
    funcao = _nova_funcao(_cargo_com_documentos("RG", "CPF"), usuario_ativo)

    with pytest.raises(ValidationError):
        DocumentoFuncaoProfissionalService().sincronizar(
            funcao.id,
            [{"arquivo": _pdf("1.pdf"), "nome_documento": "RG"}],
            usuario_ativo,
            funcao_nova=True,
        )


def test_documento_service_rejeita_nome_desconhecido(usuario_ativo):
    """Nome que não pertence ao snapshot da função é recusado."""
    funcao = _nova_funcao(_cargo_com_documentos("RG"), usuario_ativo)

    with pytest.raises(ValidationError) as erro:
        DocumentoFuncaoProfissionalService().sincronizar(
            funcao.id,
            [{"arquivo": _pdf("1.pdf"), "nome_documento": "CNH"}],
            usuario_ativo,
            funcao_nova=True,
        )

    assert ProfissionalErrorMessages.DOCUMENTO_NAO_PERTENCE_A_FUNCAO in str(
        erro.value
    )


def test_documento_service_rejeita_documento_duplicado(usuario_ativo):
    """Dois arquivos para o mesmo documento exigido são recusados."""
    funcao = _nova_funcao(_cargo_com_documentos("RG", "CPF"), usuario_ativo)

    with pytest.raises(ValidationError) as erro:
        DocumentoFuncaoProfissionalService().sincronizar(
            funcao.id,
            [
                {"arquivo": _pdf("1.pdf"), "nome_documento": "RG"},
                {"arquivo": _pdf("2.pdf"), "nome_documento": "RG"},
            ],
            usuario_ativo,
            funcao_nova=True,
        )

    assert ProfissionalErrorMessages.DOCUMENTO_FUNCAO_DUPLICADO in str(
        erro.value
    )


def _funcao_com_anexos_no_mesmo_documento(usuario, remover_exigidos=False):
    """Cria função com dois anexos ligados ao mesmo documento exigido."""
    funcao = _nova_funcao(_cargo_com_documentos("RG"), usuario)
    exigido = DocumentoExigidoFuncao.objects.get(funcao_profissional=funcao)
    anexos = []
    for nome in ("1.pdf", "2.pdf"):
        anexo = DocumentoFuncaoProfissional(
            funcao_profissional=funcao,
            arquivo=_pdf(nome),
            nome_original=nome,
            documento_exigido=exigido,
        )
        anexo.save()
        anexos.append({"uuid": anexo.uuid})
    if remover_exigidos:
        exigido.soft_delete(usuario=usuario)
    return funcao, anexos


@pytest.mark.parametrize("remover_exigidos", [False, True])
def test_documento_service_rejeita_anexos_preservados_duplicados(
    usuario_ativo, remover_exigidos
):
    """Dois anexos preservados no mesmo documento exigido são recusados."""
    funcao, anexos = _funcao_com_anexos_no_mesmo_documento(
        usuario_ativo, remover_exigidos
    )

    with pytest.raises(ValidationError) as erro:
        DocumentoFuncaoProfissionalService().sincronizar(
            funcao.id, anexos, usuario_ativo
        )

    assert ProfissionalErrorMessages.DOCUMENTO_FUNCAO_DUPLICADO in str(
        erro.value
    )


def test_documento_exigido_funcao_str(usuario_ativo):
    """Representa o documento exigido pelo nome e pela função."""
    funcao = _nova_funcao(_cargo_com_documentos("RG"), usuario_ativo)

    exigido = DocumentoExigidoFuncao.objects.get(funcao_profissional=funcao)

    assert str(exigido).startswith("RG - ")


def test_documento_service_aceita_documento_sem_documentos_exigidos(
    cargo_profissional,
    usuario_ativo,
):
    """Cargo sem documentos cadastrados continua aceitando anexos."""
    funcao = FuncaoProfissional.objects.create(
        profissional=criar_profissional(), cargo=cargo_profissional
    )

    DocumentoFuncaoProfissionalService().sincronizar(
        funcao.id, [{"arquivo": _pdf("nr10.pdf")}], usuario_ativo
    )

    documento = DocumentoFuncaoProfissional.objects.get(
        funcao_profissional=funcao
    )
    assert documento.documento_exigido is None


def test_funcao_mantem_documentos_exigidos_quando_cargo_muda(usuario_ativo):
    """Alterar o cargo depois do vínculo não muda o que a função exige."""
    cargo = _cargo_com_documentos("RG")
    profissional = criar_profissional()
    servico = FuncaoProfissionalService()
    dados = {"cargo": cargo, "documentos": [{"arquivo": _pdf("rg.pdf")}]}

    resultado = servico.sincronizar(profissional.id, [dados], usuario_ativo)
    funcao_uuid = resultado[0]["uuid"]
    DocumentoCargo.objects.create(cargo=cargo, nome="CPF")
    cargo.save()

    atualizado = servico.sincronizar(
        profissional.id,
        [
            {
                "uuid": funcao_uuid,
                "cargo": cargo,
                "documentos": [
                    {"uuid": resultado[0]["documentos"][0]["uuid"]}
                ],
            }
        ],
        usuario_ativo,
    )

    assert [d["nome"] for d in atualizado[0]["documentos_exigidos"]] == ["RG"]


def test_funcao_recria_documentos_exigidos_ao_trocar_o_cargo(usuario_ativo):
    """Vincular outro cargo recria o snapshot com os novos documentos."""
    cargo = _cargo_com_documentos("RG")
    outro = _cargo_com_documentos("CNH", "CPF")
    profissional = criar_profissional()
    servico = FuncaoProfissionalService()
    resultado = servico.sincronizar(
        profissional.id,
        [{"cargo": cargo, "documentos": [{"arquivo": _pdf("rg.pdf")}]}],
        usuario_ativo,
    )

    atualizado = servico.sincronizar(
        profissional.id,
        [
            {
                "uuid": resultado[0]["uuid"],
                "cargo": outro,
                "documentos": [
                    {"arquivo": _pdf("1.pdf"), "nome_documento": "CNH"},
                    {"arquivo": _pdf("2.pdf"), "nome_documento": "CPF"},
                ],
            }
        ],
        usuario_ativo,
    )

    assert [d["nome"] for d in atualizado[0]["documentos_exigidos"]] == [
        "CNH",
        "CPF",
    ]


def test_documento_service_informa_se_a_funcao_possui_documentos(
    cargo_profissional,
):
    """Retorna se existe ao menos um documento ativo na função."""
    profissional = criar_profissional()
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    servico = DocumentoFuncaoProfissionalService()

    assert servico.possui_documentos(funcao.id) is False

    criar_documento(funcao, "nr10.pdf")

    assert servico.possui_documentos(funcao.id) is True


def test_funcao_service_nao_exige_documento_de_funcao_existente_sem_documentos(
    cargo_profissional,
):
    """Não força a atualização de uma função anterior à exigência."""
    profissional = criar_profissional()
    cargo_profissional.exige_documento = False
    cargo_profissional.save(update_fields=["exige_documento"])
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    cargo_profissional.exige_documento = True
    cargo_profissional.save(update_fields=["exige_documento"])

    resultado = FuncaoProfissionalService().sincronizar(
        profissional.id,
        [{"uuid": str(funcao.uuid), "cargo": cargo_profissional}],
    )

    assert resultado[0]["id"] == funcao.id
    assert resultado[0]["documentos"] == []


def test_funcao_service_exige_documento_de_funcao_existente_com_documentos(
    cargo_profissional,
):
    """Impede esvaziar os documentos de uma função que já os possui."""
    profissional = criar_profissional()
    funcao = FuncaoProfissional.objects.create(
        profissional=profissional, cargo=cargo_profissional
    )
    documento = criar_documento(funcao, "existente.pdf")

    with pytest.raises(ValidationError) as exc_info:
        FuncaoProfissionalService().sincronizar(
            profissional.id,
            [{"uuid": str(funcao.uuid), "cargo": cargo_profissional}],
        )

    assert exc_info.value.message_dict == {
        "documentos": [
            ProfissionalErrorMessages.DOCUMENTOS_FUNCAO_PROFISSIONAL_OBRIGATORIOS
        ]
    }
    assert DocumentoFuncaoProfissional.objects.filter(pk=documento.pk).exists()


def test_profissional_criar_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas durante a criação do profissional."""
    erro = RuntimeError("falha ao criar profissional")
    repository = Mock()
    repository.criar.side_effect = erro
    service = ProfissionalService(profissional_repository=repository)
    logger_mock = Mock()
    monkeypatch.setattr(service, "_validar_duplicidade", Mock())
    monkeypatch.setattr(
        "apps.profissional.services.profissional_services.logger",
        logger_mock,
    )

    with pytest.raises(RuntimeError, match="falha ao criar profissional"):
        service.criar({"cpf": "123", "rg": "456", "funcoes": []})

    logger_mock.exception.assert_called_once_with(
        "Falha inesperada ao criar profissional."
    )


def test_profissional_atualizar_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas durante a atualização do profissional."""
    erro = RuntimeError("falha ao atualizar profissional")
    repository = Mock()
    repository.atualizar.side_effect = erro
    service = ProfissionalService(profissional_repository=repository)
    profissional = Mock(uuid="profissional-uuid")
    logger_mock = Mock()
    monkeypatch.setattr(service, "_validar_duplicidade", Mock())
    monkeypatch.setattr(
        "apps.profissional.services.profissional_services.logger",
        logger_mock,
    )

    with pytest.raises(RuntimeError, match="falha ao atualizar profissional"):
        service.atualizar(profissional, {})

    logger_mock.exception.assert_called_once_with(
        "Falha inesperada ao atualizar profissional profissional-uuid."
    )


def test_profissional_deletar_registra_falha_inesperada(monkeypatch):
    """Registra falhas inesperadas durante a exclusão do profissional."""
    erro = RuntimeError("falha ao remover funções")
    funcao_service = Mock()
    funcao_service.remover_por_profissional.side_effect = erro
    service = ProfissionalService(funcao_profissional_service=funcao_service)
    profissional = Mock(id=10, uuid="profissional-uuid")
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.profissional.services.profissional_services.logger",
        logger_mock,
    )

    with pytest.raises(RuntimeError, match="falha ao remover funções"):
        service.deletar(profissional)

    logger_mock.exception.assert_called_once_with(
        "Falha inesperada ao excluir profissional profissional-uuid."
    )


def test_profissional_deletar_propaga_validation_error_sem_registrar_log(
    monkeypatch,
):
    """Propaga erros de validação ao excluir sem registrá-los como falha."""
    erro = ValidationError("Não foi possível excluir o profissional.")
    funcao_service = Mock()
    funcao_service.remover_por_profissional.side_effect = erro
    service = ProfissionalService(funcao_profissional_service=funcao_service)
    profissional = Mock(id=10, uuid="profissional-uuid")
    logger_mock = Mock()
    monkeypatch.setattr(
        "apps.profissional.services.profissional_services.logger",
        logger_mock,
    )

    with pytest.raises(ValidationError):
        service.deletar(profissional)

    logger_mock.exception.assert_not_called()
