from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('exams', '0002_examrecord_academic_session_semester'),
    ]

    operations = [
        migrations.AddField(
            model_name='examrecord',
            name='duration_minutes',
            field=models.PositiveIntegerField(default=120),
        ),
    ]
