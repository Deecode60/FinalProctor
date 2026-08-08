from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('institutions', '0005_academicsession_institution_is_current'),
    ]

    operations = [
        migrations.AlterField(
            model_name='course',
            name='semester',
            field=models.CharField(
                default='first',
                max_length=10,
                choices=[
                    ('first', 'First Semester'),
                    ('second', 'Second Semester'),
                    ('both', 'Both Semesters'),
                ],
            ),
        ),
    ]
