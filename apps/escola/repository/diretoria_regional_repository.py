"""Repository de diretorias regionais."""

from typing import Any

from django.core.exceptions import ObjectDoesNotExist

from apps.escola.models.diretoria_regional import (
    DadosDiretoriaRegional,
    DiretoriaRegional,
)

CAMPOS_DADOS_DIRETORIA_REGIONAL = (
    "email",
    "telefone",
    "logradouro",
    "numero",
    "bairro",
    "cep",
    "municipio",
    "uf",
)


class DiretoriaRegionalRepository:
    """Gerencia operações de leitura de diretorias regionais."""

    @staticmethod
    def serializar(
        diretoria: DiretoriaRegional | None,
    ) -> dict[str, Any] | None:
        """Serializa uma diretoria regional em um dicionário.

        Args:
            diretoria: Diretoria regional a serializar.

        Returns:
            Dados da diretoria, incluindo contato e endereço em ``dados`` e
            o lote ativo em ``lote``, ou ``None`` quando não houver
            diretoria.
        """
        if diretoria is None:
            return None

        try:
            dados: DadosDiretoriaRegional | None = diretoria.dados
        except ObjectDoesNotExist:
            dados = None

        lote = diretoria.lote

        return {
            "id": diretoria.id,
            "codigo": diretoria.codigo,
            "nome": diretoria.nome,
            "abreviacao": diretoria.abreviacao,
            "nome_curto": diretoria.nome_curto,
            "dados": (
                {
                    campo: getattr(dados, campo)
                    for campo in CAMPOS_DADOS_DIRETORIA_REGIONAL
                }
                if dados
                else None
            ),
            "lote": ({"uuid": lote.uuid, "nome": lote.nome} if lote else None),
        }
