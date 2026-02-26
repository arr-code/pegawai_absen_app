from django.db import models


class JadwalKerja(models.Model):
    """Singleton — hanya 2 rows: tipe_hari=5 dan tipe_hari=6."""
    TIPE_CHOICES = [(5, '5 Hari/Minggu'), (6, '6 Hari/Minggu')]
    tipe_hari       = models.IntegerField(choices=TIPE_CHOICES, unique=True)
    jam_senin_kamis = models.DecimalField(max_digits=4, decimal_places=1, default=8.0)
    jam_jumat       = models.DecimalField(max_digits=4, decimal_places=1, default=5.5)
    jam_istirahat       = models.DecimalField(max_digits=4, decimal_places=1, default=1.0)
    jam_istirahat_jumat = models.DecimalField(max_digits=4, decimal_places=1, default=1.0)
    max_jam_per_hari    = models.DecimalField(max_digits=4, decimal_places=1, default=8.0)

    class Meta:
        verbose_name = 'Jadwal Kerja'
        verbose_name_plural = 'Jadwal Kerja'

    def __str__(self):
        return f'{self.tipe_hari} Hari/Minggu'


class JenisPegawai(models.Model):
    nama         = models.CharField(max_length=100, unique=True)
    jadwal_kerja = models.ForeignKey(JadwalKerja, on_delete=models.PROTECT, related_name='jenis_pegawai')

    class Meta:
        ordering = ['nama']
        verbose_name = 'Jenis Pegawai'
        verbose_name_plural = 'Jenis Pegawai'

    def __str__(self):
        return self.nama


class JamKerjaKhusus(models.Model):
    jadwal_kerja    = models.ForeignKey(JadwalKerja, on_delete=models.CASCADE, related_name='jam_khusus')
    tanggal_mulai   = models.DateField()
    tanggal_selesai = models.DateField()
    jam_senin_kamis = models.DecimalField(max_digits=4, decimal_places=1)
    jam_jumat       = models.DecimalField(max_digits=4, decimal_places=1)
    jam_istirahat       = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    jam_istirahat_jumat = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    keterangan          = models.CharField(max_length=200)

    class Meta:
        ordering = ['tanggal_mulai']
        verbose_name = 'Jam Kerja Khusus'
        verbose_name_plural = 'Jam Kerja Khusus'


class HariLibur(models.Model):
    tanggal_mulai   = models.DateField()
    tanggal_selesai = models.DateField()
    keterangan      = models.CharField(max_length=200)

    class Meta:
        ordering = ['tanggal_mulai']
        verbose_name = 'Hari Libur'
        verbose_name_plural = 'Hari Libur'
