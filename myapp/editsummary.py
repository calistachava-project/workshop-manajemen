# myapp/editsummary.py (KODE REVISI)

from django.shortcuts import get_object_or_404
from django.contrib import messages
from django.db.models import Q 
from django.db import transaction # Diperlukan untuk upload batch yang aman
from .models import Maintenance, Unit 
import datetime 
import pandas as pd 
from io import BytesIO 

# Daftar mapping kolom dari Excel (Header) ke database (Model Field)
# Kolom di Excel Anda harus ada di sisi kiri.
EXCEL_TO_DB_MAPPING = {
    "Date IN": "date_in",
    "Work Order": "work_order",
    "Unit ID": "unit__Unit_ID", # Khusus untuk Unit, akan diproses terpisah
    "Location": "location",
    "Code": "code",
    "Problem": "problem",
    "Job Description": "job_description",
    "HM": "hm",
    "KM": "km",
    "Date Finish": "date_finish",
    "Mechanic": "mechanic",
    "Plan HM Preventive": "plan_hm_pre",
    "Reference": "reference",
}

# Kolom Wajib yang HARUS ada di Excel
REQUIRED_EXCEL_COLUMNS = ["Date IN", "Work Order", "Unit ID", "Problem", "Job Description"]


# ===============================================
# FUNGSI 1: MENGAMBIL DAN MEMFILTER DATA
# (TIDAK ADA PERUBAHAN KRUSIAL)
# ===============================================

def get_filtered_maintenance_data(request):
    """
    Mengambil dan memfilter data Maintenance berdasarkan query GET 'q'.
    Filter menggunakan Unit_ID atau Work Order.
    """
    query = request.GET.get('q', '').strip()
    
    data_maintenance = Maintenance.objects.all().select_related('unit').order_by('-date_in') 

    if query:
        # Filter berdasarkan Unit_ID (unit__Unit_ID) atau Work Order
        data_maintenance = data_maintenance.filter(
            Q(unit__Unit_ID__icontains=query) |
            Q(work_order__icontains=query)
        ).distinct()
        
    return data_maintenance, query

# ===============================================
# FUNGSI 2: MEMPROSES EDIT DATA TUNGGAL
# (TIDAK ADA PERUBAHAN KRUSIAL)
# ===============================================

def process_single_maintenance_edit(request, maintenance_id):
    """
    Memproses form POST untuk update data Maintenance tunggal.
    Mengembalikan: (maintenance_instance, pesan_error)
    """
    maintenance_instance = get_object_or_404(Maintenance.objects.select_related('unit'), id=maintenance_id)
    error_message = None

    if request.method == 'POST':
        try:
            def safe_int(value):
                try:
                    # Mengatasi kasus nilai berupa string 'nan' dari form
                    if value in [None, '', 'nan']:
                        return None
                    return int(value) 
                except (ValueError, TypeError):
                    return None
            
            # Update field string dan date/numerik
            maintenance_instance.work_order = request.POST.get('work_order')
            maintenance_instance.location = request.POST.get('location')
            maintenance_instance.code = request.POST.get('code')
            maintenance_instance.problem = request.POST.get('problem')
            maintenance_instance.job_description = request.POST.get('job_description')
            maintenance_instance.mechanic = request.POST.get('mechanic')
            maintenance_instance.reference = request.POST.get('reference')
            
            date_finish_str = request.POST.get('date_finish')
            maintenance_instance.date_finish = datetime.date.fromisoformat(date_finish_str) if date_finish_str else None
            
            maintenance_instance.hm = safe_int(request.POST.get('hm'))
            maintenance_instance.km = safe_int(request.POST.get('km'))
            maintenance_instance.plan_hm_pre = safe_int(request.POST.get('plan_hm_pre'))
            
            maintenance_instance.save()
            
            messages.success(request, f"Data Work Order ({maintenance_instance.work_order}) berhasil diperbarui!")
            
        except Exception as e:
            error_message = f"Gagal menyimpan perubahan: {e}"
            messages.error(request, error_message)

    return maintenance_instance, error_message

# ===============================================
# FUNGSI 3: UPLOAD EXCEL (REVISI KRUSIAL)
# ===============================================

