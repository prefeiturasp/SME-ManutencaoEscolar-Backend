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
        """Lê a planilha, identifica o período e persiste seus registros.

        Args:
            arquivo (Any): _description_
            usuario (Usuario): _description_
            ano (int | None, optional): _description_. Defaults to None.
            semestre (int | None, optional): _description_. Defaults to None.

        Raises:
            ValidationError: _description_
            ValidationError: _description_
            ValidationError: _description_
            ValidationError: _description_

        Returns:
            dict[str, Any]: _description_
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
        """Localiza o cabeçalho, as colunas e a data-base do Excel.

        Args:
            arquivo (Any): _description_

        Raises:
            ValidationError: _description_
            ValidationError: _description_

        Returns:
            tuple[pd.DataFrame, tuple[int | None, int | None]]: _description_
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
        """Obtém ano e semestre a partir da célula DATA-BASE da planilha.

        Args:
            planilha (pd.DataFrame): _description_

        Raises:
            ValidationError: _description_

        Returns:
            tuple[int | None, int | None]: _description_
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
        """Separa grupos e materiais e associa cada material ao grupo atual.

        Args:
            dataframe (pd.DataFrame): _description_

        Returns:
            tuple[list[dict[str, str]], list[dict[str, Any]]]: _description_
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
        """Normaliza rótulos removendo acentos e espaços inconsistentes.

        Args:
            valor (Any): _description_

        Returns:
            str: _description_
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
        """Verifica valores vazios, nulos ou NaN retornados pelo Pandas.

        Args:
            valor (Any): _description_

        Returns:
            bool: _description_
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
        """Normaliza e valida os dados básicos de uma linha da planilha.

        Args:
            linha (pd.Series): _description_
            numero_linha (int): _description_

        Raises:
            ValidationError: _description_
            ValidationError: _description_

        Returns:
            tuple[str, str, str] | None: _description_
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
        """Normaliza descrições sem alterar seu conteúdo textual.

        Args:
            valor (Any): _description_

        Returns:
            str: _description_
        """
        if self._vazio(valor):
            return ""
        texto = unicodedata.normalize("NFKC", str(valor))
        return re.sub(r"\s+", " ", texto.replace("\xa0", " ")).strip()

    def _normalizar_codigo(self, valor: Any) -> str:
        """Ajusta códigos numéricos do Excel para texto sem sufixo decimal.

        Args:
            valor (Any): _description_

        Returns:
            str: _description_
        """
        if self._vazio(valor):
            return ""
        if isinstance(valor, numbers.Real) and float(valor).is_integer():
            return str(int(float(valor)))
        return self._normalizar_texto(valor)

    def _normalizar_unidade(self, valor: Any) -> str:
        """Normaliza a unidade para evitar duplicidade por diferença de caixa.

        Args:
            valor (Any): _description_

        Returns:
            str: _description_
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
        """Valida e registra um grupo identificado na planilha.

        Args:
            codigo (str): _description_
            nome (str): _description_
            numero_linha (int): _description_
            grupos (list[dict[str, str]]): _description_
            grupos_encontrados (dict[str, str]): _description_

        Raises:
            ValidationError: _description_
            ValidationError: _description_

        Returns:
            tuple[str, str]: _description_
        """
        if len(nome) > 255:
            raise ValidationError(
                f"O nome do grupo na linha {numero_linha} "
                "ultrapassa 255 caracteres."
            )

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
        """Valida e registra um material associado ao grupo atual.

        Args:
            codigo (str): _description_
            nome (str): _description_
            unidade (str): _description_
            numero_linha (int): _description_
            grupo_atual (tuple[str, str] | None): _description_
            registros (list[dict[str, Any]]): _description_
            materiais_encontrados (dict[tuple[str, str, str], tuple[Decimal,
                str]]): _description_
            preco (Any): _description_

        Raises:
            ValidationError: _description_
            ValidationError: _description_
            ValidationError: _description_
        """
        if grupo_atual is None:
            raise ValidationError(
                f"O material da linha {numero_linha} "
                "não possui um grupo associado."
            )

        if len(unidade) > 30:
            raise ValidationError(
                f"A unidade de medida da linha {numero_linha} é inválida."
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
        """Ajusta o custo da planilha para Decimal sem usar float no model.

        Args:
            valor (Any): _description_
            numero_linha (int): _description_

        Raises:
            ValidationError: _description_
            ValidationError: _description_
            ValidationError: _description_
            ValidationError: _description_

        Returns:
            Decimal: _description_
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

        partes_preco = preco.as_tuple()
        expoente = partes_preco.exponent

        if not isinstance(expoente, int):
            raise ValidationError(
                f"O custo unitário da linha {numero_linha} é inválido."
            )

        digitos_inteiros = max(
            len(partes_preco.digits) + expoente,
            0,
        )

        if -expoente > 6 or digitos_inteiros > 14:
            raise ValidationError(
                f"O custo unitário da linha {numero_linha} é inválido."
            )
        return preco
