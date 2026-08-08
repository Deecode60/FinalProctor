from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0006_user_avatar'),
        ('institutions', '0004_delete_courseproctor'),
    ]

    operations = [
        # Drop the global unique constraint on name so we can replace it with unique_together
        migrations.AlterField(
            model_name='academicsession',
            name='name',
            field=models.CharField(max_length=20),
        ),
        # Add institution FK (nullable — existing rows keep NULL until migrated)
        migrations.AddField(
            model_name='academicsession',
            name='institution',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='academic_sessions',
                to='accounts.institution',
            ),
        ),
        # Add is_current flag
        migrations.AddField(
            model_name='academicsession',
            name='is_current',
            field=models.BooleanField(default=False),
        ),
        # Replace old unique(name) with unique_together(institution, name)
        migrations.AlterUniqueTogether(
            name='academicsession',
            unique_together={('institution', 'name')},
        ),
    ]
