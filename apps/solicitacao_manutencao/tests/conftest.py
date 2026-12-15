"""Fixtures para solicitações de manutenção."""

from collections.abc import Callable, Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest
from django.core.files.storage import InMemoryStorage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.models import FileField
from django.utils import timezone

from apps.escola.models import Unidadeeducacional
from apps.escola.models.diretoria_regional import DiretoriaRegional
from apps.servico.models import Servico
from apps.solicitacao_manutencao.models import (
    FotoLocalReparo,
    SolicitacaoManutencao,
)
from apps.usuarios.constants import PerfilAcesso
from apps.usuarios.models import CargoEOL, HistoricoAcessoUsuario, Usuario


@pytest.fixture(autouse=True)
def storage_de_fotos_em_memoria() -> Iterator[None]:
    """Evita acesso ao MinIO nos testes de solicitações de manutenção."""
    campo_arquivo = FotoLocalReparo._meta.get_field("arquivo")
    assert isinstance(campo_arquivo, FileField)
    storage_original = campo_arquivo.storage
    campo_arquivo.storage = InMemoryStorage()
    try:
        yield
    finally:
        campo_arquivo.storage = storage_original


@pytest.fixture
def servico() -> Servico:
    """Cria um serviço disponível para solicitações."""
    return Servico.objects.create(nome="Elétrica")


@pytest.fixture
def usuario_dre(unidade_educacional_emef: Unidadeeducacional) -> Usuario:
    """Cria um usuário DRE da diretoria regional da unidade de teste."""
    cargo = CargoEOL.objects.create(
        codigo="cargo-dre-solicitacao",
        nome="Gestor DRE",
        perfil=PerfilAcesso.DRE,
    )

    usuario = Usuario.objects.create(
        username="usuario-dre-solicitacao",
        nome="Gestor DRE",
        cargo=cargo,
        is_active=True,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )

    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=unidade_educacional_emef.diretoria_regional,
    )

    return usuario


@pytest.fixture
def solicitacao_payload(
    unidade_educacional_emef: Unidadeeducacional,
    servico: Servico,
) -> dict[str, Any]:
    """Retorna um payload válido para criar uma solicitação."""
    return {
        "codigo": "SOL-001",
        "tipo_atendimento": "urgente",
        "informacoes_adicionais": "Reparo prioritário.",
        "unidade_educacional": str(unidade_educacional_emef.uuid),
        "fase": "solicitacao",
        "servicos": [
            {
                "servico": str(servico.uuid),
                "local_reparo": "Cozinha",
                "descricao": "Disjuntor desarmando constantemente.",
                "arquivos": [
                    {
                        "arquivo": SimpleUploadedFile(
                            "reparo.jpg",
                            b"conteudo da foto",
                            content_type="image/jpeg",
                        )
                    }
                ],
            }
        ],
    }


@pytest.fixture
def gestor_dre(
    diretoria_regional_centro: DiretoriaRegional,
) -> Usuario:
    """Cria um gestor de DRE com e-mail na DRE da unidade de teste."""
    cargo = CargoEOL.objects.create(
        codigo="7001", nome="Gestor DRE", perfil=PerfilAcesso.DRE
    )
    usuario = Usuario.objects.create(
        username="1234567",
        registro_funcional="1234567",
        nome="Ana Gestora",
        email="ana.gestora@dre.com",
        cargo=cargo,
    )

    HistoricoAcessoUsuario.objects.create(
        usuario=usuario,
        perfil=PerfilAcesso.DRE,
        diretoria_regional=diretoria_regional_centro,
    )

    return usuario


@pytest.fixture
def solicitacao(
    unidade_educacional_emef: Unidadeeducacional, usuario_ue: Usuario
) -> Callable[..., dict[str, Any]]:
    """Fábrica de solicitações enviadas, no formato retornado pelo serviço."""

    def _criar(tipo: str = "comum") -> dict[str, Any]:
        instancia = SolicitacaoManutencao.objects.create(
            codigo="0000007",
            tipo_atendimento=tipo,
            unidade_educacional=unidade_educacional_emef,
            situacao="aguardando_analise_dre",
            data_envio=timezone.now(),
            criado_por=usuario_ue,
        )
        return {
            "uuid": instancia.uuid,
            "codigo": instancia.codigo,
            "tipo_atendimento": instancia.tipo_atendimento,
            "unidade_educacional": unidade_educacional_emef,
            "data_envio": instancia.data_envio,
        }

    return _criar


@pytest.fixture
def email_service() -> MagicMock:
    """Dublê do serviço de envio de e-mails."""
    return MagicMock()
