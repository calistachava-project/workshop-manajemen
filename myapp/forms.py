# myapp/forms.py

from django import forms
from .models import Maintenance, Unit
import datetime

class MaintenanceNewForm(forms.ModelForm):
    # Field tambahan untuk Unit ID (tidak ada di model Maintenance, tapi diperlukan untuk lookup)
    # Ini akan menjadi field teks wajib (required)
    unit_id = forms.CharField(
        max_length=20,
        required=True,
        label='Unit ID',
        widget=forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Masukkan Unit ID'})
    )
    
    # Override field date_in agar memiliki nilai default hari ini
    date_in = forms.DateField(
        initial=datetime.date.today(),
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control', 'required': 'required'})
    )

    # Override widget default untuk semua field agar terlihat bagus (menggunakan class form-control)
    # Anda bisa mengatur semua field di sini, tetapi yang paling penting adalah memastikan widget-nya benar.
    
    work_order = forms.CharField(widget=forms.TextInput(attrs={'class': 'form-control'}))
    location = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    code = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    problem = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}))
    job_description = forms.CharField(widget=forms.Textarea(attrs={'class': 'form-control', 'rows': 3}))
    hm = forms.IntegerField(required=False, widget=forms.NumberInput(attrs={'class': 'form-control'}))
    km = forms.IntegerField(required=False, widget=forms.NumberInput(attrs={'class': 'form-control'}))
    date_finish = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}))
    mechanic = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))
    plan_hm_pre = forms.IntegerField(required=False, widget=forms.NumberInput(attrs={'class': 'form-control'}))
    reference = forms.CharField(required=False, widget=forms.TextInput(attrs={'class': 'form-control'}))


    class Meta:
        model = Maintenance
        # Sertakan semua field dari model Maintenance, kecuali 'unit' yang akan kita atur manual
        # dan 'id' (primary key)
        fields = [
            'date_in', 'work_order', 'location', 'code', 'problem', 
            'job_description', 'hm', 'km', 'date_finish', 'mechanic', 
            'plan_hm_pre', 'reference'
        ]

    # Custom clean method untuk Unit ID dan Work Order
    def clean(self):
        cleaned_data = super().clean()
        unit_id_val = cleaned_data.get('unit_id')
        work_order_val = cleaned_data.get('work_order')

        # 1. Validasi Unit ID
        if unit_id_val:
            try:
                # Mencari Unit ID di database Unit
                unit_instance = Unit.objects.get(Unit_ID__iexact=unit_id_val)
                # Menyimpan Unit instance di cleaned_data untuk digunakan di view
                cleaned_data['unit'] = unit_instance
            except Unit.DoesNotExist:
                raise forms.ValidationError(
                    f"Unit ID '{unit_id_val}' tidak ditemukan di database Unit."
                )
        
        # 2. Validasi Duplikasi Work Order
        if work_order_val:
            # Pastikan Work Order belum ada saat membuat data baru
            if Maintenance.objects.filter(work_order__iexact=work_order_val).exists():
                raise forms.ValidationError(
                    f"Work Order '{work_order_val}' sudah ada di database."
                )

        return cleaned_data