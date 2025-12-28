# API Endpoints with validation info - BASED ON ACTUAL CODE
VALIDATION_ENDPOINTS = {
    "Cover BACT": {
        "endpoint": "/DID_AI/get_bact_cover_check",
        "display_name": "Cover Dokumen Berita Acara Commissioning Test BACT",
        "validations": [
            "**Header Validation**: Ekstraksi header menggunakan multimodal LLM dari cover image, validasi field PROYEK, KONTRAK, SURAT_PESANAN, WITEL, LOKASI, PELAKSANA terhadap Excel reference."
        ]
    },
    "Checklist": {
        "endpoint": "/DID_AI/get_bact_checklist_check",
        "display_name": "Checklist Verifikasi BA Test Commissioning",
        "validations": [
            "**Header Validation**: Validasi field PROYEK, KONTRAK, SURAT_PESANAN, WITEL, LOKASI, PELAKSANA terhadap Excel reference.",
            "**Waspang Company Check**: Validasi perusahaan waspang terhadap whitelist (PT. Telkom Indonesia atau PT Infrastruktur Telekomunikasi Indonesia), case-insensitive.",
            "**Signature Verification**: Menggunakan multimodal LLM untuk deteksi keberadaan tanda tangan dan ekstraksi tanggal signature.",
            "**Signature Validation**: Validasi kualitas/autentisitas tanda tangan menggunakan multimodal LLM.",
            "**Date Range Validation**: Validasi tanggal signature checklist berada dalam range antara tanggal Surat Pesanan (dari Waspang) dan tanggal signature Waspang.",
            "**File Existence Check**: Mengecek keberadaan file pendukung yang disebutkan dalam list_OK terhadap file di folder temp_uploads."
        ]
    },
    "BACT Signed": {
        "endpoint": "/DID_AI/get_bact_commissioning_signed",
        "display_name": "Berita Acara Commissioning Test BACT Document Content",
        "validations": [
            "**Header Validation**: Validasi header (data diambil dari Checklist document, bukan dari BACT itu sendiri).",
            "**Waspang Company Check**: Validasi perusahaan waspang (data diambil dari Checklist document).",
            "**Signature Validation**: Menggunakan multimodal LLM pada BACT image untuk validasi tanda tangan.",
            "**Date Range Validation**: Validasi tanggal BACT berada dalam range antara tanggal Surat Pesanan dan tanggal signature Waspang.",
            "**Data Extraction**: Ekstraksi BACT content info menggunakan multimodal LLM dari image."
        ]
    },
    "Barang Tiba": {
        "endpoint": "/DID_AI/get_barang_tiba",
        "display_name": "Berita Acara Barang Tiba di Lokasi",
        "validations": [
            "**Header Validation**: Validasi field PROYEK, KONTRAK, SURAT_PESANAN, WITEL, LOKASI, PELAKSANA terhadap Excel reference.",
            "**Waspang Company Check**: Validasi perusahaan waspang terhadap whitelist.",
            "**Signature Verification & Validation**: Sign check dan signature validation menggunakan multimodal LLM.",
            "**Date Range Validation**: Validasi tanggal Barang Tiba berada dalam range antara tanggal Surat Pesanan dan tanggal signature Waspang.",
            "**Volume vs BOQ Validation**: Matching items Barang Tiba dengan BOQ menggunakan normalized string comparison, validasi volume_barang harus sama dengan realisasi_boq (exact match). Returns valid/invalid per item.",
            "**BOQ Calculation**: Ekstraksi designator, drm, realisasi dari BOQ, hitung selisih = drm - realisasi. Support Indonesian number format (dots as thousands separators)."
        ]
    },
    "Form OPM": {
        "endpoint": "/DID_AI/get_form_opm",
        "display_name": "Form Pengukuran OPM",
        "validations": [
            "**Header Validation**: Ekstraksi header menggunakan multimodal LLM dari image, validasi terhadap Excel reference.",
            "**Waspang Company Check": Ekstraksi perusahaan waspang menggunakan multimodal LLM dari image, validasi terhadap whitelist.",
            "**Signature Verification & Validation**: Sign check dan signature validation.",
            "**Date Range Validation**: Validasi tanggal signature Form OPM dalam range reference dates.",
            "**P-Out vs Final Value Validation**: Formula abs(p_out) <= final_value + 2.5 dB, returns OK/NOT OK per measurement row. Threshold: 2.5 dB tolerance.",
            "**Table Extraction**: Crop image menggunakan YOLO coordinates, ekstraksi tabel menggunakan multimodal LLM (p_out, final_value per row).",
            "**Cable Length Extraction**: Ekstraksi panjang_kabel (meter) dengan regex fallback."
        ]
    },
    "BOQ Attachment": {
        "endpoint": "/DID_AI/validate_boq_attachment",
        "display_name": "Lampiran Berita Acara Commissioning Test Bill of Quantity BoQ",
        "validations": [
            "**BOQ Formula Validation**: Formula calculated_realisasi = drm + tambah - kurang, validasi is_valid = (calculated == actual), exact match required per item.",
            "**Multimodal Table Extraction**: Ekstraksi entire BOQ table (NO, DESIGNATOR, DRM, REALISASI, TAMBAH, KURANG) menggunakan multimodal LLM. Indonesian number format handling (dots → removed, dash → 0).",
            "**Header Validation**: Ekstraksi header dari BOQ text menggunakan OCR, validasi terhadap Excel reference.",
            "**Waspang Company Check**: Ekstraksi waspang dari BOQ text, validasi terhadap whitelist.",
            "**Signature Validation**: Signature quality check dan date extraction menggunakan multimodal LLM.",
            "**Date Range Validation": Validasi tanggal signature BOQ dalam range reference dates."
        ]
    },
    "Evidence OPM": {
        "endpoint": "/DID_AI/extract_text_and_image_data",
        "display_name": "Evidence Pengukuran OPM",
        "validations": [
            "**Table Extraction": Ekstraksi tabel hasil pengukuran dari gambar evidence menggunakan OCR.",
            "**Image Cropping**: Crop setiap evidence image, report success rate. Failed crops akan di-report sebagai error."
        ]
    },
    "Surat Perizinan": {
        "endpoint": "/DID_AI/get_surat_perizinan",
        "display_name": "Surat Keterangan Perizinan Pekerjaan Proyek",
        "validations": [
            "**Signature Verification & Validation": Sign check dan signature validation.",
            "**Date Range Validation**: Validasi tanggal signature surat perizinan dalam range reference dates.",
            "**Date Logic Validation 1**: tanggal_mulai > tanggal_barang_tiba (cross-document, data dari Berita Acara Barang Tiba). Returns validation_tanggal_mulai: valid/invalid.",
            "**Date Logic Validation 2**: tanggal_tanda_tangan >= tanggal_kontrak (data dari Cover BACT). Returns validation_ttd: valid/invalid.",
            "**Cross-Document Extraction**: Ekstraksi data dari 3 dokumen berbeda (Surat Perizinan, Berita Acara Barang Tiba, Cover BACT)."
        ]
    },
    "Ukur OTDR": {
        "endpoint": "/DID_AI/get_hasil_ukur_otdr",
        "display_name": "Hasil Ukur OTDR",
        "validations": [
            "**Header Validation**: Ekstraksi header menggunakan multimodal LLM dari image, validasi terhadap Excel reference.",
            "**Cable Length Validation**: kabel1 = panjang kabel dari Form OPM (meter), kabel2 = end_distance dari OTDR table (km converted to meter). Formula: selisih = abs(kabel1 - kabel2). Threshold: 80 meters. Returns VALID if selisih <= 80m, else INVALID.",
            "**Table Extraction**: Ekstraksi OTDR event table (end_distance dan metrics) menggunakan multimodal LLM.",
            "**OTDR Info Extraction**: Ekstraksi OTDR info dari text menggunakan OCR."
        ]
    },
    "Waspang": {
        "endpoint": "/DID_AI/get_laporan_waspang_summary",
        "display_name": "Laporan Pekerjaan Selesai 100",
        "validations": [
            "**Waspang Company Check": Ekstraksi perusahaan waspang menggunakan multimodal LLM dari image, validasi terhadap whitelist.",
            "**Signature Verification & Validation": Sign check dan signature validation.",
            "**Data Extraction": Ekstraksi nomor_kontrak, nomor_pesanan, site_id, tanggal_tanda_tangan, nama_tanda_tangan_waspang_telkom.",
            "**Note**: Dokumen ini digunakan sebagai REFERENCE untuk date validation di dokumen lain (provides Surat Pesanan date dan Waspang signature date)."
        ]
    }
}

