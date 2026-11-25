from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("analytics", "0005_automatic_outcomes")]

    operations = [
        migrations.AddField(
            model_name="featuresnapshot",
            name="membership_days_to_expiry",
            field=models.IntegerField(blank=True, null=True, verbose_name="días hasta vencimiento al corte"),
        ),
    ]
