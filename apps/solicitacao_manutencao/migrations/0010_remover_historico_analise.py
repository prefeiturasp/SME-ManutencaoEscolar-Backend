from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("solicitacao_manutencao", "0009_solicitacao_servidor_responsavel_ue"),
    ]

    operations = [
        migrations.DeleteModel(name="HistoricoAnaliseSolicitacao"),
    ]
