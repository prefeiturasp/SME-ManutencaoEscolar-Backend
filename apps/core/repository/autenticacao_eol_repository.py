"""Repositório responsável pelo acesso aos dados da aplicação EOL.

Este módulo centraliza as requisições HTTP realizadas pela aplicação ao
serviço EOL, incluindo autenticação, consulta de usuários e cargos,
verificação de existência de usuários e alteração de senha.

As operações de comunicação utilizam um timeout fixo de 10 segundos.
"""

from typing import Any

import httpx
from rest_framework import status
from sme_sidecar_sdk import (
    CircuitOpenError,
    build_http_client,
    get_logger,
    get_settings,
)

from apps.core.exceptions import FalhaAutenticacaoError, SmeIntegracaoError

logger = get_logger(__name__)


class ApiEOLRepository:
    """Centraliza a comunicação HTTP com o serviço EOL.

    O repositório encapsula as chamadas realizadas à API do EOL e concentra o
    tratamento das respostas HTTP relacionadas à integração. As operações
    disponibilizadas incluem:

        * autenticação de usuários;
        * consulta de cargos;
        * consulta de dados de usuários;
        * verificação da existência de usuários;
        * alteração de senha.

    As requisições HTTP possuem timeout de 10 segundos.
    """

    @classmethod
    def post(
        cls, url: str, headers: dict[str, str], data: str | None
    ) -> httpx.Response:
        """
        Realiza uma requisição HTTP POST ao serviço EOL.

        Args:
            url (str): URL completa do endpoint do serviço EOL.
            headers (dict[str, str]): Cabeçalhos HTTP enviados na requisição.
            data (str | None): Corpo da requisição serializado em JSON.

        Returns:
            httpx.Response: Resposta HTTP retornada pelo serviço
                EOL.
        """
        kwargs = {}
        if data is not None:
            kwargs["content"] = data

        return cls._request(
            "POST",
            url,
            headers,
            **kwargs,
        )

    @classmethod
    def get(cls, url: str, headers: dict[str, str]) -> httpx.Response:
        """
        Realiza uma requisição HTTP GET ao serviço EOL.

        Args:
            url (str): URL completa do endpoint do serviço EOL.
            headers (dict[str, str]): Cabeçalhos HTTP enviados na requisição.

        Returns:
            httpx.Response: Resposta HTTP retornada pelo serviço
                EOL.
        """
        return cls._request(
            "GET",
            url,
            headers,
        )

    @classmethod
    def autentica_usuario(
        cls, url: str, headers: dict[str, str], data: str
    ) -> dict:
        """Autentica um usuário por meio da API do EOL.

        Realiza uma requisição POST para o endpoint de autenticação e delega o
        tratamento da resposta ao método :meth:`_tratar_resposta`.

        Args:
            url (str): URL do endpoint de autenticação.
            headers (dict[str, str]): Cabeçalhos HTTP necessários para
                autenticação.
            data (str): Corpo da requisição contendo os dados de autenticação,
                serializado conforme o formato esperado pela API.

        Returns:
            dict: Dados retornados pela API após uma autenticação bem-sucedida.

        Raises:
            FalhaAutenticacaoError: Se as credenciais forem inválidas
                (HTTP 401).
            SmeIntegracaoError: Se a API retornar HTTP 429, outro status HTTP
                de erro ou uma resposta JSON inválida.
        """
        response = cls.post(url, headers=headers, data=data)
        return cls._tratar_resposta(response)

    @classmethod
    def usuario_existe(
        cls,
        url: str,
        headers: dict[str, str],
        files: dict[str, tuple[None, str]],
    ) -> httpx.Response:
        """Consulta a API do EOL para verificar a existência de um usuário.

        Realiza uma requisição POST enviando os dados por meio do parâmetro
        ``files``, conforme o formato esperado pelo endpoint utilizado.

        Args:
            url (str): URL do endpoint responsável pela consulta.
            headers (dict[str, str]): Cabeçalhos HTTP enviados na requisição.
            files (dict[str, tuple[None, str]]): Dados enviados na requisição
                multipart/form-data.

        Returns:
            httpx.Response: Resposta HTTP retornada pela API do EOL.
        """
        return cls._request(
            "POST",
            url,
            headers,
            files=files,
        )

    @classmethod
    def buscar_cargos(cls, url: str, headers: dict[str, str]) -> list:
        """
        Consulta a API do EOL para obter a lista de cargos disponíveis.

        Realiza uma requisição HTTP GET para o endpoint informado e retorna
        o conteúdo da resposta em formato JSON. Caso a API retorne um status
        diferente de HTTP 200 (OK), registra o erro em log e lança uma
        exceção de integração.

        Args:
            url (str):  URL do endpoint da API do EOL responsável pela
                consulta dos cargos.
            headers (dict[str, str]):  Cabeçalhos HTTP necessários para
                autenticação e acesso
            à API.

        Raises:
            SmeIntegracaoError: Caso a API do EOL retorne um status diferente
            de HTTP 200 (OK).

        Returns:
            list: Conteúdo da resposta da API convertido para uma lista.
        """
        response = cls.get(url=url, headers=headers)

        if response.status_code != status.HTTP_200_OK:
            logger.error(
                "Erro ao consultar cargos. Status: %s | Body: %s",
                response.status_code,
                response.text,
            )
            raise SmeIntegracaoError("Erro ao consultar cargos do servidor")
        dados: list = response.json()
        return dados

    @staticmethod
    def _tratar_resposta(response: httpx.Response) -> dict[str, Any]:
        """
        Processa a resposta retornada pelo serviço de autenticação EOL.

        Centraliza o tratamento dos principais cenários de resposta da API de
        autenticação:

        * HTTP 401: credenciais inválidas;
        * HTTP 429: limite de tentativas excedido;
        * demais respostas HTTP de erro: falha na integração;
        * resposta HTTP bem-sucedida com JSON inválido: resposta inválida do
        serviço.

        Args:
            response (httpx.Response): Resposta HTTP retornada pela API.
            login (object): Login utilizado na tentativa de autenticação.

        Raises:
            FalhaAutenticacaoError:  Quando as credenciais informadas são
                inválidas (HTTP 401).
            SmeIntegracaoError: Quando o limite de tentativas é excedido
                (HTTP 429), ocorre qualquer outro erro retornado pela API ou
                a resposta possui formato inválido.

        Returns:
            dict[str, Any]: Conteúdo da resposta convertido para dicionário.
        """
        if response.status_code == status.HTTP_401_UNAUTHORIZED:
            logger.warning("Credenciais inválidas")
            raise FalhaAutenticacaoError(
                "Não foi possível autenticar o usuário. Verifique o login e "
                "a senha informados."
            )

        if response.status_code == status.HTTP_429_TOO_MANY_REQUESTS:
            logger.warning("Rate limit atingido")
            raise SmeIntegracaoError(
                "Foram realizadas muitas tentativas de autenticação. Aguarde "
                "alguns minutos antes de tentar novamente."
            )

        if not response.is_success:
            logger.error(
                "Erro HTTP %s ao autenticar. Resposta: %s",
                response.status_code,
                response.text[:200],
            )
            raise SmeIntegracaoError(
                "Não foi possível concluir a autenticação no momento."
            )

        try:
            response_data: dict[str, Any] = response.json()
        except ValueError as err:
            logger.exception(
                "Resposta inválida do EOL: %s",
                str(err),
            )
            raise SmeIntegracaoError(
                "O serviço de autenticação retornou uma resposta inválida."
            ) from err

        return response_data

    @classmethod
    def obter_dados_usuarios(
        cls, url: str, headers: dict[str, str]
    ) -> dict[str, str]:
        """Consulta a API do EOL para obter os dados de um usuário.

        Realiza uma requisição HTTP GET para o endpoint informado e retorna
        o conteúdo da resposta em formato JSON. Caso a API retorne um status
        diferente de HTTP 200 (OK), registra o erro em log e lança uma
        exceção de integração.

        Args:
            url (str):  URL do endpoint da API do EOL responsável pela
                consulta dos dados do usuário.
            headers (dict[str, str]): Cabeçalhos HTTP necessários para
                autenticação e acesso à API.

        Raises:
            SmeIntegracaoError: Caso a API do EOL retorne um status diferente
            de HTTP 200 (OK).

        Returns:
            dict[str, str]: Dados do usuário retornados pela API.
        """
        response = cls.get(url=url, headers=headers)

        if response.status_code != status.HTTP_200_OK:
            logger.error(
                "Erro ao consultar dados. Status: %s | Body: %s",
                response.status_code,
                response.text,
            )
            raise SmeIntegracaoError("Erro ao consultar dados do servidor")
        dados: dict = response.json()
        return dados

    @classmethod
    def alterar_senha(
        cls,
        url: str,
        headers: dict[str, str],
        files: dict[str, tuple[None, str]],
    ) -> None:
        """Altera a senha do usuário por meio da API de integração.

        Realiza uma requisição HTTP POST para o endpoint informado, enviando
        os cabeçalhos e os dados da alteração de senha no formato
        multipart/form-data

        Args:
            url (str): URL do endpoint responsável pela alteração da senha.
            headers (dict[str, str]): Cabeçalhos HTTP utilizados na requisição.
            files (dict[str, tuple[None, str]]): Dados enviados na requisição
            multipart/form-data, contendo as informações necessárias para
            alteração da senha.

        Raises:
            FalhaAutenticacaoError: Levantada quando a API retorna HTTP 401,
                indicando falha na autenticação ou credenciais inválidas.
            SmeIntegracaoError: Levantada quando a API retorna um erro HTTP
                5xx, indicando uma falha no servidor da integração.
        """
        try:
            response = cls._request(
                "POST",
                url,
                headers,
                files=files,
            )
        except SmeIntegracaoError as exc:
            raise SmeIntegracaoError(
                "Erro de comunicação ao alterar a senha no servidor."
            ) from exc
        if response.status_code == status.HTTP_401_UNAUTHORIZED:
            raise FalhaAutenticacaoError(str(response.text))

        if response.status_code >= status.HTTP_500_INTERNAL_SERVER_ERROR:
            logger.error(
                "Erro HTTP %s ao alterar a senha no CoreSSO.",
                response.status_code,
            )
            raise SmeIntegracaoError("Erro ao alterar a senha no servidor.")

    @staticmethod
    def _request(
        metodo: str,
        url: str,
        headers: dict[str, str],
        **kwargs: Any,
    ) -> httpx.Response:
        """Executa uma requisição HTTP utilizando o SME Sidecar SDK.

        Cria um cliente HTTP configurado para a integração com o serviço EOL,
        com timeout de 10 segundos e suporte ao redirecionamento de
        requisições.

        Args:
            metodo (str): Método HTTP utilizado na requisição, como GET ou
                POST.
            url (str): URL do endpoint que será chamado.
            headers (dict[str, str]): Cabeçalhos HTTP enviados na requisição.
            **kwargs (Any): Argumentos adicionais encaminhados ao método
                ``client.request()``, como dados, parâmetros ou arquivos.

        Returns:
            httpx.Response: Resposta HTTP recebida do serviço EOL. Caso o SDK
                lance uma exceção ``httpx.HTTPStatusError``, retorna a resposta
                associada à exceção para permitir que o chamador trate o status
                HTTP.

        Raises:
            SmeIntegracaoError: Quando ocorre uma falha de comunicação HTTP ou
                quando o circuito de proteção da integração está aberto.
        """
        settings = get_settings().model_copy(
            update={
                "timeout_enabled": True,
                "timeout_seconds": 10.0,
            }
        )

        try:
            with build_http_client(
                "sme-api-eol",
                settings=settings,
                follow_redirects=True,
            ) as client:
                return client.request(
                    metodo,
                    url,
                    headers=headers,
                    **kwargs,
                )

        except httpx.HTTPStatusError as exc:
            return exc.response

        except (httpx.HTTPError, CircuitOpenError) as exc:
            logger.exception(
                "Falha de comunicação com o serviço EOL. Método HTTP: %s.",
                metodo,
            )
            raise SmeIntegracaoError(
                "Erro de comunicação com o serviço EOL."
            ) from exc
