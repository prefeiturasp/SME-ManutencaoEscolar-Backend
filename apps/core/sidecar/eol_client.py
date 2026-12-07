"""_summary_.

Yields:
    _type_: _description_
"""

from collections.abc import Generator
from contextlib import contextmanager

from sme_sidecar_sdk import build_http_client
from sme_sidecar_sdk.http import HTTPClient

from apps.core.constants import EOL_SERVICE_NAME
from config.settings import SME_API_EOL_URL


@contextmanager
def get_eol_http_client() -> Generator[HTTPClient, None, None]:
    """Disponibiliza um cliente HTTP configurado para a API EOL."""
    with build_http_client(
        EOL_SERVICE_NAME, base_url=SME_API_EOL_URL
    ) as client:
        yield client
