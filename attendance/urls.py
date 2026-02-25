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
]
