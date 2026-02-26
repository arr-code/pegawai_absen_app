from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0004_redesign_jadwal'),
    ]

    operations = [
        migrations.RemoveField(model_name='jadwalkerja',   name='jam_sabtu'),
        migrations.RemoveField(model_name='jamkerjakhusus', name='jam_sabtu'),
    ]
