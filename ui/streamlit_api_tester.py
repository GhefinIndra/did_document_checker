import streamlit as st
import requests
import time
from pathlib import Path
import os
from dotenv import load_dotenv
from typing import List, Dict, Any

# Load environment variables
load_dotenv('.env', override=True)

# Page config
st.set_page_config(
    page_title="DID Document Checker",
    page_icon="📄",
    layout="wide"
)

# Initialize session state
if 'api_key' not in st.session_state:
    st.session_state.api_key = os.getenv('X_API_KEY', '')
if 'results' not in st.session_state:
    st.session_state.results = None
if 'logged_in' not in st.session_state:
    st.session_state.logged_in = False
if 'current_page' not in st.session_state:
    st.session_state.current_page = 'home'

# API Configuration
BASE_URL = "http://api:1234"

# API Endpoints with validation info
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
            "**Waspang Company Check**: Ekstraksi perusahaan waspang menggunakan multimodal LLM dari image, validasi terhadap whitelist.",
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
            "**Date Range Validation**: Validasi tanggal signature BOQ dalam range reference dates."
        ]
    },
    "Evidence OPM": {
        "endpoint": "/DID_AI/extract_text_and_image_data",
        "display_name": "Evidence Pengukuran OPM",
        "validations": [
            "**Table Extraction**: Ekstraksi tabel hasil pengukuran dari gambar evidence menggunakan OCR.",
            "**Image Cropping**: Crop setiap evidence image, report success rate. Failed crops akan di-report sebagai error."
        ]
    },
    "Surat Perizinan": {
        "endpoint": "/DID_AI/get_surat_perizinan",
        "display_name": "Surat Keterangan Perizinan Pekerjaan Proyek",
        "validations": [
            "**Signature Verification & Validation**: Sign check dan signature validation.",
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
            "**Waspang Company Check**: Ekstraksi perusahaan waspang menggunakan multimodal LLM dari image, validasi terhadap whitelist.",
            "**Signature Verification & Validation**: Sign check dan signature validation.",
            "**Data Extraction**: Ekstraksi nomor_kontrak, nomor_pesanan, site_id, tanggal_tanda_tangan, nama_tanda_tangan_waspang_telkom.",
            "**Note**: Dokumen ini digunakan sebagai REFERENCE untuk date validation di dokumen lain (provides Surat Pesanan date dan Waspang signature date)."
        ]
    }
}

def get_document_display_name(validation_key: str, extraction_data: Dict = None) -> str:
    """
    Get display name from extraction data based on validation endpoint key.
    Falls back to validation_key if extraction data not available.
    """
    if not extraction_data or "results" not in extraction_data:
        return validation_key

    # Mapping validation endpoint key to extraction document type patterns
    endpoint_to_pattern = {
        "Cover BACT": "Cover Dokumen Berita Acara Commissioning Test BACT",
        "BACT Signed": "Berita Acara Commissioning Test BACT Document Content",
        "Checklist": "Checklist Verifikasi BA Test Commissioning",
        "Barang Tiba": "Berita Acara Barang Tiba di Lokasi",
        "BOQ Attachment": "Lampiran Berita Acara Commissioning Test Bill of Quantity BoQ",
        "Waspang": "Laporan Pekerjaan Selesai 100",
        "Form OPM": "Form Pengukuran OPM",
        "Evidence OPM": "Evidence Pengukuran OPM",
        "Ukur OTDR": "Hasil Ukur OTDR",
        "Surat Perizinan": "Surat Keterangan Perizinan Pekerjaan Proyek"
    }

    pattern = endpoint_to_pattern.get(validation_key)
    if not pattern:
        return validation_key

    # Find matching document in extraction results
    for data in extraction_data["results"].values():
        if data.get("success"):
            doc_type = data.get("document_type", "")
            if pattern in doc_type or doc_type in pattern:
                return doc_type

    # Fallback to validation key if not found
    return validation_key