# Description for main page - based on actual validation types
SYSTEM_DESCRIPTION = """
**DID Document Checker** adalah sistem validasi otomatis untuk dokumen Commissioning Test.

**Jenis-Jenis Validasi yang Tersedia:**

**1. Header Validation**
Memvalidasi field header dokumen (PROYEK, KONTRAK, SURAT_PESANAN, WITEL, LOKASI, PELAKSANA) terhadap data Excel reference. Ekstraksi menggunakan OCR atau multimodal LLM dari image. Returns mismatch details (expected vs found value).

**2. Waspang Company Check**
Validasi perusahaan waspang terhadap whitelist approved companies: PT. Telkom Indonesia atau PT Infrastruktur Telekomunikasi Indonesia. Comparison case-insensitive.

**3. Signature Verification & Validation**
- **Signature Verification**: Deteksi keberadaan tanda tangan, ekstraksi tanggal signature
- **Signature Validation**: Validasi kualitas/autentisitas tanda tangan
Menggunakan multimodal LLM untuk analisis image.

**4. Date Range Validation**
Validasi tanggal signature dokumen berada dalam range antara tanggal Surat Pesanan (start) dan tanggal signature Waspang (end). Reference dates diambil dari dokumen Waspang.

**5. BOQ Formula Validation**
Formula: calculated_realisasi = drm + tambah - kurang. Validasi calculated == actual_realisasi (exact match required per item). Support Indonesian number format (dots as thousands separators, dash → 0).

**6. Volume vs BOQ Validation**
Matching items Barang Tiba dengan BOQ menggunakan normalized string comparison. Validasi volume_barang harus sama dengan realisasi_boq (exact match). Returns valid/invalid per item.

**7. Cable Length Validation (OTDR)**
Membandingkan panjang kabel dari Form OPM (meter) vs OTDR end_distance (km converted to meter). Formula: selisih = abs(kabel1 - kabel2). Threshold: 80 meters. Returns VALID if selisih <= 80m, else INVALID.

**8. P-Out vs Final Value Validation (Form OPM)**
Formula: abs(p_out) <= final_value + 2.5 dB. Returns OK/NOT OK per measurement row. Threshold: 2.5 dB tolerance.

**9. Date Logic Validation (Surat Perizinan)**
- Validation 1: tanggal_mulai > tanggal_barang_tiba (cross-document)
- Validation 2: tanggal_tanda_tangan >= tanggal_kontrak (from Excel)

**10. File Existence Check (Checklist)**
Mengecek keberadaan file pendukung yang disebutkan dalam list_OK terhadap file di folder temp_uploads.

**Lihat tab System Information untuk detail validasi per dokumen.**
"""
