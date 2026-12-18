"""Serviço de leitura, validação e importação de planilhas de materiais."""

import re
import unicodedata
from typing import Any

import pandas as pd
from django.core.exceptions import ValidationError

from apps.core.services.anexo_service import AnexoService
from apps.usuarios.models import Usuario

_MESES = {
    "JAN": 1,
    "FEV": 2,
    "MAR": 3,
    "ABR": 4,
    "MAI": 5,
    "JUN": 6,
    "JUL": 7,
    "AGO": 8,
    "SET": 9,
    "OUT": 10,
    "NOV": 11,
    "DEZ": 12,
}


class ImportacaoMaterialService:
    """Interpreta a planilha e delega a persistência ao repositório."""

    def __init__(
        self,
        repository: None = None,
        anexo_service: AnexoService | None = None,
    ) -> None:
        """Inicializa o serviço com o repositório informado ou padrão."""
        self.repository = repository
        self.anexo_service = anexo_service or AnexoService()

    def importar(
        self,
        arquivo: Any,
        usuario: Usuario,
        ano: int | None = None,
        semestre: int | None = None,
    ) -> dict[str, Any]:
        """Lê a planilha, identifica o período e persiste seus registros."""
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
        if not 1 <= ano_final <= 32767:
            raise ValidationError({"ano": "Informe um ano válido."})
        if semestre_final not in (1, 2):
            raise ValidationError({"semestre": "O semestre deve ser 1 ou 2."})

        grupos, registros = self._extrair_registros(dataframe)
        if not registros:
            raise ValidationError(
                "A planilha não contém materiais para importar."
            )

        resultado = {"r": 200}
        return {
            "ano": ano_final,
            "semestre": semestre_final,
            **resultado,
        }

    def _ler_planilha(
        self,
        arquivo: Any,
    ) -> tuple[pd.DataFrame, tuple[int | None, int | None]]:
        """Localiza o cabeçalho, as colunas e a data-base do Excel."""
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
        """Obtém ano e semestre a partir da célula DATA-BASE da planilha."""
        for valor in planilha.to_numpy().flatten():
            if self._vazio(valor):
                continue
            texto = self._normalizar_rotulo(valor).upper()
            correspondencia = re.search(
                r"DATA\s*-?\s*BASE\s*:?\s*([A-Z]{3})\s*/\s*(\d{4})",
                texto,
            )
            if not correspondencia:
                continue
            mes = _MESES.get(correspondencia.group(1))
            ano = int(correspondencia.group(2))
            if mes is None:
                raise ValidationError(
                    "O mês informado na DATA-BASE é inválido."
                )
            return ano, 1 if mes <= 6 else 2
        return None, None

    def _extrair_registros(
        self,
        dataframe: pd.DataFrame,
    ) -> tuple[list[dict[str, str]], list[dict[str, Any]]]:
        """Separa grupos e materiais e associa cada material ao grupo atual."""
        registros: list[dict[str, Any]] = []
        grupos: list[dict[str, str]] = []

        # Parei aqui!

        return registros, grupos

    @staticmethod
    def _normalizar_rotulo(valor: Any) -> str:
        """Normaliza rótulos removendo acentos e espaços inconsistentes."""
        texto = unicodedata.normalize("NFKD", str(valor))
        texto = "".join(
            caractere
            for caractere in texto
            if not unicodedata.combining(caractere)
        )
        return re.sub(r"\s+", " ", texto.replace("\xa0", " ")).strip().lower()

    @staticmethod
    def _vazio(valor: Any) -> bool:
        """Verifica valores vazios, nulos ou NaN retornados pelo Pandas."""
        if valor is None:
            return True
        try:
            return bool(pd.isna(valor)) or str(valor).strip() == ""
        except (TypeError, ValueError):
            return False
