from django.urls import path
from . import views

urlpatterns = [
    path('', views.upload, name='upload'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('pegawai/<str:nip>/', views.employee_detail, name='employee_detail'),
    path('api/employees/', views.api_employees, name='api_employees'),
    path('api/employees/<str:nip>/', views.api_employee, name='api_employee'),
    path('export/excel/', views.export_excel, name='export_excel'),
    path('export/pdf/', views.export_pdf, name='export_pdf'),
    path('kalkulasi-skp/', views.kalkulasi_skp, name='kalkulasi_skp'),
    path('daftar-pegawai/', views.daftar_pegawai, name='daftar_pegawai'),
    path('daftar-pegawai/clear/', views.clear_pegawai, name='clear_pegawai'),
    path('daftar-pegawai/<str:nip>/', views.pegawai_detail, name='pegawai_detail'),
    path('pengaturan/', views.pengaturan, name='pengaturan'),
    path('clear-session/', views.clear_session, name='clear_session'),
    path('pengaturan/hapus-libur/<int:pk>/', views.hapus_hari_libur, name='hapus_hari_libur'),
    path('pengaturan/hapus-khusus/<int:pk>/', views.hapus_jam_khusus, name='hapus_jam_khusus'),
    path('pengaturan/hapus-jenis/<int:pk>/', views.hapus_jenis_pegawai, name='hapus_jenis_pegawai'),
    path('pengaturan/edit-libur/<int:pk>/', views.edit_hari_libur, name='edit_hari_libur'),
    path('pengaturan/edit-khusus/<int:pk>/', views.edit_jam_khusus, name='edit_jam_khusus'),
    path('pengaturan/edit-jenis/<int:pk>/', views.edit_jenis_pegawai, name='edit_jenis_pegawai'),
]
