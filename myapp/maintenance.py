import pandas as pd
from django.db import transaction, IntegrityError
from django.contrib import messages
from .models import Maintenance, Unit 
import warnings
import io 

warnings.filterwarnings("ignore", category=FutureWarning) 

def process_maintenance_upload(excel_file, request):
    """
    Memproses file Excel, membersihkan data, memvalidasi Foreign Key secara agresif, 
    dan menyimpan data Maintenance ke database.
    """
    total_uploaded = 0
    failed_rows = []

    # 1. Pembacaan File Excel
    try:
        file_data = excel_file.read()

        try:
            df = pd.read_csv(io.BytesIO(file_data))
            df.columns = df.iloc[0] # Mengambil baris pertama sebagai header
            df = df[1:].reset_index(drop=True) # Menghapus baris header dan reset index

        except Exception:
            df = pd.read_excel(io.BytesIO(file_data), header=1) 
        
    except Exception as e:
        messages.error(request, f"Gagal membaca file. Pastikan file adalah Excel (.xlsx) atau CSV (.csv): {str(e)}")
        return 0, []

    # Hapus baris yang semua nilainya NaN
    df.dropna(how='all', inplace=True) 
    
    # FIX HEADER: Konversi nama kolom ke string, hapus spasi, dan ganti karakter aneh
    df.columns = [str(col).strip().replace('\xa0', ' ') for col in df.columns]

    # DAFTAR KOLOM YANG WAJIB ADA
    expected_columns = [
        'Date IN', 'Work Order', 'Unit ID', 'Location', 'Code',
        'Problem', 'Job Description', 'HM', 'KM', 'Date Finish',
        'Mechanic', 'Plan Maintenance', 'Reference'
    ]
    
    missing_cols = [col for col in expected_columns if col not in df.columns]
    if missing_cols:
        messages.error(request, f"❌ Kolom hilang di Excel. Cek penulisan atau spasi: {', '.join(missing_cols)}.")
        # Tampilkan kolom yang ditemukan untuk debugging
        messages.warning(request, f"Kolom yang ditemukan: {df.columns.tolist()}") 
        return 0, []

    # 2. Data Cleaning dan Konversi Tipe Data
    
    df['Date IN'] = pd.to_datetime(df['Date IN'].astype(str).str.strip().replace('nan', '', regex=False), errors='coerce', dayfirst=False).dt.date
    df['Date Finish'] = pd.to_datetime(df['Date Finish'].astype(str).str.strip().replace('nan', '', regex=False), errors='coerce', dayfirst=False).dt.date

    df['HM'] = pd.to_numeric(df['HM'], errors='coerce').astype('Int64').where(pd.notna, None)
    df['KM'] = pd.to_numeric(df['KM'], errors='coerce').astype('Int64').where(pd.notna, None)
    df['Plan Maintenance'] = pd.to_numeric(df['Plan Maintenance'], errors='coerce').astype('Int64').where(pd.notna, None)
    
    text_cols = ['Work Order', 'Location', 'Code', 'Problem', 'Job Description', 'Mechanic', 'Reference']
    for col in text_cols:
        df[col] = df[col].fillna('').astype(str).str.strip()

    # --- 3. Proses Data dan Penyimpanan Massal ---

    maintenance_list = []
    
    with transaction.atomic():
        for index, row in df.iterrows():
            row_num = index + 2 
            unit_id_value = row.get('Unit ID')
            unit_obj = None 
            
            if pd.isna(unit_id_value):
                failed_rows.append(f"Baris {row_num}: Unit ID kosong.")
                continue

            try:
                # FIX UNIT ID KRUSIAL
                cleaned_unit_id_str = str(unit_id_value).replace('\xa0', '').strip()
                if not cleaned_unit_id_str:
                    raise ValueError("Nilai Unit ID kosong setelah pembersihan.")
                
                unit_float = float(cleaned_unit_id_str)
                cleaned_unit_id = int(unit_float)
                
                # Mencari objek Unit menggunakan NAMA KOLOM Unit_ID secara eksplisit
                unit_obj = Unit.objects.get(Unit_ID=cleaned_unit_id) 

            except ValueError:
                failed_rows.append(f"Baris {row_num}: Unit ID '{unit_id_value}' harus berupa angka.")
                continue
            except Unit.DoesNotExist:
                failed_rows.append(f"Baris {row_num}: Unit ID '{cleaned_unit_id}' tidak ditemukan di database Unit. (PASTIKAN UNIT SUDAH DI-UPLOAD)")
                continue
            
            # --- Validasi Kolom Wajib Diisi ---
            date_in_val = row.get('Date IN')
            work_order_val = row.get('Work Order')

            if pd.isna(date_in_val) or date_in_val is None:
                failed_rows.append(f"Baris {row_num}: Kolom Date IN wajib diisi dan format harus benar.")
                continue
            
            if not work_order_val: 
                 failed_rows.append(f"Baris {row_num}: Kolom Work Order wajib diisi.")
                 continue

            # 3.3 Buat objek Maintenance
            try:
                maintenance_list.append(
                    Maintenance(
                        date_in=date_in_val,
                        work_order=work_order_val,
                        unit=unit_obj, 
                        location=row.get('Location'),
                        code=row.get('Code'),
                        problem=row.get('Problem'),
                        job_description=row.get('Job Description'),
                        hm=row.get('HM'),
                        km=row.get('KM'),
                        date_finish=None if pd.isna(row.get('Date Finish')) else row.get('Date Finish'),
                        mechanic=row.get('Mechanic'),
                        plan_hm_pre=row.get('Plan Maintenance'), 
                        reference=row.get('Reference')
                    )
                )
            except Exception as e:
                failed_rows.append(f"Baris {row_num}: Gagal membuat objek Maintenance: {str(e)}")
                continue

        # Penyimpanan Massal (Bulk Creation)
        if maintenance_list:
            Maintenance.objects.bulk_create(maintenance_list)
            total_uploaded = len(maintenance_list)
        
    return total_uploaded, failed_rows