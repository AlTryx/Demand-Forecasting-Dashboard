from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("sales", "0004_dailysales_importjob"),
    ]

    operations = [
        migrations.AddField(
            model_name="importjob",
            name="exchange_rate",
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=12, null=True),
        ),
        migrations.AddField(
            model_name="importjob",
            name="exchange_rate_date",
            field=models.DateField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name="importjob",
            name="source_currency",
            field=models.CharField(
                choices=[("EUR", "EUR"), ("USD", "USD"), ("MIXED", "Mixed")],
                default="EUR",
                max_length=5,
            ),
        ),
    ]
