from django.db import migrations, models


def copy_tanggal_to_range(apps, schema_editor):
    HariLibur = apps.get_model('attendance', 'HariLibur')
    for obj in HariLibur.objects.all():
        obj.tanggal_mulai = obj.tanggal
        obj.tanggal_selesai = obj.tanggal
        obj.save()


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0001_initial'),
    ]

    operations = [
        # 1. Add new fields as nullable first
        migrations.AddField(
            model_name='harilibur',
            name='tanggal_mulai',
            field=models.DateField(null=True),
        ),
        migrations.AddField(
            model_name='harilibur',
            name='tanggal_selesai',
            field=models.DateField(null=True),
        ),
        # 2. Copy existing tanggal data into both new fields
        migrations.RunPython(copy_tanggal_to_range, migrations.RunPython.noop),
        # 3. Remove old unique tanggal field
        migrations.RemoveField(
            model_name='harilibur',
            name='tanggal',
        ),
        # 4. Make new fields non-nullable
        migrations.AlterField(
            model_name='harilibur',
            name='tanggal_mulai',
            field=models.DateField(),
        ),
        migrations.AlterField(
            model_name='harilibur',
            name='tanggal_selesai',
            field=models.DateField(),
        ),
    ]
