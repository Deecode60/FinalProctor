import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('exams', '0001_initial'),
        ('institutions', '0002_academicsession'),
    ]

    operations = [
        migrations.AddField(
            model_name='examrecord',
            name='academic_session',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='exam_records',
                to='institutions.academicsession',
            ),
        ),
        migrations.AddField(
            model_name='examrecord',
            name='semester',
            field=models.CharField(
                blank=True,
                choices=[('first', 'First Semester'), ('second', 'Second Semester')],
                max_length=10,
                null=True,
            ),
        ),
    ]
