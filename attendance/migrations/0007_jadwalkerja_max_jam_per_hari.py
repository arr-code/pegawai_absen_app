from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0006_jamkerjakhusus_jam_istirahat'),
    ]

    operations = [
        migrations.AddField(
            model_name='jadwalkerja',
            name='max_jam_per_hari',
            field=models.DecimalField(decimal_places=1, default=8.0, max_digits=4),
        ),
    ]
