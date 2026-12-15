from django.db import migrations


def popular_historico_acesso(apps, schema_editor):
    """Migra os acessos atuais dos usuários para o histórico."""
    Usuario = apps.get_model("usuarios", "Usuario")
    HistoricoAcessoUsuario = apps.get_model(
        "usuarios",
        "HistoricoAcessoUsuario",
    )
    ResponsavelUnidade = apps.get_model(
        "escola",
        "ResponsavelUnidade",
    )
    HistoricoResponsavel = apps.get_model(
        "escola",
        "HistoricoResponsavel",
    )

    db_alias = schema_editor.connection.alias

    usuarios = (
        Usuario.objects.using(db_alias)
        .filter(cargo__perfil__in=["UE", "DRE", "SME"])
        .select_related("cargo", "diretoria_regional")
    )

    for usuario in usuarios.iterator():
        perfil = usuario.cargo.perfil

        dados_acesso = {
            "usuario_id": usuario.pk,
            "perfil": perfil,
        }

        if perfil == "DRE":
            if not usuario.diretoria_regional_id:
                raise RuntimeError(
                    f"Usuário {usuario.username} possui perfil DRE, "
                    "mas não possui diretoria regional vinculada."
                )

            dados_acesso["diretoria_regional_id"] = (
                usuario.diretoria_regional_id
            )

        elif perfil == "UE":
            try:
                responsavel = ResponsavelUnidade.objects.using(db_alias).get(
                    registro_funcional=usuario.username,
                    deletado_em__isnull=True,
                )
            except ResponsavelUnidade.DoesNotExist as erro:
                raise RuntimeError(
                    f"Não foi encontrado ResponsavelUnidade para "
                    f"o usuário {usuario.username}."
                ) from erro

            try:
                historico_responsavel = HistoricoResponsavel.objects.using(
                    db_alias
                ).get(
                    responsavel_id=responsavel.pk,
                    ativo=True,
                    deletado_em__isnull=True,
                )
            except HistoricoResponsavel.DoesNotExist as erro:
                raise RuntimeError(
                    f"Não foi encontrado histórico ativo para o "
                    f"responsável do usuário {usuario.username}."
                ) from erro

            if not historico_responsavel.unidade_educacional_id:
                raise RuntimeError(
                    f"O histórico ativo do usuário {usuario.username} "
                    "não possui unidade educacional."
                )

            dados_acesso["unidade_educacional_id"] = (
                historico_responsavel.unidade_educacional_id
            )

        HistoricoAcessoUsuario.objects.using(db_alias).create(**dados_acesso)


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
