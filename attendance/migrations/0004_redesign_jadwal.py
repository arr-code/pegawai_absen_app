from django.db import migrations, models
import django.db.models.deletion


def seed_jadwal_and_migrate(apps, schema_editor):
    JadwalKerja = apps.get_model('attendance', 'JadwalKerja')
    JenisPegawai = apps.get_model('attendance', 'JenisPegawai')

    # Create the two singleton rows
    jadwal_5 = JadwalKerja.objects.create(
        tipe_hari=5,
        jam_senin_kamis=8.0,
        jam_jumat=5.5,
        jam_sabtu=8.0,
        jam_istirahat=1.0,
    )
    JadwalKerja.objects.create(
        tipe_hari=6,
        jam_senin_kamis=8.0,
        jam_jumat=5.5,
        jam_sabtu=8.0,
        jam_istirahat=1.0,
    )

    # Assign all existing JenisPegawai to the 5-hari jadwal
    JenisPegawai.objects.all().update(jadwal_kerja=jadwal_5)


class Migration(migrations.Migration):

    dependencies = [
        ('attendance', '0003_jenispegawai_alter_harilibur_options'),
    ]

    operations = [
        # 1. Create JadwalKerja table
        migrations.CreateModel(
            name='JadwalKerja',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('tipe_hari', models.IntegerField(choices=[(5, '5 Hari/Minggu'), (6, '6 Hari/Minggu')], unique=True)),
                ('jam_senin_kamis', models.DecimalField(decimal_places=1, default=8.0, max_digits=4)),
                ('jam_jumat', models.DecimalField(decimal_places=1, default=5.5, max_digits=4)),
                ('jam_sabtu', models.DecimalField(decimal_places=1, default=8.0, max_digits=4)),
                ('jam_istirahat', models.DecimalField(decimal_places=1, default=1.0, max_digits=4)),
            ],
            options={
                'verbose_name': 'Jadwal Kerja',
                'verbose_name_plural': 'Jadwal Kerja',
            },
        ),

        # 2. Add nullable FK to JenisPegawai
        migrations.AddField(
            model_name='jenispegawai',
            name='jadwal_kerja',
            field=models.ForeignKey(
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='jenis_pegawai',
                to='attendance.jadwalkerja',
            ),
        ),

        # 3. Seed JadwalKerja rows and migrate existing JenisPegawai
        migrations.RunPython(seed_jadwal_and_migrate, migrations.RunPython.noop),

        # 4. Make jadwal_kerja non-nullable
        migrations.AlterField(
            model_name='jenispegawai',
            name='jadwal_kerja',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                related_name='jenis_pegawai',
                to='attendance.jadwalkerja',
            ),
        ),

        # 5. Remove old JenisPegawai fields
        migrations.RemoveField(model_name='jenispegawai', name='hari_kerja'),
        migrations.RemoveField(model_name='jenispegawai', name='jam_kerja'),

        # 6. Drop old JamKerjaKhusus and recreate with new schema
        migrations.DeleteModel(name='JamKerjaKhusus'),
        migrations.CreateModel(
            name='JamKerjaKhusus',
            fields=[
                ('id', models.AutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('jadwal_kerja', models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name='jam_khusus',
                    to='attendance.jadwalkerja',
                )),
                ('tanggal_mulai', models.DateField()),
                ('tanggal_selesai', models.DateField()),
                ('jam_senin_kamis', models.DecimalField(decimal_places=1, max_digits=4)),
                ('jam_jumat', models.DecimalField(decimal_places=1, max_digits=4)),
                ('jam_sabtu', models.DecimalField(decimal_places=1, max_digits=4, null=True, blank=True)),
                ('keterangan', models.CharField(max_length=200)),
            ],
            options={
                'verbose_name': 'Jam Kerja Khusus',
                'verbose_name_plural': 'Jam Kerja Khusus',
                'ordering': ['tanggal_mulai'],
            },
        ),

        # 7. Drop PengaturanUmum
        migrations.DeleteModel(name='PengaturanUmum'),
    ]
