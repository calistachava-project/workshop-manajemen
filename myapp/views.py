from django.http import HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.db import IntegrityError 
from django.db.models import Q
import datetime
import pandas as pd
from .models import Unit, Maintenance
from . import editsummary
from .forms import MaintenanceNewForm


def safe_int(value):
    try:
        if value in [None, '', 'nan']:
            return None
        return int(value)
    except (ValueError, TypeError):
        return None


def halaman_utama(request):
    return render(request, 'myapp/beranda.html')


def populasiunit(request):
    data_unit = Unit.objects.all()
    return render(request, 'myapp/populasiunit.html', {'data_unit': data_unit})


def maintenance(request):
    data_maintenance = Maintenance.objects.all().select_related('unit').order_by('-date_in')
    context = {'data_maintenance': data_maintenance}
    return render(request, 'myapp/maintenance.html', context)


def lifetime(request):
    return render(request, 'myapp/lifetime.html')


def upload_excel(request):
    if request.method == 'POST' and 'excel_file' in request.FILES:
        excel_file = request.FILES['excel_file']

        try:
            df = pd.read_excel(excel_file)
            df.dropna(how='all', inplace=True)

            required_columns = [
                "Unit ID", "Category", "Brand", "Model", "Serial Number",
                "Manufacturing Year", "Site", "Hourmeter", "Kilometer"
            ]

            missing_cols = [col for col in required_columns if col not in df.columns]
            if missing_cols:
                messages.error(request, f"Header file tidak sesuai! Kolom hilang: {', '.join(missing_cols)}.")
                return redirect('populasiunit')

            added = 0
            skipped = 0

            for _, row in df.iterrows():
                try:
                    unit_id_val = str(row['Unit ID']).strip()
                    if unit_id_val.endswith('.0'):
                        unit_id_val = unit_id_val[:-2]

                    if not Unit.objects.filter(Unit_ID=unit_id_val).exists():
                        Unit.objects.create(
                            Unit_ID=unit_id_val,
                            Category=row['Category'],
                            Brand=row['Brand'],
                            Model=row['Model'],
                            Serial_Number=row['Serial Number'],
                            Manufacturing_Year=row['Manufacturing Year'],
                            Site=row['Site'],
                            Hourmeter=safe_int(row['Hourmeter']),
                            Kilometer=safe_int(row['Kilometer'])
                        )
                        added += 1
                    else:
                        skipped += 1
                except (ValueError, TypeError):
                    messages.error(request, f"Gagal memproses Unit ID/Numerik: '{row['Unit ID']}'. Pastikan format data benar.")
                    return redirect('populasiunit')
                except IntegrityError:
                    messages.error(request, f"Gagal menyimpan data Unit ID: {unit_id_val}. Terjadi konflik data.")
                    return redirect('populasiunit')

            if added > 0:
                messages.success(request, f"Upload berhasil! {added} data baru Unit ditambahkan.")
            if skipped > 0:
                messages.warning(request, f"{skipped} data Unit dilewati karena sudah ada.")

            return redirect('populasiunit')

        except Exception as e:
            messages.error(request, f"Terjadi kesalahan saat memproses file Unit: {e}")
            return redirect('populasiunit')

    messages.warning(request, "Silakan unggah file Unit Excel menggunakan metode POST.")
    return redirect('populasiunit')


def upload_maintenance_data(request):
    if request.method == 'POST' and 'excel_file' in request.FILES:
        excel_file = request.FILES['excel_file']
        message, success = editsummary.process_excel_upload(request)

        if not success:
            messages.error(request, message)
        else:
            messages.success(request, message)

        return redirect('maintenance')

    messages.warning(request, "Silakan unggah file Excel.")
    return redirect('maintenance')


def edit_maintenance_summary(request, maintenance_id=None): 
    maintenance_instance = None
    error_message = None
    
    if maintenance_id:
        maintenance_instance, error_message = editsummary.process_single_maintenance_edit(request, maintenance_id)
        if request.method == 'POST' and not error_message:
            return redirect('maintenance_list_filterable')

    data_maintenance, query = editsummary.get_filtered_maintenance_data(request)
    form_new = MaintenanceNewForm()
    
    context = {
        'maintenance': maintenance_instance,
        'data_maintenance': data_maintenance,
        'search_query': query,
        'form_new': form_new,
        'date_in_str': maintenance_instance.date_in.strftime('%Y-%m-%d') if maintenance_instance and maintenance_instance.date_in else '',
        'date_finish_str': maintenance_instance.date_finish.strftime('%Y-%m-%d') if maintenance_instance and maintenance_instance.date_finish else '',
    }
    
    return render(request, 'myapp/editsummary.html', context)


def input_maintenance_new(request):
    if request.method == 'POST':
        form = MaintenanceNewForm(request.POST)
        
        if form.is_valid():
            try:
                maintenance = form.save(commit=False)
                maintenance.unit = form.cleaned_data['unit']
                maintenance.save()
                messages.success(request, f"Data Maintenance baru (WO: {maintenance.work_order}) berhasil ditambahkan!")
            except Exception as e:
                messages.error(request, f"Gagal menyimpan data: {e}")
        else:
            error_details = []
            for field, errors in form.errors.items():
                field_name = form.fields[field].label if field in form.fields else field
                error_details.append(f"{field_name}: {', '.join(errors)}")
            messages.error(request, f"Input gagal. Silakan perbaiki: {'; '.join(error_details)}")

    return redirect('maintenance_list_filterable')


def upload_maintenance_excel(request):
    if request.method == 'POST':
        message, success = editsummary.process_excel_upload(request)
        if success:
            messages.success(request, message)
        else:
            messages.error(request, message)
    return redirect('maintenance_list_filterable') 


def download_maintenance_excel(request):
    excel_file = editsummary.generate_excel_download()
    response = HttpResponse(
        excel_file.read(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    filename = datetime.datetime.now().strftime("Maintenance_Data_%Y%m%d.xlsx")
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response
