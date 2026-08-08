from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('exams', '0003_examrecord_duration_minutes')]

    operations = [
        migrations.AddField(
            model_name='examrecord',
            name='lms_exam_id',
            field=models.CharField(blank=True, db_index=True, max_length=512, null=True),
        ),
    ]
