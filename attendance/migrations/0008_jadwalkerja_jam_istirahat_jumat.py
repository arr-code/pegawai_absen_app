from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0007_jadwalkerja_max_jam_per_hari'),
    ]

    operations = [
        migrations.AddField(
            model_name='jadwalkerja',
            name='jam_istirahat_jumat',
            field=models.DecimalField(decimal_places=1, default=1.0, max_digits=4),
        ),
    ]
