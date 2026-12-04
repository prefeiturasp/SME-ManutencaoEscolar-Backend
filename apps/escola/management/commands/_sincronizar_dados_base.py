"""Base para sincronização de dados de contato e endereço com o EOL.

Disponibiliza um comando Django base que consulta o endpoint de dados do EOL
(``/escolas/dados/{codigo}``), valida os registros retornados e sincroniza os
dados de contato e endereço de uma entidade (unidade educacional ou diretoria
regional) no banco de dados.

São persistidos somente os dados de contato e endereço retornados pela API:
e-mail, telefone, logradouro, número, bairro, CEP, município e UF.

Registros com informações inválidas ou ausentes são ignorados e registrados
no log, permitindo que a sincronização das demais entidades continue
normalmente.

A operação de banco de dados é executada dentro de uma transação atômica,
garantindo que as alterações realizadas durante a importação sejam
persistidas integralmente ou revertidas em caso de erro não tratado.

O prefixo ``_`` no nome do módulo impede que o Django o registre como comando.
"""

from __future__ import annotations

import time
from typing import Any

import httpx
from django.core.management.base import BaseCommand, CommandError
from django.db import models, transaction
from django.db.models import QuerySet
from sme_sidecar_sdk import CircuitOpenError, build_http_client, get_logger

from apps.core.exceptions import EmailInvalidoError, TelefoneInvalidoError
from apps.core.validacoes import validar_email, validar_telefone
from apps.escola.constants import ENDPOINT_DADOS_ESCOLA
from apps.escola.models.mixins import DadosContatoEnderecoMixin
from apps.usuarios.models.usuario import Usuario
from config.settings import SME_API_EOL_TOKEN, SME_API_EOL_URL

logger = get_logger(__name__)

CAMPOS_DADOS = (
    "email",
    "telefone",
    "logradouro",
    "numero",
    "bairro",
    "cep",
    "municipio",
    "uf",
)


