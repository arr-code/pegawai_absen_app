from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0005_remove_jam_sabtu'),
    ]

    operations = [
        migrations.AddField(
            model_name='jamkerjakhusus',
            name='jam_istirahat',
            field=models.DecimalField(blank=True, decimal_places=1, max_digits=4, null=True),
        ),
    ]