def process_excel_upload(request):
    """
    Memproses file Excel yang diunggah, membaca data, dan menyimpannya ke database.
    Menggunakan mapping untuk mencocokkan header Excel dengan field model.
    """
    if 'excel_file' not in request.FILES:
        return 'Tidak ada file yang dipilih.', False
    
    excel_file = request.FILES['excel_file']
    
    if not excel_file.name.endswith(('.xls', '.xlsx')):
        return 'Format file harus .xls atau .xlsx.', False
    
    try:
        # Baca data Excel
        df = pd.read_excel(excel_file)
        df.dropna(how='all', inplace=True) 
        
    except Exception as e:
        return f"Terjadi kesalahan saat membaca file Excel: {e}", False
        
    # 1. Validasi Header Excel
    missing_cols = [col for col in REQUIRED_EXCEL_COLUMNS if col not in df.columns]
    if missing_cols:
        return f"Header file tidak sesuai! Kolom wajib yang hilang: {', '.join(missing_cols)}.", False

    # 2. Proses dan Simpan Data
    success_count = 0
    failed_rows = []

    with transaction.atomic():
        for index, row in df.iterrows():
            try:
                data_to_save = {}

                # A. Ambil Unit Instance
                unit_id_val = str(row['Unit ID']).strip()
                try:
                    unit_instance = Unit.objects.get(Unit_ID=unit_id_val)
                    data_to_save['unit'] = unit_instance
                except Unit.DoesNotExist:
                    raise ValueError(f"Unit ID '{unit_id_val}' tidak ditemukan di database.")

                # B. Parsing Field Lain (Mapping Header ke Model Field)
                for excel_col, db_field in EXCEL_TO_DB_MAPPING.items():
                    # Lewati Unit ID
                    if excel_col == "Unit ID":
                        continue
                        
                    value = row.get(excel_col)
                    
                    # Cek nilai NaN/None dari Pandas
                    if pd.isna(value):
                        data_to_save[db_field] = None
                        continue

                    if 'date' in db_field:
                        # Parsing Tanggal
                        if isinstance(value, datetime.datetime):
                             data_to_save[db_field] = value.date()
                        else:
                             # Coba konversi dari string jika perlu
                             data_to_save[db_field] = pd.to_datetime(value, errors='coerce').date()
                             
                    elif db_field in ['hm', 'km', 'plan_hm_pre']:
                        # Konversi Numerik
                        data_to_save[db_field] = int(value) if value else None
                    else:
                        # Field Teks
                        data_to_save[db_field] = str(value).strip() if value else ''

                
                # C. Mencoba menemukan atau membuat data Maintenance berdasarkan Work Order
                # Menggunakan update_or_create agar data lama terupdate jika Work Order sudah ada
                Maintenance.objects.update_or_create(
                    work_order=data_to_save['work_order'],
                    defaults=data_to_save
                )

                success_count += 1
            except Exception as e:
                failed_rows.append(f"Baris {index + 2} (WO: {row.get('Work Order', 'N/A')}): {e}")
                
        # Handle Rollback jika ada baris yang gagal
        if failed_rows:
            transaction.set_rollback(True)
            error_summary = "\n".join(failed_rows[:5]) 
            return f"Upload DIBATALKAN. {len(failed_rows)} baris error. Error contoh: {error_summary}...", False

    return f"Upload BERHASIL! {success_count} data Maintenance telah diperbarui/disimpan.", True


# ===============================================
# FUNGSI 4: DOWNLOAD EXCEL (REVISI NAMA KOLOM)
# ===============================================

def generate_excel_download():
    """
    Mengambil semua data Maintenance dan mengembalikannya sebagai file Excel (BytesIO),
    menggunakan nama kolom Excel yang benar.
    """
    # Ambil semua data
    data = Maintenance.objects.all().select_related('unit').values(
        'date_in', 'work_order', 'unit__Unit_ID', 'location', 'code', 
        'problem', 'job_description', 'hm', 'km', 'date_finish', 
        'mechanic', 'plan_hm_pre', 'reference'
    )
    
    # Konversi ke Pandas DataFrame
    df = pd.DataFrame(list(data))
    
    # Ganti nama kolom dari database field ke Excel Header
    # Membalikkan mapping EXCEL_TO_DB_MAPPING untuk mendapatkan nama header yang diinginkan
    db_to_excel_mapping = {v: k for k, v in EXCEL_TO_DB_MAPPING.items()}
    df.rename(columns={
        'unit__Unit_ID': 'Unit ID', # Handle Unit ID secara manual karena formatnya berbeda
        **db_to_excel_mapping # Terapkan mapping untuk semua field lainnya
    }, inplace=True)
    
    # Urutan kolom yang sesuai dengan permintaan user
    ordered_columns = [
        "Date IN", "Work Order", "Unit ID", "Location", "Code", "Problem", 
        "Job Description", "HM", "KM", "Date Finish", "Mechanic", 
        "Plan HM Preventive", "Reference"
    ]
    df = df[ordered_columns] # Susun ulang kolom

    # Gunakan BytesIO untuk menyimpan file di memori
    output = BytesIO()
    
    # Simpan DataFrame ke Excel
    writer = pd.ExcelWriter(output, engine='xlsxwriter')
    df.to_excel(writer, index=False, sheet_name='Data Maintenance')
    writer.close()
    
    output.seek(0)
    return output