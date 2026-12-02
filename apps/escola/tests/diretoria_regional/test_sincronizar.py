"""Testes unitários para o comando de sincronização de DREs."""

from __future__ import annotations

from io import StringIO
from unittest.mock import Mock, patch

import httpx
import pytest
from django.core.management.base import CommandError

from apps.escola.management.commands.sincronizar_diretorias_regionais import (
    Command,
)
from apps.escola.models import DiretoriaRegional as Dre


class TestSincronizarDres:
    """Testes para o comando de sincronização de DREs."""

    @pytest.mark.django_db
    @patch("sme_sidecar_sdk.http.client.HTTPClient.get")
    def test_handle_sincroniza_dres_criadas_e_atualizadas(
        self, mock_get: Mock
    ) -> None:
        """Deve criar novas DREs e atualizar as existentes."""
        Dre.objects.create(codigo="123", nome="Antiga", abreviacao="DRE-01")

        mock_get.return_value = httpx.Response(
            200,
            json=[
                {"codigo": "123", "nome": "Nova", "abreviacao": "DRE-01"},
                {"codigo": "456", "nome": "Outra", "abreviacao": "DRE-02"},
            ],
        )

        command = Command()
        command.stdout = StringIO()

        with (
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_URL",
                "https://api.exemplo/",
            ),
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_TOKEN",
                "token",
            ),
        ):
            command.handle()

        dre_atualizada = Dre.objects.get(codigo="123")
        assert dre_atualizada.nome == "Nova"
        assert dre_atualizada.abreviacao == "DRE-01"

        dre_criada = Dre.objects.get(codigo="456")
        assert dre_criada.nome == "Outra"
        assert dre_criada.abreviacao == "DRE-02"

        mock_get.assert_called_once_with(
            "/abrangencia/nome-abreviacao-dres",
            headers={"x-api-eol-key": "token", "accept": "text/plain"},
        )

        assert (
            "Sincronização concluída: 1 criada(s) e 1 atualizada(s)."
            in command.stdout.getvalue()
        )

    @pytest.mark.django_db
    @patch("sme_sidecar_sdk.http.client.HTTPClient.get")
    def test_handle_ignora_registro_sem_codigo(self, mock_get: Mock) -> None:
        """Deve ignorar registros sem código e registrar um aviso."""
        mock_get.return_value = httpx.Response(
            200,
            json=[{"nome": "DRE sem código", "abreviacao": "DRE-03"}],
        )

        command = Command()
        command.stdout = StringIO()

        with (
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_URL",
                "https://api.exemplo",
            ),
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_TOKEN",
                "token",
            ),
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.logger.warning"
            ) as mock_warning,
        ):
            command.handle()

        assert Dre.objects.count() == 0
        mock_warning.assert_called_once()

    @pytest.mark.parametrize(
        ("url", "token"),
        [("", "token"), ("https://api.exemplo", "")],
    )
    def test_handle_levanta_erro_quando_configuracoes_nao_estao_definidas(
        self, url: str, token: str
    ) -> None:
        """
        Levanta CommandError.

        Lança erro quando URL ou token não estão definidos.
        """
        command = Command()

        with (
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_URL",
                url,
            ),
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_TOKEN",
                token,
            ),
            pytest.raises(
                CommandError,
                match="As variáveis SME_API_EOL_URL",
            ),
        ):
            command.handle()

    @patch("sme_sidecar_sdk.http.client.HTTPClient.get")
    def test_handle_levanta_erro_quando_requisicao_falha(
        self, mock_get: Mock
    ) -> None:
        """Deve levantar CommandError quando a requisição HTTP falha."""
        mock_get.side_effect = httpx.ConnectError(
            "falha",
            request=httpx.Request("GET", "https://api.exemplo"),
        )

        with (
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_URL",
                "https://api.exemplo",
            ),
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_TOKEN",
                "token",
            ),
            pytest.raises(CommandError, match="Erro ao consultar a API"),
        ):
            Command().handle()

    @patch("sme_sidecar_sdk.http.client.HTTPClient.get")
    def test_handle_levanta_erro_quando_api_retorna_formato_invalido(
        self, mock_get: Mock
    ) -> None:
        """Deve levantar CommandError quando a API retorna formato inválido."""
        mock_get.return_value = httpx.Response(
            200,
            json={"codigo": "123"},
        )

        with (
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_URL",
                "https://api.exemplo",
            ),
            patch(
                "apps.escola.management.commands."
                "sincronizar_diretorias_regionais.SME_API_EOL_TOKEN",
                "token",
            ),
            pytest.raises(
                CommandError,
                match="A API retornou um formato inválido",
            ),
        ):
            Command().handle()
