from django.db import migrations, models


def fix_forecast_horizons(apps, schema_editor):
    ForecastResult = apps.get_model("forecasting", "ForecastResult")
    ForecastResult.objects.exclude(horizon=7).update(horizon=7)


class Migration(migrations.Migration):

    dependencies = [
        ("forecasting", "0006_forecastresult_method"),
    ]

    operations = [
        migrations.RunPython(fix_forecast_horizons, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="forecastresult",
            name="horizon",
            field=models.IntegerField(choices=[(7, "7 DAYS")], default=7),
        ),
    ]
