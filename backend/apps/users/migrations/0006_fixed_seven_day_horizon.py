from django.db import migrations, models


def set_seven_days(apps, schema_editor):
    User = apps.get_model("users", "User")
    User.objects.exclude(horizon_days=7).update(horizon_days=7)


class Migration(migrations.Migration):

    dependencies = [
        ("users", "0005_user_dashboard_settings"),
    ]

    operations = [
        migrations.RunPython(set_seven_days, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="user",
            name="horizon_days",
            field=models.PositiveSmallIntegerField(choices=[(7, "7 days")], default=7),
        ),
    ]
