"""Repositório de persistência e consulta de materiais."""

from typing import Any

from django.db import transaction
from django.utils import timezone

from apps.material.models import Grupo, Material, PrecoMaterial
from apps.usuarios.models import Usuario


class MaterialRepository:
    """Consultas e operações de persistência do domínio Material."""

    @transaction.atomic
    @transaction.atomic
    def importar(
        self,
        registros: list[dict[str, Any]],
        grupos: list[dict[str, str]],
        ano: int,
        semestre: int,
        usuario: Usuario,
    ) -> dict[str, int]:
        """Persista grupos, materiais e preços da importação.

        Coordena a criação e atualização dos grupos e materiais e a
        persistência dos preços correspondentes ao período informado.
        Todas as operações são executadas na mesma transação.

        Args:
            registros (list[dict[str, Any]]): Dados dos materiais, incluindo
                código, descrição, unidade, grupo e preço.
            grupos (list[dict[str, str]]): Grupos identificados na planilha.
            ano (int): Ano de referência dos preços.
            semestre (int): Semestre de referência dos preços.
            usuario (Usuario): Usuário responsável pelas operações.

        Returns:
            dict[str, int]: Quantitativos de grupos e materiais criados,
                preços criados e atualizados e total de materiais processados.
        """
        grupos_por_codigo, grupos_criados = self._importar_grupos(
            grupos,
            usuario,
        )

        materiais, materiais_criados = self._importar_materiais(
            registros,
            usuario,
        )

        precos_criados, precos_atualizados, total_materiais = (
            self._importar_precos(
                registros,
                grupos_por_codigo,
                materiais,
                ano,
                semestre,
                usuario,
            )
        )

        return {
            "grupos_criados": grupos_criados,
            "materiais_criados": materiais_criados,
            "precos_criados": precos_criados,
            "precos_atualizados": precos_atualizados,
            "total_materiais": total_materiais,
        }

    def _importar_grupos(
        self,
        grupos: list[dict[str, str]],
        usuario: Usuario,
    ) -> tuple[dict[str, Grupo], int]:
        """Cria ou atualiza grupos e retorna os registros indexados por código.

        Consolida os grupos recebidos, verifica descrições conflitantes,
        cria os grupos inexistentes e atualiza o nome dos já cadastrados.

        Args:
            grupos (list[dict[str, str]]): Código e nome dos grupos importados.
            usuario (Usuario): Usuário responsável pelas alterações.

        Raises:
            ValueError: Quando um mesmo código aparece com nomes diferentes.

        Returns:
            tuple[dict[str, Grupo], int]: Grupos persistidos indexados pelo
                código e quantidade de grupos criados.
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

        grupos_existentes = {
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

        grupos_por_codigo_modelo = {
            grupo.codigo: grupo
            for grupo in Grupo.objects.filter(codigo__in=grupos_por_codigo)
        }

        return grupos_por_codigo_modelo, len(grupos_novos)

    def _importar_materiais(
        self,
        registros: list[dict[str, Any]],
        usuario: Usuario,
    ) -> tuple[dict[tuple[str, str, str], Material], int]:
        """Cria os materiais inexistentes e retorna os registros cadastrados.

        Identifica cada material pela combinação de código, nome e unidade
        de medida, evitando criar novamente combinações já persistidas.

        Args:
            registros (list[dict[str, Any]]): Materiais extraídos da planilha.
            usuario (Usuario): Usuário responsável pela criação dos registros.

        Returns:
            tuple[dict[tuple[str, str, str], Material], int]: Materiais
                indexados por código, nome e unidade, e quantidade criada.
        """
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

        return materiais, len(materiais_novos)

    def _importar_precos(
        self,
        registros: list[dict[str, Any]],
        grupos: dict[str, Grupo],
        materiais: dict[tuple[str, str, str], Material],
        ano: int,
        semestre: int,
        usuario: Usuario,
    ) -> tuple[int, int, int]:
        """Cria ou atualiza os preços dos materiais para o período informado.

        Identifica cada preço pela combinação de material, grupo, ano e
        semestre. Cria um novo registro quando essa combinação não existe e
        atualiza o valor quando já existe um registro correspondente.

        Args:
            registros (list[dict[str, Any]]): Dados dos materiais e seus
                preços.
            grupos (dict[str, Grupo]): Grupos persistidos, indexados pelo
                código.
            materiais (dict[tuple[str, str, str], Material]): Materiais
                persistidos, indexados por código, nome e unidade.
            ano (int): Ano de referência dos preços.
            semestre (int): Semestre de referência dos preços.
            usuario (Usuario): Usuário responsável pelas operações.

        Raises:
            RuntimeError: Quando um material importado não possui identificador
                persistido.

        Returns:
            tuple[int, int, int]: Quantidade de preços criados, quantidade de
                preços atualizados e total de materiais processados.
        """
        ids_materiais = [material.pk for material in materiais.values()]

        ids_grupos = [grupo.pk for grupo in grupos.values()]

        precos_existentes = {
            (preco.material_id, preco.grupo_id): preco
            for preco in PrecoMaterial.objects.filter(
                material_id__in=ids_materiais,
                grupo_id__in=ids_grupos,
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
            grupo = grupos[registro["grupo_codigo"]]

            if material.pk is None:
                raise RuntimeError(
                    "Não foi possível recuperar o material importado."
                )

            if material.pk in materiais_com_preco:
                continue

            materiais_com_preco.add(material.pk)

            chave_preco = (material.pk, grupo.pk)
            preco_existente = precos_existentes.get(chave_preco)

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

            if preco_existente.preco != registro["preco"]:
                preco_existente.preco = registro["preco"]
                preco_existente.grupo = grupo
                preco_existente.atualizado_por = usuario
                preco_existente.atualizado_em = timezone.now()
                precos_para_atualizar.append(preco_existente)

        if precos_novos:
            PrecoMaterial.objects.bulk_create(
                precos_novos,
                batch_size=500,
            )

        if precos_para_atualizar:
            PrecoMaterial.objects.bulk_update(
                precos_para_atualizar,
                ["preco", "grupo", "atualizado_por", "atualizado_em"],
                batch_size=500,
            )

        return (
            len(precos_novos),
            len(precos_para_atualizar),
            len(materiais_com_preco),
        )
