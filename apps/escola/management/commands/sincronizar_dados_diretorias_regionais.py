"""Comando para sincronização dos dados das diretorias regionais com o EOL.

Consulta, para cada diretoria regional cadastrada, o mesmo endpoint de dados
utilizado pelas unidades educacionais (``/escolas/dados/{codigo}``), usando o
código EOL da DRE. São persistidos os dados de contato e endereço: e-mail,
telefone, logradouro, número, bairro, CEP, município e UF.

A consulta à API, a validação e a normalização dos dados são reaproveitadas
do comando ``sincronizar_dados_escolas``.
"""

from __future__ import annotations

import logging
from typing import Any

from django.db.models import QuerySet

from apps.escola.management.commands.sincronizar_dados_escolas import (
    Command as SincronizarDadosEscolasCommand,
)
from apps.escola.models import DadosDiretoriaRegional, DiretoriaRegional
from apps.usuarios.models.usuario import Usuario

logger = logging.getLogger(__name__)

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


class Command(SincronizarDadosEscolasCommand):
    """Sincroniza os dados de contato e endereço das DREs com a API EOL.

    Falhas relacionadas a uma diretoria regional específica são registradas
    no log e não interrompem a importação das demais.
    """

    campo_relacionado = "diretoria_regional"
    mensagem_sem_registros = "Nenhuma diretoria regional cadastrada."

    def _listar_registros(self) -> QuerySet[Any]:
        """Retorna as diretorias regionais cadastradas.

        Returns:
            QuerySet[Any]: Diretorias regionais a sincronizar.
        """
        return DiretoriaRegional.objects.all()

    def _obter_codigo_eol(self, registro: Any) -> str:
        """Retorna o código EOL da diretoria regional.

        Args:
            registro (Any): Diretoria regional a sincronizar.

        Returns:
            str: Código EOL da diretoria regional.
        """
        return str(registro.codigo)

    def _salvar_registro(
        self, registro: dict[str, Any], usuario: Usuario
    ) -> dict[str, Any]:
        """Cria ou atualiza os dados de uma diretoria regional.

        Quando os dados já existem, só são atualizados se a última alteração
        tiver sido feita pelo próprio usuário de sincronização ou se ainda não
        houver usuário responsável pela atualização.

        Args:
            registro (dict[str, Any]): Diretoria regional e seus dados de
                contato e endereço normalizados.
            usuario (Usuario): Usuário responsável pela sincronização.

        Returns:
            dict[str, Any]: ``{"status": "criados"}``,
            ``{"status": "atualizados"}`` ou ``{"status": "ignorados"}``.
        """
        valores = {campo: registro[campo] for campo in CAMPOS_DADOS}
        dados_dre, foi_criado = DadosDiretoriaRegional.objects.get_or_create(
            diretoria_regional=registro["diretoria_regional"],
            defaults=valores,
        )
        if foi_criado:
            return {"status": "criados"}

        if not (
            dados_dre.atualizado_por is None
            or dados_dre.atualizado_por == usuario
        ):
            logger.info(
                f"DRE {dados_dre.diretoria_regional.nome} não atualizada: "
                "última alteração realizada pelo usuário "
                f"{dados_dre.atualizado_por.username}."
            )
            return {"status": "ignorados"}

        for campo, valor in valores.items():
            setattr(dados_dre, campo, valor)
        dados_dre.atualizado_por = usuario
        dados_dre.save()

        return {"status": "atualizados"}
