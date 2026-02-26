from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0008_jadwalkerja_jam_istirahat_jumat'),
    ]

    operations = [
        migrations.AddField(
            model_name='jamkerjakhusus',
            name='jam_istirahat_jumat',
            field=models.DecimalField(blank=True, decimal_places=1, max_digits=4, null=True),
        ),
    ]
