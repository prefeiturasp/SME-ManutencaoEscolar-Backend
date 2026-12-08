"""Testes do context manager do cliente HTTP EOL."""

from unittest.mock import Mock, patch

import pytest

from apps.core.constants import EOL_SERVICE_NAME
from apps.core.sidecar.eol_client import get_eol_http_client
from config.settings import SME_API_EOL_URL


@patch("apps.core.sidecar.eol_client.build_http_client")
def test_get_eol_http_client_disponibiliza_cliente(mock_build_http_client):
    """Configura o Sidecar com o nome do serviço e URL-base do EOL."""
    client = Mock()
    context_manager = mock_build_http_client.return_value
    context_manager.__enter__.return_value = client

    with get_eol_http_client() as resultado:
        assert resultado is client

    mock_build_http_client.assert_called_once_with(
        EOL_SERVICE_NAME,
        base_url=SME_API_EOL_URL,
    )
    context_manager.__exit__.assert_called_once_with(None, None, None)


@patch("apps.core.sidecar.eol_client.build_http_client")
def test_get_eol_http_client_encerra_contexto_quando_ocorre_erro(
    mock_build_http_client,
):
    """Garante a saída do context manager quando o consumidor falha."""
    client = Mock()
    context_manager = mock_build_http_client.return_value
    context_manager.__enter__.return_value = client

    with (
        pytest.raises(RuntimeError, match="erro no consumidor"),
        get_eol_http_client(),
    ):
        raise RuntimeError("erro no consumidor")

    args = context_manager.__exit__.call_args.args
    assert args[0] is RuntimeError
    assert isinstance(args[1], RuntimeError)
