"""Comando para sincronização dos dados das diretorias regionais com o EOL.

Sincroniza os dados de contato e endereço das diretorias regionais usando o
código EOL da DRE. A lógica de consulta, validação e persistência fica em
``SincronizarDadosContatoEnderecoCommand``.
"""

from __future__ import annotations

from apps.escola.management.commands._sincronizar_dados_base import (
    SincronizarDadosContatoEnderecoCommand,
)
from apps.escola.models import DadosDiretoriaRegional, DiretoriaRegional


class Command(SincronizarDadosContatoEnderecoCommand):
    """Sincroniza os dados das diretorias regionais com a API EOL."""

    help = "Sincroniza os dados de contato e endereço das DREs com o EOL."

    modelo = DiretoriaRegional
    modelo_dados = DadosDiretoriaRegional
    campo_relacionado = "diretoria_regional"
    campo_codigo_eol = "codigo"
    descricao_entidade = "diretorias regionais"
    mensagem_sem_registros = "Nenhuma diretoria regional cadastrada."
