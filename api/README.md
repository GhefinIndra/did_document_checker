# DID Document Checker API

FastAPI backend untuk ekstraksi dan validasi dokumen commissioning test. Menyediakan endpoint untuk pemisahan PDF, OCR, ekstraksi data, dan validasi lintas dokumen.

## Menjalankan Lokal

```bash
cd api
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -U pip
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 1234 --reload
```

## Konfigurasi

Gunakan `api/.env` untuk menyimpan kredensial dan API key:
- `X_API_KEY`
- `URL_CUSTOM_LLM_APILOGY` dan `TOKEN_CUSTOM_LLM_APILOGY`
- `URL_CUSTOM_LMM` dan `TOKEN_CUSTOM_LMM`
- `URL_CUSTOM_NANONETS` dan `TOKEN_CUSTOM_NANONETS`

## Endpoint Utama

- `POST /DID_AI/extract_document_name_pdf`
- `GET /DID_AI/get_bact_cover_check`
- `GET /DID_AI/get_bact_checklist_check`
- `GET /DID_AI/get_bact_commissioning_signed`
- `GET /DID_AI/get_barang_tiba`
- `GET /DID_AI/validate_boq_attachment`
- `GET /DID_AI/get_form_opm`
- `GET /DID_AI/extract_text_and_image_data`
- `GET /DID_AI/get_hasil_ukur_otdr`
- `GET /DID_AI/get_surat_perizinan`
- `GET /DID_AI/get_laporan_waspang_summary`