def get_page_number(validation_key: str, extraction_data: Dict = None) -> str:
    """
    Get page number from extraction data based on validation endpoint key.
    Returns page number string (e.g., "3") or None if not found.
    """
    if not extraction_data or "results" not in extraction_data:
        return None

    # Mapping validation endpoint key to extraction document type patterns
    endpoint_to_pattern = {
        "Cover BACT": "Cover Dokumen Berita Acara Commissioning Test BACT",
        "BACT Signed": "Berita Acara Commissioning Test BACT Document Content",
        "Checklist": "Checklist Verifikasi BA Test Commissioning",
        "Barang Tiba": "Berita Acara Barang Tiba di Lokasi",
        "BOQ Attachment": "Lampiran Berita Acara Commissioning Test Bill of Quantity BoQ",
        "Waspang": "Laporan Pekerjaan Selesai 100",
        "Form OPM": "Form Pengukuran OPM",
        "Evidence OPM": "Evidence Pengukuran OPM",
        "Ukur OTDR": "Hasil Ukur OTDR",
        "Surat Perizinan": "Surat Keterangan Perizinan Pekerjaan Proyek"
    }

    pattern = endpoint_to_pattern.get(validation_key)
    if not pattern:
        return None

    # Find matching document in extraction results and get page number
    for data in extraction_data["results"].values():
        if data.get("success"):
            doc_type = data.get("document_type", "")
            if pattern in doc_type or doc_type in pattern:
                return data.get("page_number")

    return None

