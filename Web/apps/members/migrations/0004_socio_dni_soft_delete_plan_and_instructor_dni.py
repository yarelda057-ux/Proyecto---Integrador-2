import django.core.validators
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("members", "0003_classreservation_recorded_by_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="socio",
            name="dni",
            field=models.CharField(
                blank=False,
                max_length=8,
                null=True,
                unique=True,
                validators=[django.core.validators.RegexValidator(r"^\d{8}$", "El DNI debe contener exactamente 8 dígitos.")],
                verbose_name="DNI",
            ),
        ),
        migrations.AddField(
            model_name="socio",
            name="deleted_at",
            field=models.DateTimeField(blank=True, null=True, verbose_name="eliminado"),
        ),
        migrations.AddField(
            model_name="socio",
            name="deleted_by",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="deleted_members",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
        migrations.AddField(
            model_name="instructor",
            name="dni",
            field=models.CharField(
                blank=False,
                max_length=8,
                null=True,
                unique=True,
                validators=[django.core.validators.RegexValidator(r"^\d{8}$", "El DNI debe contener exactamente 8 dígitos.")],
                verbose_name="DNI",
            ),
        ),
        migrations.AlterField(
            model_name="socio",
            name="date_of_birth",
            field=models.DateField(blank=False, null=True, verbose_name="fecha de nacimiento"),
        ),
        migrations.AlterField(
            model_name="socio",
            name="gender",
            field=models.CharField(choices=[("F", "Femenino"), ("M", "Masculino"), ("O", "Otro"), ("N", "Prefiere no especificar")], max_length=1, verbose_name="género"),
        ),
        migrations.AlterField(
            model_name="plan",
            name="name",
            field=models.CharField(max_length=30, unique=True, verbose_name="nombre"),
        ),
        migrations.RemoveField(model_name="socio", name="code"),
        migrations.RemoveField(model_name="plan", name="code"),
    ]
