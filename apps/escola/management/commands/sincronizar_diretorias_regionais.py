"""Comando para sincronizar as Diretorias Regionais de Educação (DREs)."""

from __future__ import annotations

import httpx
from django.core.management.base import BaseCommand, CommandError
from sme_sidecar_sdk import CircuitOpenError, build_http_client, get_logger

from apps.escola.models import DiretoriaRegional as Dre
from config.settings import SME_API_EOL_TOKEN, SME_API_EOL_URL

logger = get_logger(__name__)

TIMEOUT = 30


class Command(BaseCommand):
    """Sincroniza as Diretorias Regionais utilizando a API externa."""

    def handle(self, *args: object, **options: object) -> None:
        """Executa a sincronização."""
        base_url = (SME_API_EOL_URL or "").strip()
        token = (SME_API_EOL_TOKEN or "").strip()

        if not base_url or not token:
            raise CommandError(
                """As variáveis SME_API_EOL_URL
                e SME_API_EOL_TOKEN devem estar configuradas."""
            )

        headers = {
            "x-api-eol-key": token,
            "accept": "text/plain",
        }

        try:
            with build_http_client(
                "sme-api-eol",
                base_url=base_url,
            ) as client:
                response = client.get(
                    "/abrangencia/nome-abreviacao-dres",
                    headers=headers,
                )

        except (httpx.HTTPError, CircuitOpenError) as exc:
            raise CommandError(f"Erro ao consultar a API: {exc}") from exc

        dados = response.json()

        if not isinstance(dados, list):
            raise CommandError("A API retornou um formato inválido.")

        criadas = 0
        atualizadas = 0

        for item in dados:
            self.stdout.write(
                f"Processando {item.get('nome', 'Não identificada')}"
            )
            codigo = (item.get("codigo") or "").strip()

            if not codigo:
                logger.warning(
                    "Registro ignorado por não possuir código: %s", item
                )
                continue

            _, created = Dre.objects.update_or_create(
                codigo=codigo,
                defaults={
                    "nome": (item.get("nome") or "").strip(),
                    "abreviacao": (item.get("abreviacao") or "").strip(),
                },
            )

            if created:
                criadas += 1
            else:
                atualizadas += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Sincronização concluída: {criadas} criada(s) "
                f"e {atualizadas} atualizada(s)."
            )
        )
