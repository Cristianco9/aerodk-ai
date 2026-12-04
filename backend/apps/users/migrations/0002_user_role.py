from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("users", "0001_initial")]

    operations = [
        migrations.AddField(
            model_name="user",
            name="role",
            field=models.CharField(
                choices=[
                    ("standard_user", "Standard user"),
                    ("researcher", "Researcher"),
                    ("administrator", "Administrator"),
                ],
                default="standard_user",
                max_length=20,
            ),
        ),
    ]
