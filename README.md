# DID Document Checker

DID Document Checker adalah sistem validasi dokumen commissioning test. Aplikasi ini menerima PDF (dan opsional Excel reference), melakukan pemisahan halaman, OCR, ekstraksi data terstruktur, lalu menjalankan serangkaian validasi berbasis aturan dan LLM.

## Fitur Utama

- Pemisahan PDF per halaman dan OCR untuk ekstraksi konten
- Deteksi jenis dokumen dan ekstraksi field kunci
- Validasi header terhadap Excel reference
- Validasi perusahaan waspang, tanda tangan, dan rentang tanggal
- Validasi BOQ dan barang tiba (volume dan perhitungan)
- Validasi Form OPM dan OTDR (kabel, nilai pengukuran)
- Antarmuka Streamlit untuk upload dan melihat hasil
- API berbasis FastAPI dengan autentikasi x-api-key

## Struktur Proyek

- `api/` FastAPI backend dan pipeline ekstraksi/validasi
- `ui/` Streamlit UI untuk pengujian dan validasi dokumen
- `docker-compose.yml` menjalankan API dan UI

## Persyaratan

- Python 3.8+ (untuk API)
- Python 3.9+ (untuk UI Streamlit)
- Docker (opsional, untuk menjalankan via docker-compose)

## Menjalankan dengan Docker

```bash
docker compose up --build
```

- API: `http://localhost:1234`
- UI: `http://localhost:8501`

## Menjalankan Lokal

### API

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

### UI

```bash
cd ui
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -U pip
pip install -r requirements.txt
streamlit run streamlit_api_tester.py
```

## Konfigurasi Environment

Buat file `.env` untuk API dan UI sesuai kebutuhan.

### `api/.env`

- `X_API_KEY`
- `URL_CUSTOM_LLM_APILOGY`
- `TOKEN_CUSTOM_LLM_APILOGY`
- `URL_CUSTOM_LMM`
- `TOKEN_CUSTOM_LMM`
- `URL_CUSTOM_NANONETS`
- `TOKEN_CUSTOM_NANONETS`

### `ui/.env`

- `X_API_KEY`
- `LOGIN_USERNAME`
- `LOGIN_PASSWORD`

## Endpoint Inti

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

## Catatan Data

- File sementara disimpan di `api/temp_uploads/`
- Hindari menyimpan kredensial ke repository
