"""Cliente HTTP compartilhado para integração com a API do EOL.

Centraliza a criação do cliente fornecido pelo SME Sidecar SDK, aplicando
as configurações comuns de identificação do serviço e URL-base. O context
manager garante que os recursos do cliente sejam encerrados ao sair do bloco.
"""

from collections.abc import Generator
from contextlib import contextmanager

from sme_sidecar_sdk import build_http_client
from sme_sidecar_sdk.http import HTTPClient

from apps.core.constants import EOL_SERVICE_NAME
from config.settings import SME_API_EOL_URL


@contextmanager
def get_eol_http_client() -> Generator[HTTPClient, None, None]:
    """Abre e disponibiliza um cliente HTTP configurado para a API EOL.

    Yields:
        HTTPClient: Cliente Sidecar configurado com o nome do serviço EOL e
            sua URL-base.

    A conexão é gerenciada pelo context manager retornado por
    ``build_http_client``; seu encerramento ocorre mesmo quando uma exceção
    é levantada no bloco consumidor.
    """
    with build_http_client(
        EOL_SERVICE_NAME, base_url=SME_API_EOL_URL
    ) as client:
        yield client