class SincronizarDadosContatoEnderecoCommand(BaseCommand):
    """Sincroniza dados de contato e endereço de uma entidade com o EOL.

    Para cada registro de ``modelo``, consulta a API EOL pelo código EOL e
    cria ou atualiza o registro correspondente em ``modelo_dados``.

    Falhas relacionadas a um registro específico são registradas no log e
    não interrompem a importação dos demais. Falhas na configuração da API
    ou ausência do usuário de sincronização interrompem a execução.

    Subclasses devem definir ``modelo``, ``modelo_dados``,
    ``campo_relacionado``, ``campo_codigo_eol`` e ``descricao_entidade``.
    """

    modelo: type[models.Model]
    modelo_dados: type[DadosContatoEnderecoMixin]
    campo_relacionado: str
    campo_codigo_eol: str
    descricao_entidade: str
    mensagem_sem_registros: str

    def handle(self, *args: Any, **options: Any) -> None:
        """Executa a sincronização dos dados de contato e endereço.

        Args:
            *args (Any): Argumentos posicionais recebidos pelo Django.
            **options (Any): Opções recebidas pelo Django.

        Raises:
            CommandError: Se as configurações obrigatórias não estiverem
                definidas, se não houver registros cadastrados ou se o
                usuário de sincronização não existir.
        """
        base_url = (SME_API_EOL_URL or "").strip()
        token = (SME_API_EOL_TOKEN or "").strip()

        if not base_url or not token:
            raise CommandError(
                """As variáveis SME_API_EOL_URL
                e SME_API_EOL_TOKEN devem estar configuradas."""
            )

        headers = {
            "accept": "application/json",
            "x-api-eol-key": token,
        }

        entidades = self._listar_registros()
        if not entidades.exists():
            raise CommandError(self.mensagem_sem_registros)

        total = entidades.count()
        inicio = time.perf_counter()

        logger.info(
            f"Iniciando importação dos dados de {total} "
            f"{self.descricao_entidade}."
        )

        registros = []
        quantidade_erros = 0

        for numero, entidade in enumerate(entidades.iterator(), start=1):
            codigo_eol = self._obter_codigo_eol(entidade)
            try:
                dados = self._obter_dados_eol(
                    base_url=base_url,
                    headers=headers,
                    codigo_eol=codigo_eol,
                )

                self._validar_registro(
                    dados=dados,
                    codigo_eol=codigo_eol,
                )

                registros.append(
                    {
                        self.campo_relacionado: entidade,
                        **self._extrair_dados(dados),
                    }
                )

            except CommandError as exc:
                quantidade_erros += 1
                logger.warning(
                    f"Não foi possível importar os dados de {entidade}: {exc}"
                )

            if numero % 500 == 0 or numero == total:
                logger.info(f"{numero} de {total} registros processados.")

        quantidades = {"criados": 0, "atualizados": 0, "ignorados": 0}
        try:
            usuario = Usuario.objects.get(username="sincronizacao_eol")
        except Usuario.DoesNotExist as exc:
            raise CommandError(
                "Usuário de sincronização de dados não encontrado."
            ) from exc

        with transaction.atomic():
            for registro in registros:
                resultado = self._salvar_registro(registro, usuario)
                quantidades[resultado["status"]] += 1

        tempo_execucao = (time.perf_counter() - inicio) / 60

        logger.info(
            f"Importação concluída em {tempo_execucao:.2f} minutos:\n"
            f"{quantidades['criados']} criados\n"
            f"{quantidades['atualizados']} atualizados\n"
            f"{quantidades['ignorados']} não atualizados\n"
            f"{quantidade_erros} com erros."
        )

    def _listar_registros(self) -> QuerySet[models.Model]:
        """Retorna as entidades cujos dados serão sincronizados.

        Returns:
            QuerySet[models.Model]: Registros cadastrados de ``modelo``.
        """
        return self.modelo._default_manager.all()

    def _obter_codigo_eol(self, entidade: models.Model) -> str:
        """Retorna o código EOL usado na consulta à API.

        Args:
            entidade (models.Model): Entidade a sincronizar.

        Returns:
            str: Código EOL da entidade.
        """
        return str(getattr(entidade, self.campo_codigo_eol))

    def _salvar_registro(
        self, registro: dict[str, Any], usuario: Usuario
    ) -> dict[str, Any]:
        """Cria ou atualiza os dados de contato e endereço de uma entidade.

        Quando os dados já existem, só são atualizados se a última alteração
        tiver sido feita pelo próprio usuário de sincronização ou se ainda não
        houver usuário responsável pela atualização.

        Args:
            registro (dict[str, Any]): Entidade, em ``campo_relacionado``, e
                seus dados de contato e endereço normalizados.
            usuario (Usuario): Usuário responsável pela sincronização.

        Returns:
            dict[str, Any]: ``{"status": "criados"}`` quando os dados são
            criados, ``{"status": "atualizados"}`` quando são atualizados ou
            ``{"status": "ignorados"}`` quando a última alteração foi feita
            por outro usuário.
        """
        entidade = registro[self.campo_relacionado]
        valores = {campo: registro[campo] for campo in CAMPOS_DADOS}
        dados, foi_criado = self.modelo_dados.objects.get_or_create(
            **{self.campo_relacionado: entidade},
            defaults=valores,
        )
        if foi_criado:
            return {"status": "criados"}

        if not (
            dados.atualizado_por is None or dados.atualizado_por == usuario
        ):
            logger.info(
                f"Dados de {entidade} não atualizados: última alteração "
                f"realizada pelo usuário {dados.atualizado_por.username}."
            )
            return {"status": "ignorados"}

        for campo, valor in valores.items():
            setattr(dados, campo, valor)
        dados.atualizado_por = usuario
        dados.save()

        return {"status": "atualizados"}

    @staticmethod
    def _obter_dados_eol(
        base_url: str,
        headers: dict[str, str],
        codigo_eol: str,
    ) -> dict[str, Any]:
        """Consulta os dados de contato e endereço na API EOL.

        Args:
            base_url (str): URL base da API EOL.
            headers (dict[str, str]): Cabeçalhos utilizados na requisição HTTP.
            codigo_eol (str): Código EOL da entidade.

        Raises:
            CommandError:
                - Se ocorrer um erro durante a comunicação com a API.
                - Se a API retornar um status HTTP diferente de 200.
                - Se a API retornar um JSON inválido.
                - Se a API não retornar um objeto JSON.

        Returns:
            dict[str, Any]: Dados retornados pela API EOL.
        """
        endpoint = ENDPOINT_DADOS_ESCOLA.format(
            codigo_escola=codigo_eol,
        )

        try:
            with build_http_client(
                "sme-api-eol",
                base_url=base_url,
            ) as client:
                response = client.get(
                    endpoint,
                    headers=headers,
                )

        except httpx.HTTPStatusError as exc:
            raise CommandError(
                f"API retornou HTTP {exc.response.status_code} "
                f"para a unidade {codigo_eol}."
            ) from exc

        except (httpx.HTTPError, CircuitOpenError) as exc:
            raise CommandError(
                f"Erro ao consultar a unidade {codigo_eol}: {exc}"
            ) from exc

        if response.status_code != 200:
            raise CommandError(
                f"API retornou HTTP {response.status_code} "
                f"para o código {codigo_eol}."
            )

        try:
            payload = response.json()
        except ValueError as exc:
            raise CommandError(
                f"A API retornou JSON inválido para o código {codigo_eol}."
            ) from exc

        if not isinstance(payload, dict):
            raise CommandError(
                f"A API deveria retornar um objeto para o código {codigo_eol}."
            )

        return payload

    @staticmethod
    def _validar_registro(
        dados: Any,
        codigo_eol: str,
    ) -> None:
        """Valida a estrutura e os tipos dos dados retornados pela API.

        Os campos textuais podem receber ``None``, pois essa condição é
        tratada posteriormente durante a normalização dos dados. O CEP
        pode ser retornado pela API como número inteiro ou como string.

        Args:
            dados (Any): Registro retornado pelo EOL.
            codigo_eol (str): Código EOL da entidade.

        Raises:
            CommandError:
                - Se o registro não for um objeto.
                - Se algum campo obrigatório estiver ausente.
                - Se algum campo textual possuir tipo inválido.
                - Se o CEP possuir tipo diferente de string ou inteiro.
        """
        if not isinstance(dados, dict):
            raise CommandError(
                f"Registro inválido para o código {codigo_eol}: "
                "esperado um objeto."
            )

        campos_obrigatorios = (
            "email",
            "telefone",
            "tipoLogradouro",
            "logradouro",
            "numero",
            "bairro",
            "cep",
            "municipio",
            "uf",
        )

        campos_ausentes = [
            campo for campo in campos_obrigatorios if campo not in dados
        ]

        if campos_ausentes:
            raise CommandError(
                f"Registro inválido para o código {codigo_eol}. "
                "Campos ausentes: " + ", ".join(campos_ausentes)
            )

        campos_string = (
            "email",
            "telefone",
            "tipoLogradouro",
            "logradouro",
            "numero",
            "bairro",
            "municipio",
            "uf",
        )

        for campo in campos_string:
            valor = dados[campo]

            if valor is not None and not isinstance(valor, str):
                raise CommandError(
                    f"Campo '{campo}' inválido para o código "
                    f"{codigo_eol}: {valor!r}."
                )

        cep = dados["cep"]

        if cep is not None and not isinstance(cep, (str | int)):
            raise CommandError(
                f"Campo 'cep' inválido para o código {codigo_eol}: {cep!r}."
            )

    def _extrair_dados(
        self,
        dados: dict[str, Any],
    ) -> dict[str, Any]:
        """Extrai e normaliza os dados que serão persistidos.

        O logradouro é formado pela combinação do tipo de logradouro com o
        nome do logradouro. O CEP é convertido para string com zeros à
        esquerda quando necessário e a UF é convertida para maiúsculas.

        Args:
            dados (dict[str, Any]): Dados retornados pela API EOL.

        Returns:
            dict[str, Any]: Dados de contato e endereço normalizados.
        """
        tipo_logradouro = self._normalizar_string(dados.get("tipoLogradouro"))
        logradouro = self._normalizar_string(dados.get("logradouro"))

        return {
            "email": self._normalizar_email(dados.get("email")),
            "telefone": self._normalizar_telefone(dados.get("telefone")),
            "logradouro": f"{tipo_logradouro.upper()} {logradouro}",
            "numero": self._normalizar_string(dados.get("numero")),
            "bairro": self._normalizar_string(dados.get("bairro")),
            "cep": self._normalizar_cep(dados.get("cep")),
            "municipio": self._normalizar_string(dados.get("municipio")),
            "uf": self._normalizar_string(dados.get("uf")).upper(),
        }

    @staticmethod
    def _normalizar_string(valor: Any) -> str:
        """Normaliza um valor textual para persistência.

        Args:
            valor (Any): Valor recebido da API EOL.

        Returns:
            str: Valor sem espaços nas extremidades ou string vazia quando o
                valor não for uma string.
        """
        if not isinstance(valor, str):
            return ""

        return valor.strip()

    @staticmethod
    def _normalizar_cep(valor: Any) -> str:
        """Normaliza o CEP para armazenamento como texto.

        Args:
            valor (Any): CEP retornado pela API EOL.

        Returns:
            str: CEP normalizado com até oito dígitos ou string vazia quando
                o valor não for informado ou possuir tipo inválido.
        """
        if isinstance(valor, int):
            return str(valor).zfill(8)

        if isinstance(valor, str):
            return valor.strip()

        return ""

    @staticmethod
    def _normalizar_telefone(valor: Any) -> str:
        """Normaliza um telefone para armazenamento.

        O telefone deve possuir oito ou nove dígitos. Para valores válidos,
        adiciona o DDD 11 como prefixo.

        Args:
            valor (Any): Telefone retornado pela API EOL.

        Returns:
            str: Telefone normalizado com o DDD 11 ou string vazia.
        """
        if not isinstance(valor, str | int):
            return ""

        telefone = str(valor).strip().lower()

        if len(telefone) not in (8, 9):
            return ""

        telefone = f"11{telefone}"

        try:
            validar_telefone(telefone)
        except TelefoneInvalidoError:
            return ""

        return telefone

    @staticmethod
    def _normalizar_email(valor: Any) -> str:
        """Normaliza e valida um endereço de e-mail.

        Args:
            valor (Any): E-mail retornado pela API EOL.

        Returns:
            str: E-mail normalizado ou string vazia quando inválido.
        """
        if not isinstance(valor, str):
            return ""

        email = valor.strip().lower()

        try:
            validar_email(email)
        except EmailInvalidoError:
            return ""

        return email
