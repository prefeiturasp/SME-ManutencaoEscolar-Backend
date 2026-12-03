from unittest.mock import Mock, patch

import httpx
import pytest

from apps.core.exceptions import FalhaAutenticacaoError, SmeIntegracaoError
from apps.core.repository.autenticacao_eol_repository import ApiEOLRepository

URL = "https://teste"


class TestApiEOLRepository:
    """Testes para a classe ApiEOLRepository."""

    URL = "https://api.exemplo/api/autenticacao"
    HEADERS = {
        "accept": "application/json",
        "x-api-eol-key": "fake-token",
        "Content-Type": "application/json-patch+json",
    }
    DATA = '{"login": "1234567", "senha": "senha123"}'

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_post_realiza_requisicao_com_parametros_corretos(
        self, mock_request
    ):
        """Deve realizar POST com os parâmetros corretos."""
        mock_response = httpx.Response(200)
        mock_request.return_value = mock_response

        resultado = ApiEOLRepository.post(
            url=self.URL,
            headers=self.HEADERS,
            data=self.DATA,
        )

        assert resultado == mock_response

        mock_request.assert_called_once_with(
            "POST",
            self.URL,
            headers=self.HEADERS,
            content=self.DATA,
        )

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_post_retorna_response_do_servico(self, mock_post):
        """Deve retornar o objeto Response da biblioteca httpx."""
        mock_response = httpx.Response(200)
        mock_post.return_value = mock_response

        resultado = ApiEOLRepository.post(
            url=self.URL, headers=self.HEADERS, data=self.DATA
        )

        assert resultado.status_code == 200
        assert isinstance(resultado, httpx.Response)

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_post_sem_conteudo_nao_envia_content(self, mock_request):
        """Deve realizar POST sem incluir content quando data for None."""
        response = httpx.Response(200)
        mock_request.return_value = response

        resultado = ApiEOLRepository.post(
            url=self.URL,
            headers=self.HEADERS,
            data=None,
        )

        assert resultado is response
        mock_request.assert_called_once_with(
            "POST",
            self.URL,
            headers=self.HEADERS,
        )

    @patch.object(ApiEOLRepository, "post")
    def test_autentica_usuario_chama_metodo_post(self, mock_post):
        """Deve delegar a chamada de autenticação para o método post."""
        mock_response = httpx.Response(
            200,
            json={"token": "fake-token"},
        )
        mock_post.return_value = mock_response

        resultado = ApiEOLRepository.autentica_usuario(
            url=self.URL,
            headers=self.HEADERS,
            data=self.DATA,
        )

        assert resultado == {"token": "fake-token"}

        mock_post.assert_called_once_with(
            self.URL,
            headers=self.HEADERS,
            data=self.DATA,
        )

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_usuario_existe_realiza_requisicao_com_arquivos(
        self, mock_request
    ):
        """Deve realizar POST multipart para verificar usuário."""
        mock_response = httpx.Response(200)
        mock_request.return_value = mock_response

        files = {"usuario": (None, "1234567")}

        resultado = ApiEOLRepository.usuario_existe(
            url=self.URL,
            headers=self.HEADERS,
            files=files,
        )

        assert resultado == mock_response

        mock_request.assert_called_once_with(
            "POST",
            self.URL,
            headers=self.HEADERS,
            files=files,
        )

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_post_converte_erro_de_comunicacao(self, mock_request):
        """Deve converter erros HTTP em erro de integração."""
        mock_request.side_effect = httpx.ConnectError(
            "Falha na conexão",
            request=httpx.Request("POST", self.URL),
        )

        with pytest.raises(
            SmeIntegracaoError,
            match="Erro de comunicação com o serviço EOL",
        ):
            ApiEOLRepository.post(
                url=self.URL,
                headers=self.HEADERS,
                data=self.DATA,
            )

    @patch(
        "apps.core.repository.autenticacao_eol_repository.build_http_client"
    )
    def test_post_com_timeout_padrao_de_10_segundos(self, mock_build_client):
        """Deve configurar timeout de 10 segundos no cliente HTTP."""
        client = mock_build_client.return_value.__enter__.return_value
        client.request.return_value = httpx.Response(200)

        ApiEOLRepository.post(
            url=self.URL,
            headers=self.HEADERS,
            data=self.DATA,
        )

        settings = mock_build_client.call_args.kwargs["settings"]

        assert settings.timeout_enabled is True
        assert settings.timeout_seconds == pytest.approx(10.0)

    @patch(
        "apps.core.repository.autenticacao_eol_repository.build_http_client"
    )
    def test_usuario_existe_com_timeout_padrao_de_10_segundos(
        self, mock_build_client
    ):
        """Deve configurar timeout de 10 segundos na verificação de usuário."""
        client = mock_build_client.return_value.__enter__.return_value
        client.request.return_value = httpx.Response(200)

        files = {"usuario": (None, "1234567")}

        ApiEOLRepository.usuario_existe(
            url=self.URL,
            headers=self.HEADERS,
            files=files,
        )

        settings = mock_build_client.call_args.kwargs["settings"]

        assert settings.timeout_enabled is True
        assert settings.timeout_seconds == pytest.approx(10.0)

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_post_erro_de_conexao(self, mock_post):
        """Deve converter ConnectError em erro de integração."""
        mock_post.side_effect = httpx.ConnectError(
            "Falha na conexão",
            request=httpx.Request("POST", self.URL),
        )

        with pytest.raises(
            SmeIntegracaoError,
            match="Erro de comunicação com o serviço EOL",
        ) as exc_info:
            ApiEOLRepository.post(
                url=self.URL, headers=self.HEADERS, data=self.DATA
            )

        assert isinstance(exc_info.value.__cause__, httpx.ConnectError)

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_get(self, mock_request):
        """Deve realizar uma requisição GET."""
        response = httpx.Response(200)
        mock_request.return_value = response

        resultado = ApiEOLRepository.get(
            url=URL,
            headers={"Authorization": "Bearer token"},
        )

        assert resultado is response

        mock_request.assert_called_once_with(
            "GET",
            URL,
            headers={"Authorization": "Bearer token"},
        )

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_get_retorna_response_quando_ocorre_http_status_error(
        self, mock_request
    ):
        """Deve retornar a resposta associada ao HTTPStatusError."""
        request = httpx.Request("GET", self.URL)
        response = httpx.Response(503, request=request)
        mock_request.side_effect = httpx.HTTPStatusError(
            "Service Unavailable",
            request=request,
            response=response,
        )

        resultado = ApiEOLRepository.get(
            url=self.URL,
            headers=self.HEADERS,
        )

        assert resultado is response

    @patch.object(ApiEOLRepository, "get")
    def test_buscar_cargos(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.json.return_value = [{"cargoBase": "Diretor"}]

        mock_get.return_value = response

        resultado = ApiEOLRepository.buscar_cargos(
            url=URL,
            headers={},
        )

        assert resultado == [{"cargoBase": "Diretor"}]

        mock_get.assert_called_once_with(
            url=URL,
            headers={},
        )

        response.json.assert_called_once()

    @patch.object(ApiEOLRepository, "get")
    def test_buscar_cargos_erro(self, mock_get):
        response = Mock()
        response.status_code = 500
        response.text = "Erro interno"

        mock_get.return_value = response

        with pytest.raises(
            SmeIntegracaoError,
            match="Erro ao consultar cargos do servidor",
        ):
            ApiEOLRepository.buscar_cargos(
                url=URL,
                headers={},
            )

        mock_get.assert_called_once_with(
            url=URL,
            headers={},
        )

    @patch.object(ApiEOLRepository, "get")
    def test_obter_dados_usuario(self, mock_get):
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"nome": "João"}

        mock_get.return_value = response

        resultado = ApiEOLRepository.obter_dados_usuarios(
            url=URL,
            headers={},
        )

        assert resultado == {"nome": "João"}

        mock_get.assert_called_once_with(
            url=URL,
            headers={},
        )

        response.json.assert_called_once()

    @patch.object(ApiEOLRepository, "get")
    def test_obter_dados_usuario_erro(self, mock_get):
        response = Mock()
        response.status_code = 500
        response.text = "Erro interno"

        mock_get.return_value = response

        with pytest.raises(
            SmeIntegracaoError,
            match="Erro ao consultar dados do servidor",
        ):
            ApiEOLRepository.obter_dados_usuarios(
                url=URL,
                headers={},
            )

    def test_tratar_resposta_200(self):
        response = httpx.Response(
            200,
            json={"ok": True},
        )

        resultado = ApiEOLRepository._tratar_resposta(response)

        assert resultado == {"ok": True}

    def test_tratar_resposta_401(self):
        response = httpx.Response(401)

        with pytest.raises(FalhaAutenticacaoError):
            ApiEOLRepository._tratar_resposta(response)

    def test_tratar_resposta_429(self):
        response = httpx.Response(429)

        with pytest.raises(SmeIntegracaoError):
            ApiEOLRepository._tratar_resposta(response)

    def test_tratar_resposta_500(self):
        response = httpx.Response(
            500,
            text="Erro",
        )

        with pytest.raises(SmeIntegracaoError):
            ApiEOLRepository._tratar_resposta(response)

    def test_tratar_resposta_json_invalido(self):
        response = httpx.Response(
            200,
            content=b"JSON invalido",
        )

        with pytest.raises(SmeIntegracaoError):
            ApiEOLRepository._tratar_resposta(response)

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_alterar_senha_realiza_requisicao_com_parametros_corretos(
        self, mock_post
    ):
        """Deve realizar requisição POST com URL, headers, files e timeout."""
        mock_response = httpx.Response(
            200,
            request=httpx.Request("POST", self.URL),
        )
        mock_post.return_value = mock_response

        files = {
            "Usuario": (None, "1234567"),
            "Senha": (None, "nova-senha"),
        }

        ApiEOLRepository.alterar_senha(
            url=self.URL,
            headers=self.HEADERS,
            files=files,
        )
        mock_post.assert_called_once_with(
            "POST",
            self.URL,
            headers=self.HEADERS,
            files=files,
        )

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_alterar_senha_falha_autenticacao(self, mock_post):
        """Deve lançar erro quando a API retornar status 401."""
        mock_response = httpx.Response(
            401,
            text="Usuário ou senha incorretos.",
            request=httpx.Request("POST", self.URL),
        )
        mock_post.return_value = mock_response

        files = {
            "Usuario": (None, "1234567"),
            "Senha": (None, "nova-senha"),
        }

        with pytest.raises(
            FalhaAutenticacaoError,
            match="Usuário ou senha incorretos.",
        ):
            ApiEOLRepository.alterar_senha(
                url=self.URL,
                headers=self.HEADERS,
                files=files,
            )

        mock_post.assert_called_once_with(
            "POST",
            self.URL,
            headers=self.HEADERS,
            files=files,
        )

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_alterar_senha_erro_comunicacao(self, mock_post):
        """Deve lançar erro quando a requisição falhar por comunicação."""
        mock_post.side_effect = httpx.ConnectError(
            "Falha na conexão",
            request=httpx.Request("POST", self.URL),
        )

        files = {
            "Usuario": (None, "1234567"),
            "Senha": (None, "nova-senha"),
        }

        with pytest.raises(
            SmeIntegracaoError,
            match="Erro de comunicação ao alterar a senha no servidor.",
        ):
            ApiEOLRepository.alterar_senha(
                url=self.URL,
                headers=self.HEADERS,
                files=files,
            )

        mock_post.assert_called_once_with(
            "POST",
            self.URL,
            headers=self.HEADERS,
            files=files,
        )

    @patch("sme_sidecar_sdk.http.client.HTTPClient.request")
    def test_alterar_senha_erro_integracao(self, mock_post):
        """Deve lançar erro quando a API retornar status 5xx."""
        mock_response = httpx.Response(
            500,
            text="Erro interno",
            request=httpx.Request("POST", self.URL),
        )
        mock_post.return_value = mock_response

        files = {
            "Usuario": (None, "1234567"),
            "Senha": (None, "nova-senha"),
        }

        with pytest.raises(
            SmeIntegracaoError,
            match="Erro ao alterar a senha no servidor.",
        ):
            ApiEOLRepository.alterar_senha(
                url=self.URL,
                headers=self.HEADERS,
                files=files,
            )

        mock_post.assert_called_once_with(
            "POST",
            self.URL,
            headers=self.HEADERS,
            files=files,
        )


class TestApiEOLRepositoryIntegracao:
    """Testes que verificam a integração entre os métodos."""

    def test_metodo_post_aceita_parametros_nomeados(self):
        """Os parâmetros devem ser passados como keyword arguments."""
        import inspect

        assinatura = inspect.signature(ApiEOLRepository.post)
        parametros = list(assinatura.parameters.keys())

        assert "url" in parametros
        assert "headers" in parametros
        assert "data" in parametros
