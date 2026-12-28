from django.db import migrations


def add_dtf(apps, schema_editor):
    """Add DTF printing to the printing methods (staff forms + the website), unless it's already there."""
    Technique = apps.get_model("erp", "Technique")
    if not Technique.objects.filter(name__icontains="dtf").exists():
        Technique.objects.create(name="DTF Printing", icon="printer", color="#ff6fb1",
                                 description="Direct-to-film: full-colour transfers pressed onto the garment")


class Migration(migrations.Migration):
    dependencies = [("erp", "0011_website_channel")]
    operations = [migrations.RunPython(add_dtf, migrations.RunPython.noop)]
