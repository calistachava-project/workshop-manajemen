from django.urls import path
from . import views
from . import maintenance 

urlpatterns = [
    path('', views.halaman_utama, name='beranda'),
    path('populasiunit/', views.populasiunit, name='populasiunit'),
    path('maintenance/', views.maintenance, name='maintenance'), 
    path('lifetime/', views.lifetime, name='lifetime'),
    path('upload_excel/', views.upload_excel, name='upload_excel'),
    path('upload-maintenance/', views.upload_maintenance_data, name='upload_maintenance_excel'),
    path('maintenance/list-edit/', views.edit_maintenance_summary, name='maintenance_list_filterable'), 
    path('maintenance/edit/<int:maintenance_id>/', views.edit_maintenance_summary, name='edit_maintenance_summary'),
    path('maintenance/upload-excel/', views.upload_maintenance_excel, name='upload_maintenance_excel'),
    path('maintenance/download-excel/', views.download_maintenance_excel, name='download_maintenance_excel'),
    path('maintenance/input-new/', views.input_maintenance_new, name='input_maintenance_new'),
]