def validate_response(doc_name: str, response: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate response and extract invalid fields
    Returns: {"valid": bool, "errors": [list of error messages]}
    """
    errors = []

    # Common validations
    if response.get("status") != "success":
        errors.append(f"Status: {response.get('status', 'unknown')}")

    # Header validation
    header_val = response.get("header_validation", {})
    if isinstance(header_val, dict) and not header_val.get("header_valid", True):
        header_details = header_val.get("header_validation", {})
        for field, result in header_details.items():
            if isinstance(result, dict) and not result.get("valid", True):
                expected = result.get("expected", "N/A")
                found = result.get("found", "N/A")
                errors.append(f"Header {field}: expected '{expected}' but found '{found}'")

    # Waspang validation
    waspang = response.get("waspang_valid", {})
    if isinstance(waspang, dict) and not waspang.get("is_valid", True):
        errors.append(f"Waspang invalid: {waspang.get('perusahaan_waspang', 'N/A')}")

    waspang_check = response.get("waspang_check", {})
    if isinstance(waspang_check, dict) and not waspang_check.get("is_valid", True):
        errors.append(f"Waspang check invalid: {waspang_check.get('perusahaan_waspang', 'N/A')}")

    # Date validation
    date_val = response.get("date_validation", {})
    if isinstance(date_val, dict) and not date_val.get("is_valid_range", True):
        errors.append(f"Date: {date_val.get('validation_message', 'invalid range')}")

    # Signature validation
    sig_val = response.get("signature_validation", {})
    if isinstance(sig_val, dict):
        if sig_val.get("waspang_signature_valid") == False or sig_val.get("waspang_telkom_signature_valid") == False:
            errors.append("Signature: Waspang signature invalid")
        if sig_val.get("pelaksana_signature_valid") == False or sig_val.get("waspang_mitra_signature_valid") == False:
            errors.append("Signature: Pelaksana/Mitra signature invalid")
        if sig_val.get("waspang_pendamping_signature_valid") == False:
            errors.append("Signature: Waspang pendamping invalid")

    # Specific validations per document
    if doc_name == "Barang Tiba":
        validated_items = response.get("validated_items", [])
        invalid_items = [item for item in validated_items if item.get("validation") == "invalid"]
        if invalid_items:
            errors.append(f"Volume mismatch: {len(invalid_items)} items invalid")

    elif doc_name == "BOQ Attachment":
        boq_items = response.get("boq_barang", [])
        invalid_boq = [item for item in boq_items if not item.get("is_valid", True)]
        if invalid_boq:
            errors.append(f"BOQ calculation: {len(invalid_boq)} items invalid")

    elif doc_name == "Form OPM":
        keterangan = response.get("signature_verification", {}).get("keterangan", [])
        not_ok = [k for k in keterangan if k.get("keterangan") == "NOT OK"]
        if not_ok:
            errors.append(f"OPM measurement: {len(not_ok)} items NOT OK")

    elif doc_name == "Surat Perizinan":
        if response.get("laporan_info", {}).get("validation_tanggal_mulai") == "invalid":
            errors.append("Tanggal mulai invalid (must be > tanggal barang tiba)")
        if response.get("laporan_info", {}).get("validation_ttd") == "invalid":
            errors.append("Tanggal TTD invalid (must be >= tanggal kontrak)")

    elif doc_name == "Ukur OTDR":
        if response.get("validasi kabel") == "INVALID":
            selisih = response.get("selisih", 0)
            errors.append(f"Cable validation failed: difference {selisih}m (max 80m)")

    elif doc_name == "Evidence OPM":
        failed = response.get("failed_crops", 0)
        if failed > 0:
            errors.append(f"OCR processing: {failed} crops failed")

    return {
        "valid": len(errors) == 0,
        "errors": errors
    }

def call_extraction_api(files: List, api_key: str) -> tuple[bool, dict]:
    """
    Call extraction API to split documents
    Returns: (success: bool, response_data: dict)
    """
    try:
        headers = {"x-api-key": api_key}
        files_data = []

        for file in files:
            file.seek(0)  # Reset file pointer
            files_data.append(("files", (file.name, file.read(), file.type)))

        response = requests.post(
            f"{BASE_URL}/DID_AI/extract_document_name_pdf",
            headers=headers,
            files=files_data,
            timeout=300
        )

        if response.status_code == 200:
            return True, response.json()
        else:
            st.error(f"Extraction failed: HTTP {response.status_code}")
            st.error(f"Response: {response.text[:500]}")
            return False, {}

    except Exception as e:
        st.error(f"Extraction API error: {str(e)}")
        return False, {}

def call_validation_apis(api_key: str) -> Dict[str, Any]:
    """
    Call all validation APIs
    Returns: Dict with results per document
    """
    headers = {"x-api-key": api_key}
    results = {}

    progress_bar = st.progress(0)
    status_text = st.empty()

    total = len(VALIDATION_ENDPOINTS)

    for idx, (doc_name, config) in enumerate(VALIDATION_ENDPOINTS.items()):
        endpoint = config["endpoint"]
        status_text.text(f"Checking {doc_name}...")

        # Retry logic for handling timing issues
        max_retries = 2
        retry_delay = 2

        for attempt in range(max_retries):
            try:
                response = requests.get(
                    f"{BASE_URL}{endpoint}",
                    headers=headers,
                    timeout=120
                )

                if response.status_code == 200:
                    results[doc_name] = {
                        "success": True,
                        "data": response.json()
                    }
                    break  # Success, exit retry loop

                elif response.status_code == 404 and attempt < max_retries - 1:
                    # File might not be ready yet, retry after delay
                    status_text.text(f"Checking {doc_name}... (retry {attempt + 1}/{max_retries})")
                    time.sleep(retry_delay)
                    continue

                else:
                    results[doc_name] = {
                        "success": False,
                        "error": f"HTTP {response.status_code}: {response.text[:200]}"
                    }
                    break

            except Exception as e:
                if attempt < max_retries - 1:
                    status_text.text(f"Checking {doc_name}... (retry {attempt + 1}/{max_retries})")
                    time.sleep(retry_delay)
                    continue
                else:
                    results[doc_name] = {
                        "success": False,
                        "error": str(e)
                    }

        progress_bar.progress((idx + 1) / total)

    progress_bar.empty()
    status_text.empty()

    return results

def show_login_page():
    """Display login page"""
    st.markdown("<br><br>", unsafe_allow_html=True)

    col1, col2, col3 = st.columns([1, 2, 1])

    with col2:
        st.markdown("<h1 style='text-align: center;'>📄 DID Document Checker</h1>", unsafe_allow_html=True)
        st.markdown("<p style='text-align: center; color: gray;'>Sistem Validasi Dokumen Otomatis</p>", unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)

        with st.form("login_form"):
            username = st.text_input("Username", placeholder="Enter username")
            password = st.text_input("Password", type="password", placeholder="Enter password")

            col_a, col_b, col_c = st.columns([1, 2, 1])
            with col_b:
                submit = st.form_submit_button("Login", use_container_width=True, type="primary")

            if submit:
                # Load credentials from environment variables without fallback values
                expected_username = os.getenv('LOGIN_USERNAME')
                expected_password = os.getenv('LOGIN_PASSWORD')
                
                # Check if environment variables are set
                if expected_username is None or expected_password is None:
                    st.error("❌ Environment variables LOGIN_USERNAME and LOGIN_PASSWORD must be set in .env file")
                    st.stop()
                
                if username == expected_username and password == expected_password:
                    st.session_state.logged_in = True
                    st.success("✅ Login successful!")
                    time.sleep(0.5)
                    st.rerun()
                else:
                    st.error("❌ Invalid username or password")

def show_home_page():
    """Display home/info page"""
    st.title("📄 DID Document Checker")
    st.markdown("### Sistem Validasi Dokumen Commissioning Test Otomatis")

    # Navigation tabs
    tab1, tab2 = st.tabs(["📋 Document Checker", "ℹ️ System Information"])

    with tab1:
        show_checker_page()

    with tab2:
        show_info_page()

def show_info_page():
    """Display system information and supported validations"""
    st.markdown("## 📚 Fitur Validasi yang Tersedia")
    st.markdown("Sistem ini mendukung validasi otomatis untuk dokumen-dokumen berikut:")

    st.markdown("<br>", unsafe_allow_html=True)

    for idx, (doc_name, config) in enumerate(VALIDATION_ENDPOINTS.items(), 1):
        display_name = config.get('display_name', doc_name)
        with st.expander(f"{idx}. {display_name}", expanded=False):
            st.markdown(f"**Endpoint:** `{config['endpoint']}`")
            st.markdown("**Fitur Validasi:**")
            for validation in config["validations"]:
                st.markdown(f"{validation}")
                st.markdown("")  # Add spacing between validations

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("---")

    # Summary statistics
    col1, col2 = st.columns(2)
    with col1:
        st.metric("Total Dokumen Didukung", len(VALIDATION_ENDPOINTS))
    with col2:
        total_validations = sum(len(config["validations"]) for config in VALIDATION_ENDPOINTS.values())
        st.metric("Total Jenis Validasi", total_validations)

    st.markdown("<br>", unsafe_allow_html=True)
    st.info("💡 **Tip:** Upload dokumen PDF beserta Excel reference untuk validasi otomatis semua dokumen sekaligus.")

def show_checker_page():
    """Display main document checker page"""
    st.markdown("Upload dokumen PDF dan/atau Excel untuk validasi otomatis")

    # System description (collapsible)
    with st.expander("ℹ️ Tentang Sistem DID Document Checker", expanded=False):
        st.markdown("""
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
        """)

    st.markdown("<br>", unsafe_allow_html=True)

    # Main content
    col1, col2 = st.columns([2, 1])

    with col1:
        st.subheader("📤 Upload Documents")

        # PDF uploader
        uploaded_pdf = st.file_uploader(
            "Upload PDF Document",
            type=["pdf"],
            accept_multiple_files=True,
            help="Upload PDF dokumen commissioning test",
            key="pdf_uploader"
        )

        # Excel uploader
        uploaded_excel = st.file_uploader(
            "Upload Excel Reference",
            type=["xlsx", "xls"],
            accept_multiple_files=False,
            help="Upload file Excel sebagai reference data",
            key="excel_uploader"
        )

        # Combine all uploaded files
        uploaded_files = []
        if uploaded_pdf:
            uploaded_files.extend(uploaded_pdf)
        if uploaded_excel:
            uploaded_files.append(uploaded_excel)

        if uploaded_files:
            st.success(f"✅ {len(uploaded_files)} file(s) uploaded")
            for file in uploaded_files:
                st.text(f"  • {file.name}")

    with col2:
        st.subheader("🚀 Actions")

        check_button = st.button(
            "🔍 Check Documents",
            type="primary",
            use_container_width=True,
            disabled=not uploaded_files
        )

        if st.button("🗑️ Clear Results", use_container_width=True):
            st.session_state.results = None
            st.rerun()

        if st.button("🚪 Logout", use_container_width=True):
            st.session_state.logged_in = False
            st.session_state.results = None
            st.rerun()

    st.divider()

    # Process documents
    if check_button:
        with st.spinner("🔄 Processing documents..."):

            # Step 1: Extract documents
            st.info("📑 Step 1/2: Extracting and splitting documents...")
            extraction_success, extraction_data = call_extraction_api(uploaded_files, st.session_state.api_key)

            if not extraction_success:
                st.error("❌ Document extraction failed!")
                st.stop()

            # Show extraction results
            with st.expander("🔍 View Extraction Results", expanded=False):
                st.json(extraction_data)

            st.success("✅ Documents extracted successfully")

            # Show extracted files info
            if "results" in extraction_data:
                results = extraction_data["results"]
                extracted_docs = []
                for page, data in results.items():
                    if data.get("success"):
                        doc_type = data.get("document_type", "unknown")
                        extracted_docs.append(doc_type)

                if extracted_docs:
                    st.info(f"📄 Extracted {len(extracted_docs)} documents: {', '.join(set(extracted_docs))}")

            # Wait for files to be fully written to disk
            st.info("⏳ Waiting for files to be written to disk...")
            time.sleep(3)  # Increased delay to ensure files are ready

            # Step 2: Validate all documents
            st.info("🔍 Step 2/2: Validating all documents...")
            results = call_validation_apis(st.session_state.api_key)
            st.session_state.results = results
            st.session_state.extraction_data = extraction_data  # Save extraction data for document names

    # Display results
    if st.session_state.results:
        st.subheader("📊 Validation Results")

        # Get extraction data for document names
        extraction_data = st.session_state.get('extraction_data', None)

        # Analyze ALL results (valid and invalid)
        all_docs = []
        invalid_count = 0

        for doc_name, result in st.session_state.results.items():
            # Get display name and page number from extraction data
            display_name = get_document_display_name(doc_name, extraction_data)
            page_number = get_page_number(doc_name, extraction_data)

            # Build full display name with page number
            if page_number:
                full_display_name = f"{display_name} - Page {page_number}"
            else:
                full_display_name = display_name

            if not result.get("success"):
                all_docs.append({
                    "name": full_display_name,
                    "valid": False,
                    "errors": [f"API Error: {result.get('error', 'Unknown error')}"]
                })
                invalid_count += 1
            else:
                validation = validate_response(doc_name, result.get("data", {}))
                all_docs.append({
                    "name": full_display_name,
                    "valid": validation["valid"],
                    "errors": validation["errors"]
                })
                if not validation["valid"]:
                    invalid_count += 1

        # Summary at top
        if invalid_count == 0:
            st.success("✅ Semua dokumen valid")
        else:
            st.error(f"❌ Found {invalid_count} invalid document(s)")

        st.divider()

        # Display ALL documents (valid first, then invalid)
        valid_docs = [doc for doc in all_docs if doc["valid"]]
        invalid_docs = [doc for doc in all_docs if not doc["valid"]]

        # Show VALID documents (collapsed)
        if valid_docs:
            st.markdown("### ✅ Valid Documents")
            for doc in valid_docs:
                with st.expander(f"✅ {doc['name']}: Valid", expanded=False):
                    st.success("All validations passed")

        # Show INVALID documents (expanded)
        if invalid_docs:
            st.markdown("### ❌ Invalid Documents")
            for doc in invalid_docs:
                with st.expander(f"❌ {doc['name']}: Invalid", expanded=True):
                    for error in doc['errors']:
                        st.markdown(f"• {error}")

        # Summary stats at bottom
        st.divider()
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total Documents", len(all_docs))
        with col2:
            st.metric("Valid", len(valid_docs))
        with col3:
            st.metric("Invalid", len(invalid_docs))

# ====== MAIN APP ======

# Check if logged in
if not st.session_state.logged_in:
    show_login_page()
else:
    show_home_page()
