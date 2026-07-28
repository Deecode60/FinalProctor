from django.conf import settings
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('institutions', '0003_course_semester'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.DeleteModel(
            name='CourseProctor',
        ),
    ]
