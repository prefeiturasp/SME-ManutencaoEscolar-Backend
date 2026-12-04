"""Comando para sincronização dos dados das unidades educacionais com o EOL.

Sincroniza os dados de contato e endereço das unidades educacionais usando o
código EOL de cada unidade. A lógica de consulta, validação e persistência
fica em ``SincronizarDadosContatoEnderecoCommand``.
"""

from __future__ import annotations

from apps.escola.management.commands._sincronizar_dados_base import (
    SincronizarDadosContatoEnderecoCommand,
)
from apps.escola.models import DadosUnidadeEducacional, Unidadeeducacional


class Command(SincronizarDadosContatoEnderecoCommand):
    """Sincroniza os dados das unidades educacionais com a API EOL."""

    help = "Sincroniza os dados de contato e endereço das unidades com o EOL."

    modelo = Unidadeeducacional
    modelo_dados = DadosUnidadeEducacional
    campo_relacionado = "unidade_educacional"
    campo_codigo_eol = "codigo_eol"
    descricao_entidade = "unidades educacionais"
    mensagem_sem_registros = "Nenhuma unidade educacional cadastrada."
