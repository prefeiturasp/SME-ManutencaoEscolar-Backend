from django.db import migrations


def _obter_dados_dre(usuario):
    """Retorna o vínculo da DRE do usuário."""
    if not usuario.diretoria_regional_id:
        raise RuntimeError(
            f"Usuário {usuario.username} possui perfil DRE, "
            "mas não possui diretoria regional vinculada."
        )

    return {
        "diretoria_regional_id": usuario.diretoria_regional_id,
    }


def _obter_dados_ue(
    usuario,
    responsavel_unidade,
    historico_responsavel,
    db_alias,
):
    """Retorna o vínculo da unidade educacional do usuário."""
    try:
        responsavel = responsavel_unidade.objects.using(db_alias).get(
            registro_funcional=usuario.username,
            deletado_em__isnull=True,
        )
    except responsavel_unidade.DoesNotExist as erro:
        raise RuntimeError(
            f"Não foi encontrado ResponsavelUnidade para "
            f"o usuário {usuario.username}."
        ) from erro

    try:
        historico = historico_responsavel.objects.using(db_alias).get(
            responsavel_id=responsavel.pk,
            ativo=True,
            deletado_em__isnull=True,
        )
    except historico_responsavel.DoesNotExist as erro:
        raise RuntimeError(
            f"Não foi encontrado histórico ativo para o "
            f"responsável do usuário {usuario.username}."
        ) from erro

    if not historico.unidade_educacional_id:
        raise RuntimeError(
            f"O histórico ativo do usuário {usuario.username} "
            "não possui unidade educacional."
        )

    return {
        "unidade_educacional_id": historico.unidade_educacional_id,
    }


def _montar_dados_acesso(
    usuario,
    responsavel_unidade,
    historico_responsavel,
    db_alias,
):
    """Monta os dados do histórico conforme o perfil do usuário."""
    perfil = usuario.cargo.perfil

    dados_acesso = {
        "usuario_id": usuario.pk,
        "perfil": perfil,
    }

    if perfil == "DRE":
        dados_acesso.update(_obter_dados_dre(usuario))
    elif perfil == "UE":
        dados_acesso.update(
            _obter_dados_ue(
                usuario,
                responsavel_unidade,
                historico_responsavel,
                db_alias,
            )
        )

    return dados_acesso


def popular_historico_acesso(apps, schema_editor):
    """Migra os acessos atuais dos usuários para o histórico."""
    usuario = apps.get_model("usuarios", "Usuario")
    historico_acesso_usuario = apps.get_model(
        "usuarios",
        "HistoricoAcessoUsuario",
    )
    responsavel_unidade = apps.get_model(
        "escola",
        "ResponsavelUnidade",
    )
    historico_responsavel = apps.get_model(
        "escola",
        "HistoricoResponsavel",
    )

    db_alias = schema_editor.connection.alias

    usuarios = (
        usuario.objects.using(db_alias)
        .filter(cargo__perfil__in=["UE", "DRE", "SME"])
        .select_related("cargo", "diretoria_regional")
    )

    for usuario in usuarios.iterator():
        dados_acesso = _montar_dados_acesso(
            usuario,
            responsavel_unidade,
            historico_responsavel,
            db_alias,
        )

        historico_acesso_usuario.objects.using(db_alias).create(**dados_acesso)


class Migration(migrations.Migration):

    dependencies = [
        ("usuarios", "0007_historicoacessousuario"),
    ]

    operations = [
        migrations.RunPython(
            popular_historico_acesso,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
