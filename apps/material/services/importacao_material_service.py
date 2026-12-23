"""Serviço de leitura, validação e importação de planilhas de materiais."""

import numbers
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd
from django.core.exceptions import ValidationError

from apps.core.services.anexo_service import AnexoService
from apps.material.constants import MESES, Semestre
from apps.material.repository.material_repository import MaterialRepository
from apps.usuarios.models import Usuario


class ImportacaoMaterialService:
    """Interpreta a planilha e delega a persistência ao repositório."""

    def __init__(
        self,
        repository: MaterialRepository | None = None,
        anexo_service: AnexoService | None = None,
    ) -> None:
        """Inicializa o serviço com o repositório informado ou padrão."""
        self.repository = repository or MaterialRepository()
        self.anexo_service = anexo_service or AnexoService()

    def importar(
        self,
        arquivo: Any,
        usuario: Usuario,
        ano: int | None = None,
        semestre: int | None = None,
    ) -> dict[str, Any]:
        """Valida e importa os dados de uma planilha de materiais.

        Valida o anexo, identifica as colunas e o período da planilha,
        extrai os grupos e materiais e encaminha os dados para persistência.
        O ano e o semestre podem ser informados diretamente ou obtidos
        da DATA-BASE da planilha.

        Args:
            arquivo (Any): Arquivo Excel que contém os grupos e materiais.
            usuario (Usuario): Usuário responsável pela importação.
            ano (int | None): Ano de referência informado manualmente.
            semestre (int | None): Semestre de referência informado
                manualmente.

        Raises:
            ValidationError: Quando o anexo, o período ou os dados da
                planilha são inválidos ou não podem ser importados.

        Returns:
            dict[str, Any]: Ano, semestre e quantitativos da importação.
        """
        self.anexo_service.validar_e_preparar_anexo(
            arquivo=arquivo,
            id_usuario=usuario.id if usuario is not None else None,
        )
        dataframe, periodo_planilha = self._ler_planilha(arquivo)
        ano_final = ano if ano is not None else periodo_planilha[0]
        semestre_final = (
            semestre if semestre is not None else periodo_planilha[1]
        )
        if ano_final is None or semestre_final is None:
            raise ValidationError(
                "Informe ano e semestre ou utilize uma planilha com DATA-BASE."
            )

        if not 1000 <= ano_final <= 9999:
            raise ValidationError(
                {"ano": "O ano deve possuir exatamente quatro dígitos."}
            )

        if semestre_final not in Semestre.values:
            raise ValidationError({"semestre": "O semestre deve ser 1 ou 2."})

        grupos, registros = self._extrair_registros(dataframe)
        if not registros:
            raise ValidationError(
                "A planilha não contém materiais para importar."
            )

        resultado = self.repository.importar(
            registros=registros,
            grupos=grupos,
            ano=ano_final,
            semestre=semestre_final,
            usuario=usuario,
        )
        return {
            "ano": ano_final,
            "semestre": semestre_final,
            **resultado,
        }

    def _ler_planilha(
        self,
        arquivo: Any,
    ) -> tuple[pd.DataFrame, tuple[int | None, int | None]]:
        """Lê a planilha e identifica cabeçalho, colunas e período.

        Procura a linha que contém as colunas obrigatórias, monta um
        DataFrame com os dados correspondentes e extrai a DATA-BASE.

        Args:
            arquivo (Any): Arquivo Excel enviado para importação.

        Raises:
            ValidationError: Quando o arquivo não pode ser lido ou não
                contém todas as colunas obrigatórias.

        Returns:
            tuple[pd.DataFrame, tuple[int | None, int | None]]: Dados da
                planilha e ano/semestre identificados na DATA-BASE.
        """
        try:
            planilha = pd.read_excel(arquivo, header=None, dtype=object)
        except Exception as exc:
            raise ValidationError(
                "Não foi possível ler o arquivo. Envie uma planilha Excel "
                "válida."
            ) from exc

        indices_colunas: dict[str, int] | None = None
        indice_cabecalho: int | None = None
        colunas_necessarias = {
            "codigo": "codigo",
            "descricao": "descricao",
            "unidade": "unidade",
            "custo unitario r$": "preco",
        }

        for indice, linha in planilha.iterrows():
            rotulos = {
                self._normalizar_rotulo(valor): posicao
                for posicao, valor in enumerate(linha.tolist())
                if not self._vazio(valor)
            }
            if all(rotulo in rotulos for rotulo in colunas_necessarias):
                indices_colunas = {
                    destino: rotulos[origem]
                    for origem, destino in colunas_necessarias.items()
                }
                indice_cabecalho = int(indice)
                break

        if indices_colunas is None or indice_cabecalho is None:
            raise ValidationError(
                "Não foi possível identificar as colunas obrigatórias: "
                "CÓDIGO, DESCRIÇÃO, UNIDADE e CUSTO UNITÁRIO R$."
            )

        dataframe = pd.DataFrame(
            {
                nome: planilha.iloc[indice_cabecalho + 1 :, posicao].copy()
                for nome, posicao in indices_colunas.items()
            }
        )
        dataframe.index = range(indice_cabecalho + 2, len(planilha) + 1)
        periodo = self._extrair_periodo(planilha)
        return dataframe, periodo

    def _extrair_periodo(
        self,
        planilha: pd.DataFrame,
    ) -> tuple[int | None, int | None]:
        """Obtém o ano e o semestre a partir da DATA-BASE da planilha.

        Procura uma indicação no formato DATA-BASE: MMM/AAAA e determina
        o semestre correspondente ao mês informado.

        Args:
            planilha (pd.DataFrame): Conteúdo completo da planilha Excel.

        Raises:
            ValidationError: Quando o mês informado na DATA-BASE não é válido.

        Returns:
            tuple[int | None, int | None]: Ano e semestre encontrados ou
                (None, None) quando a DATA-BASE não está presente.
        """
        for valor in planilha.to_numpy().flatten():
            if self._vazio(valor):
                continue
            texto = self._normalizar_rotulo(valor).upper()
            correspondencia = re.search(
                r"DATA-BASE:\s*([A-Z]{3})/(\d{4})",
                texto,
                re.IGNORECASE,
            )
            if not correspondencia:
                continue
            mes = MESES.get(correspondencia.group(1))
            ano = int(correspondencia.group(2))
            if mes is None:
                raise ValidationError(
                    "O mês informado na DATA-BASE é inválido."
                )
            semestre = (
                Semestre.PRIMEIRO_SEMESTRE
                if mes <= 6
                else Semestre.SEGUNDO_SEMESTRE
            )

            return ano, semestre

        return None, None

    def _extrair_registros(
        self,
        dataframe: pd.DataFrame,
    ) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
        """Extrai grupos e materiais e associa cada material ao seu grupo.

        Percorre as linhas da planilha, identifica registros de grupo e
        registra os materiais vinculados ao último grupo encontrado.

        Args:
            dataframe (pd.DataFrame): Dados tabulares após a identificação
                do cabeçalho e das colunas obrigatórias.

        Returns:
            tuple[list[dict[str, str]], list[dict[str, Any]]]: Grupos e
                materiais validados e prontos para persistência.
        """
        registros: list[dict[str, Any]] = []
        grupos: list[dict[str, str]] = []
        grupo_atual: tuple[str, str] | None = None

        grupos_encontrados: dict[str, str] = {}
        materiais_encontrados: dict[
            tuple[str, str, str], tuple[Decimal, str]
        ] = {}

        for numero_linha, linha in dataframe.iterrows():
            dados = self._validar_dados_linha(linha, numero_linha)

            if dados is None:
                continue

            codigo, nome, unidade = dados

            if not unidade:
                grupo_atual = self._registrar_grupo(
                    codigo=codigo,
                    nome=nome,
                    numero_linha=numero_linha,
                    grupos=grupos,
                    grupos_encontrados=grupos_encontrados,
                )
                continue

            self._registrar_material(
                codigo=codigo,
                nome=nome,
                unidade=unidade,
                numero_linha=numero_linha,
                grupo_atual=grupo_atual,
                registros=registros,
                materiais_encontrados=materiais_encontrados,
                preco=linha["preco"],
            )

        return grupos, registros

    @staticmethod
    def _normalizar_rotulo(valor: Any) -> str:
        """Padroniza rótulos para permitir a identificação das colunas.

        Remove acentos, normaliza espaços e converte o texto para minúsculas.

        Args:
            valor (Any): Valor encontrado no cabeçalho da planilha.

        Returns:
            str: Rótulo normalizado.
        """
        texto = unicodedata.normalize("NFKD", str(valor))
        texto = "".join(
            caractere
            for caractere in texto
            if not unicodedata.combining(caractere)
        )
        return re.sub(r"\s+", " ", texto.replace("\xa0", " ")).strip().lower()

    @staticmethod
    def _vazio(valor: Any) -> bool:
        """Verifica se um valor está vazio ou representa um valor nulo.

        Args:
            valor (Any): Valor lido da planilha.

        Returns:
            bool: True quando o valor é nulo, NaN ou contém apenas espaços.
        """
        if valor is None:
            return True
        try:
            return bool(pd.isna(valor)) or str(valor).strip() == ""
        except (TypeError, ValueError):
            return False

    def _validar_dados_linha(
        self,
        linha: pd.Series,
        numero_linha: int,
    ) -> tuple[str, str, str] | None:
        """Normaliza e valida código, descrição e unidade de uma linha.

        Linhas sem código e descrição são ignoradas. Quando apenas um desses
        campos está preenchido a importação é interrompida.

        Args:
            linha (pd.Series): Dados da linha da planilha.
            numero_linha (int): Número da linha apresentado ao usuário.

        Raises:
            ValidationError: Quando os dados obrigatórios estão incompletos
                ou excedem os limites definidos pelos modelos.

        Returns:
            tuple[str, str, str] | None: Código, descrição e unidade
                normalizados, ou None para uma linha vazia.
        """
        codigo = self._normalizar_codigo(linha["codigo"])
        nome = self._normalizar_texto(linha["descricao"])
        unidade = self._normalizar_unidade(linha["unidade"])

        if not codigo and not nome:
            return None

        if not codigo or not nome:
            raise ValidationError(
                f"A linha {numero_linha} possui código ou descrição vazio."
            )

        return codigo, nome, unidade

    def _normalizar_texto(self, valor: Any) -> str:
        """Normaliza um texto removendo espaços excedentes.

        Preserva acentos e formato do texto, substituindo espaços não
        separáveis e reduzindo sequências de espaços a um único espaço.

        Args:
            valor (Any): Valor textual lido da planilha.

        Returns:
            str: Texto normalizado ou string vazia para valores nulos.
        """
        if self._vazio(valor):
            return ""
        texto = unicodedata.normalize("NFKC", str(valor))
        return re.sub(r"\s+", " ", texto.replace("\xa0", " ")).strip()

    def _normalizar_codigo(self, valor: Any) -> str:
        """Transforma códigos numéricos do Excel para texto sem casas decimais.

        Args:
            valor (Any): Código lido da planilha.

        Returns:
            str: Código normalizado ou string vazia para valores nulos.
        """
        if self._vazio(valor):
            return ""
        if isinstance(valor, numbers.Real) and float(valor).is_integer():
            return str(int(float(valor)))
        return self._normalizar_texto(valor)

    def _normalizar_unidade(self, valor: Any) -> str:
        """Normaliza o texto da unidade de medida.

        Args:
            valor (Any): Unidade informada na planilha.

        Returns:
            str: Unidade com espaços excedentes removidos.
        """
        return self._normalizar_texto(valor)

    def _registrar_grupo(
        self,
        codigo: str,
        nome: str,
        numero_linha: int,
        grupos: list[dict[str, str]],
        grupos_encontrados: dict[str, str],
    ) -> tuple[str, str]:
        """Valida o grupo e o adiciona à lista de grupos da importação.

        Impede que o mesmo código de grupo apareça associado a descrições
        diferentes na mesma planilha.

        Args:
            codigo (str): Código identificador do grupo.
            nome (str): Nome ou descrição do grupo.
            numero_linha (int): Número da linha de origem na planilha.
            grupos (list[dict[str, str]]): Grupos já preparados para
                importação.
            grupos_encontrados (dict[str, str]): Nomes registrados por código.

        Raises:
            ValidationError: Quando o mesmo código aparece com descrições
                diferentes.

        Returns:
            tuple[str, str]: Código e nome do grupo identificado.
        """
        nome_existente = grupos_encontrados.get(codigo)

        if nome_existente is not None and nome_existente != nome:
            raise ValidationError(
                f"O grupo {codigo} possui descrições diferentes na planilha."
            )

        if codigo not in grupos_encontrados:
            grupos.append({"codigo": codigo, "nome": nome})

        grupos_encontrados[codigo] = nome

        return codigo, nome

    def _registrar_material(
        self,
        codigo: str,
        nome: str,
        unidade: str,
        numero_linha: int,
        grupo_atual: tuple[str, str] | None,
        registros: list[dict[str, Any]],
        materiais_encontrados: dict[tuple[str, str, str], tuple[Decimal, str]],
        preco: Any,
    ) -> None:
        """Valida e registra um material vinculado ao grupo atual.

        Converte o preço, verifica a unidade e impede que a mesma combinação
        de código, descrição e unidade apareça com preço ou grupo diferente.

        Args:
            codigo (str): Código identificador do material.
            nome (str): Descrição do material.
            unidade (str): Unidade de medida do material.
            numero_linha (int): Número da linha de origem na planilha.
            grupo_atual (tuple[str, str] | None): Código e nome do grupo atual.
            registros (list[dict[str, Any]]): Materiais preparados para
                importação.
            materiais_encontrados (dict[tuple[str, str, str], tuple[Decimal,
                str]]): Materiais já identificados, com preço e código do
                grupo.
            preco (Any): Valor do custo unitário informado na planilha.

        Raises:
            ValidationError: Quando não há grupo associado ou o material
                aparece com dados inconsistentes.
        """
        if grupo_atual is None:
            raise ValidationError(
                f"O material da linha {numero_linha} "
                "não possui um grupo associado."
            )

        preco_convertido = self._converter_preco(preco, numero_linha)
        chave_material = (codigo, nome, unidade)
        material_anterior = materiais_encontrados.get(chave_material)

        if material_anterior is not None:
            if material_anterior != (preco_convertido, grupo_atual[0]):
                raise ValidationError(
                    f"O material {codigo} aparece mais de uma vez "
                    "com preço ou grupo diferente."
                )
            return

        materiais_encontrados[chave_material] = (
            preco_convertido,
            grupo_atual[0],
        )

        registros.append(
            {
                "codigo": codigo,
                "nome": nome,
                "unidade_medida": unidade,
                "grupo_codigo": grupo_atual[0],
                "grupo_nome": grupo_atual[1],
                "preco": preco_convertido,
            }
        )

    def _converter_preco(self, valor: Any, numero_linha: int) -> Decimal:
        """Transforma e valida o custo unitário como Decimal.

        Aceita valores no formato numérico ou monetário brasileiro e verifica
        se o preço é finito e  não negativo.

        Args:
            valor (Any): Custo unitário lido da planilha.
            numero_linha (int): Número da linha de origem na planilha.

        Raises:
            ValidationError: Quando o preço está ausente, possui formato
                inválido ou excede os limites de precisão aceitos.

        Returns:
            Decimal: Preço convertido.
        """
        if self._vazio(valor):
            raise ValidationError(
                f"O custo unitário da linha {numero_linha} não foi informado."
            )
        texto = str(valor).strip().replace("R$", "").replace(" ", "")
        if "," in texto:
            texto = texto.replace(".", "").replace(",", ".")
        try:
            preco = Decimal(texto)
        except (InvalidOperation, ValueError) as exc:
            raise ValidationError(
                f"O custo unitário da linha {numero_linha} é inválido."
            ) from exc

        if not preco.is_finite() or preco < 0:
            raise ValidationError(
                f"O custo unitário da linha {numero_linha} é inválido."
            )
        return preco
