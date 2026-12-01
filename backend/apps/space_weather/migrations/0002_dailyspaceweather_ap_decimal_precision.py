from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("space_weather", "0001_initial"),
    ]

    operations = [
        migrations.RemoveConstraint(
            model_name="dailyspaceweather",
            name="space_weather_ap_range",
        ),
        migrations.AlterField(
            model_name="dailyspaceweather",
            name="ap_index",
            field=models.DecimalField(decimal_places=1, max_digits=5),
        ),
        migrations.AddConstraint(
            model_name="dailyspaceweather",
            constraint=models.CheckConstraint(
                condition=models.Q(ap_index__gte=0, ap_index__lte=400),
                name="space_weather_ap_range",
            ),
        ),
    ]
