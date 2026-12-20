import django.utils.timezone
from django.db import migrations, models


def copy_end_times(apps, schema_editor):
    Run = apps.get_model("erp", "ProductionRun")
    for r in Run.objects.all().only("pk", "created_at"):
        Run.objects.filter(pk=r.pk).update(ended_at=r.created_at)


class Migration(migrations.Migration):
    dependencies = [("erp", "0003_accounts_billing")]

    operations = [
        migrations.AddField("productionrun", "started_at", models.DateTimeField(blank=True, null=True)),
        migrations.AddField("productionrun", "ended_at",
                            models.DateTimeField(db_index=True, default=django.utils.timezone.now)),
        migrations.RunPython(copy_end_times, migrations.RunPython.noop),
        migrations.RemoveField("productionrun", "shift"),
        migrations.AlterModelOptions("productionrun", {"ordering": ["-ended_at", "-created_at"]}),
    ]
