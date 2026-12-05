from django.db import migrations


def neutralize_dataset_labels(apps, schema_editor):
    Dataset = apps.get_model("datasets", "Dataset")
    TrainingJob = apps.get_model("training", "TrainingJob")
    ModelVersion = apps.get_model("predictions", "ModelVersion")
    database = schema_editor.connection.alias

    for dataset in Dataset.objects.using(database).all().iterator():
        lowered_name = dataset.name.lower()
        if "classroom" not in lowered_name and "aula" not in lowered_name:
            continue
        dataset.name = "AeroDK Orbital Data v2" if dataset.row_count > 360 else "AeroDK Orbital Data v1"
        dataset.source = "Synthetic orbital data"
        dataset.original_filename = "aerodk-orbital-data.csv"
        dataset.description = (
            "Physics-informed synthetic orbital training data; not observational orbital data."
            if dataset.row_count > 360
            else "Synthetic orbital training data; not observational orbital data."
        )
        dataset.save(update_fields=("name", "source", "original_filename", "description"))

    for job in TrainingJob.objects.using(database).all().iterator():
        configuration = dict(job.configuration or {})
        changed = False
        if job.name.lower().startswith("aerodk classroom demo"):
            job.name = "AeroDK MLP"
            changed = True
        if "classroom_demo" in configuration:
            configuration.pop("classroom_demo", None)
            configuration["synthetic_dataset"] = True
            job.configuration = configuration
            changed = True
        if changed:
            job.save(update_fields=("name", "configuration"))

    for model in ModelVersion.objects.using(database).all().iterator():
        configuration = dict(model.training_config or {})
        if "classroom_demo" in configuration:
            configuration.pop("classroom_demo", None)
            configuration["synthetic_dataset"] = True
            model.training_config = configuration
            model.save(update_fields=("training_config",))


def restore_legacy_labels(apps, schema_editor):
    # This migration only replaces display metadata. Do not recreate old labels
    # on rollback; the neutral values remain valid and truthful.
    pass


class Migration(migrations.Migration):
    dependencies = [
        ("datasets", "0001_initial"),
        ("predictions", "0002_predictionrecord_and_preprocessing"),
        ("training", "0002_trainingjob_epoch_history"),
    ]

    operations = [
        migrations.RunPython(neutralize_dataset_labels, restore_legacy_labels),
    ]
