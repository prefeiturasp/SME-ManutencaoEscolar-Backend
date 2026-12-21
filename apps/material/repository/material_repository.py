"""Repositório de persistência e consulta de materiais."""

from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.material.models import Grupo, Material, PrecoMaterial
from apps.usuarios.models import Usuario


class MaterialRepository:
    """Consultas e operações de persistência do domínio Material."""

    @transaction.atomic
    def importar(
        self,
        registros: list[dict[str, Any]],
        grupos: list[dict[str, str]],
        ano: int,
        semestre: int,
        usuario: Usuario,
    ) -> dict[str, int]:
        """Cadsatra grupos, materiais e preços em uma única transação.

        Os cadastros de material são identificados pela combinação de código,
        nome e unidade. Dessa forma, alterações de descrição ou unidade entre
        planilhas preservam a identificação histórica anterior.

        Args:
            registros (list[dict[str, Any]]): _description_
            grupos (list[dict[str, str]]): _description_
            ano (int): _description_
            semestre (int): _description_
            usuario (Usuario): _description_

        Raises:
            ValueError: _description_
            RuntimeError: _description_

        Returns:
            dict[str, int]: _description_
        """
        grupos_por_codigo: dict[str, str] = {}

        for dados_grupo in grupos:
            codigo = dados_grupo["codigo"]
            nome = dados_grupo["nome"]

            nome_existente = grupos_por_codigo.get(codigo)

            if nome_existente is not None and nome_existente != nome:
                raise ValueError(
                    f"O grupo {codigo} possui mais de uma descrição na "
                    "planilha."
                )

            grupos_por_codigo[codigo] = nome

        grupos_existentes: dict[str, Grupo] = {
            grupo.codigo: grupo
            for grupo in Grupo.objects.filter(codigo__in=grupos_por_codigo)
        }

        grupos_novos = [
            Grupo(
                codigo=codigo,
                nome=nome,
                criado_por=usuario,
                atualizado_por=usuario,
            )
            for codigo, nome in grupos_por_codigo.items()
            if codigo not in grupos_existentes
        ]

        if grupos_novos:
            Grupo.objects.bulk_create(grupos_novos, batch_size=500)

        grupos_para_atualizar: list[Grupo] = []

        for codigo, nome in grupos_por_codigo.items():
            grupo_existente = grupos_existentes.get(codigo)

            if grupo_existente is not None and grupo_existente.nome != nome:
                grupo_existente.nome = nome
                grupo_existente.atualizado_por = usuario
                grupo_existente.atualizado_em = timezone.now()
                grupos_para_atualizar.append(grupo_existente)

        if grupos_para_atualizar:
            Grupo.objects.bulk_update(
                grupos_para_atualizar,
                ["nome", "atualizado_por", "atualizado_em"],
                batch_size=500,
            )

        grupos_por_codigo_modelo: dict[str, Grupo] = {
            grupo.codigo: grupo
            for grupo in Grupo.objects.filter(codigo__in=grupos_por_codigo)
        }
        chaves_materiais = {
            (
                registro["codigo"],
                registro["nome"],
                registro["unidade_medida"],
            )
            for registro in registros
        }
        codigos_materiais = {chave[0] for chave in chaves_materiais}
        materiais_existentes = {
            (material.codigo, material.nome, material.unidade_medida): material
            for material in Material.objects.filter(
                codigo__in=codigos_materiais
            )
        }
        materiais_novos = [
            Material(
                codigo=codigo,
                nome=nome,
                unidade_medida=unidade,
                criado_por=usuario,
                atualizado_por=usuario,
            )
            for codigo, nome, unidade in chaves_materiais
            if (codigo, nome, unidade) not in materiais_existentes
        ]
        if materiais_novos:
            Material.objects.bulk_create(materiais_novos, batch_size=500)

        materiais = {
            (material.codigo, material.nome, material.unidade_medida): material
            for material in Material.objects.filter(
                codigo__in=codigos_materiais
            )
        }

        ids_materiais = [material.pk for material in materiais.values()]
        precos_existentes = {
            preco.material_id: preco
            for preco in PrecoMaterial.objects.filter(
                material_id__in=ids_materiais,
                ano=ano,
                semestre=semestre,
            )
        }

        precos_novos: list[PrecoMaterial] = []
        precos_para_atualizar: list[PrecoMaterial] = []
        materiais_com_preco: set[int] = set()

        for registro in registros:
            chave = (
                registro["codigo"],
                registro["nome"],
                registro["unidade_medida"],
            )
            material = materiais[chave]
            grupo = grupo = grupos_por_codigo_modelo[registro["grupo_codigo"]]
            if material.pk is None:
                raise RuntimeError(
                    "Não foi possível recuperar o material importado."
                )
            if material.pk in materiais_com_preco:
                continue
            materiais_com_preco.add(material.pk)

            preco_existente = precos_existentes.get(material.pk)
            if preco_existente is None:
                precos_novos.append(
                    PrecoMaterial(
                        material=material,
                        grupo=grupo,
                        preco=registro["preco"],
                        ano=ano,
                        semestre=semestre,
                        criado_por=usuario,
                        atualizado_por=usuario,
                    )
                )
                continue

            if (
                preco_existente.preco != registro["preco"]
                or preco_existente.grupo_id != grupo.pk
            ):
                preco_existente.preco = registro["preco"]
                preco_existente.grupo = grupo
                preco_existente.atualizado_por = usuario
                preco_existente.atualizado_em = timezone.now()
                precos_para_atualizar.append(preco_existente)

        if precos_novos:
            PrecoMaterial.objects.bulk_create(precos_novos, batch_size=500)
        if precos_para_atualizar:
            PrecoMaterial.objects.bulk_update(
                precos_para_atualizar,
                ["preco", "grupo", "atualizado_por", "atualizado_em"],
                batch_size=500,
            )

        return {
            "grupos_criados": len(grupos_novos),
            "materiais_criados": len(materiais_novos),
            "precos_criados": len(precos_novos),
            "precos_atualizados": len(precos_para_atualizar),
            "total_materiais": len(materiais_com_preco),
        }
