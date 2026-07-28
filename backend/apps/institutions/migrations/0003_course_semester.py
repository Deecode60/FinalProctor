from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('institutions', '0002_academicsession'),
    ]

    operations = [
        migrations.AddField(
            model_name='course',
            name='semester',
            field=models.CharField(
                choices=[('first', 'First Semester'), ('second', 'Second Semester')],
                max_length=10,
                default='first',
            ),
            preserve_default=False,
        ),
        migrations.AlterModelOptions(
            name='course',
            options={'ordering': ['semester', 'course_code']},
        ),
    ]
