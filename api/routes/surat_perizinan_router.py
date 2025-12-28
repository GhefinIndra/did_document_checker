from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from dependencies import get_api_key
from utils import json_parse, get_waspang_reference_dates, validate_signature_date_range
from pathlib import Path
import base64
import json
from loguru import logger
from lib.prompt import sign_check_prompt_multimodal, surat_izin_extraction_prompt, extraction_barang_tiba_prompt, cover_extraction_prompt_ocr, signature_validation_prompt_surat_perizinan
from llm_engine import telkomllm_call_ocr, telkommultimodal_call

router = APIRouter(tags=["Dokumen"])

def safe_json_parse(response_str: str):
    """Safely parse JSON with auto-fix for missing braces"""
    if not response_str:
        return {}

    response_str = response_str.strip()

    # Auto-fix missing curly braces
    if not response_str.startswith(('{', '[')):
        if '"' in response_str:
            logger.warning("JSON missing opening brace, auto-fixing")
            response_str = '{' + response_str + '}'

    try:
        return json.loads(response_str)
    except json.JSONDecodeError as e:
        logger.error(f"JSON decode error: {e}")
        # Try the original json_parse from utils as fallback
        try:
            result = json_parse(response_str)
            if isinstance(result, dict):
                return result
            else:
                return {}
        except:
            return {}

@router.get("/DID_AI/get_surat_perizinan")
async def get_surat_perizinan(x_api_key: str = Depends(get_api_key)):

    temp_dir = Path("temp_uploads")

    # importing surat_izin docs
    base_surat_izin = "Surat Keterangan Perizinan Pekerjaan Proyek"
    txt_surat_izin = next(temp_dir.glob(f"{base_surat_izin}*.txt"), None)
    img_surat_izin = next(temp_dir.glob(f"{base_surat_izin}*.jpg"), None)

    # importing berita_acara docs
    base_berita_acara = "Berita Acara Barang Tiba di Lokasi"
    txt_berita_acara = next(temp_dir.glob(f"{base_berita_acara}*.txt"), None)
    img_berita_acara = next(temp_dir.glob(f"{base_berita_acara}*.jpg"), None)

    # importing cover docs - try multiple patterns
    # Try pattern with "Cover Dokumen" first
    txt_cover = next(temp_dir.glob("Cover Dokumen Berita Acara Commissioning Test BACT*.txt"), None)
    img_cover = next(temp_dir.glob("Cover Dokumen Berita Acara Commissioning Test BACT*.jpg"), None)

    # If not found, try pattern without "Cover Dokumen"
    if not txt_cover:
        txt_cover = next(temp_dir.glob("Berita Acara Commissioning Test BACT Document Content*.txt"), None)
    if not img_cover:
        img_cover = next(temp_dir.glob("Berita Acara Commissioning Test BACT Document Content*.jpg"), None)

    # If still not found, try general pattern
    if not txt_cover:
        txt_cover = next(temp_dir.glob("*Berita Acara Commissioning Test BACT*.txt"), None)
    if not img_cover:
        img_cover = next(temp_dir.glob("*Berita Acara Commissioning Test BACT*.jpg"), None)

    # Log found files
    if txt_cover:
        logger.info(f"Found cover text file: {txt_cover.name}")
    if img_cover:
        logger.info(f"Found cover image file: {img_cover.name}")

    # validation imported file
    if not txt_surat_izin: raise HTTPException(404, "Text surat_izin not found")
    if not img_surat_izin: raise HTTPException(404, "Image surat_izin not found")

    if not txt_berita_acara: raise HTTPException(404, "Text berita_acara not found")
    if not img_berita_acara: raise HTTPException(404, "Image berita_acara not found")

    if not txt_cover:
        available_files = list(temp_dir.glob("*.txt"))
        logger.error(f"Text cover not found. Available .txt files: {[f.name for f in available_files]}")
        raise HTTPException(404, "Text cover not found")
    if not img_cover:
        available_files = list(temp_dir.glob("*.jpg"))
        logger.error(f"Image cover not found. Available .jpg files: {[f.name for f in available_files]}")
        raise HTTPException(404, "Image cover not found")

    # extract surat_izin docs
    with open(txt_surat_izin, "r", encoding="utf-8") as f:
        text = f.read()

    info = await telkomllm_call_ocr(surat_izin_extraction_prompt, text)
    parsed_surat_izin = safe_json_parse(info)

    with open(img_surat_izin, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    sign = await telkommultimodal_call(sign_check_prompt_multimodal, b64)
    parsed_sign = safe_json_parse(sign)

    signature_validation = await telkommultimodal_call(signature_validation_prompt_surat_perizinan, b64)
    parsed_signature = safe_json_parse(signature_validation)

    with open(txt_berita_acara, "r", encoding="utf-8") as f:
        text = f.read()

    # extract berita_acara
    llm_response = await telkomllm_call_ocr(extraction_barang_tiba_prompt, text)
    parsed_berita_acara = safe_json_parse(llm_response)

    # extract cover
    with open(txt_cover, "r", encoding="utf-8") as f:
        text = f.read()

    llm_response_cover = await telkomllm_call_ocr(cover_extraction_prompt_ocr, text)
    parsed_cover = safe_json_parse(llm_response_cover)
    
    # Add tanggal_barang_tiba from berita_acara (with safety check)
    parsed_surat_izin['tanggal_barang_tiba'] = parsed_berita_acara.get('tanggal_surat_pesanan', '')

    # Extract dates from parsed_surat_izin
    tanggal_mulai_str = parsed_surat_izin.get("tanggal_mulai", "")
    tanggal_barang_tiba_str = parsed_surat_izin.get("tanggal_barang_tiba", "")

    tanggal_tanda_tangan_surat_izin = parsed_sign.get("date", "")
    tanggal_kontrak = parsed_cover.get("tanggal_kontrak", "")

    parsed_surat_izin['tanggal_tanda_tangan_surat_izin'] = tanggal_tanda_tangan_surat_izin
    parsed_surat_izin['tanggal_kontrak'] = tanggal_kontrak

    # Validate dates only if all required dates are present
    if all([tanggal_mulai_str, tanggal_barang_tiba_str, tanggal_tanda_tangan_surat_izin, tanggal_kontrak]):
        try:
            # Convert string dates to datetime objects
            tanggal_mulai = datetime.strptime(tanggal_mulai_str, "%d-%m-%Y")
            tanggal_barang_tiba = datetime.strptime(tanggal_barang_tiba_str, "%d-%m-%Y")
            tanggal_tanda_tangan_dt = datetime.strptime(tanggal_tanda_tangan_surat_izin, "%d-%m-%Y")
            tanggal_kontrak_dt = datetime.strptime(tanggal_kontrak, "%d-%m-%Y")

            # Validate that tanggal_mulai is greater than tanggal_barang_tiba
            if tanggal_mulai <= tanggal_barang_tiba:
                parsed_surat_izin['validation_tanggal_mulai'] = "invalid"
            else:
                parsed_surat_izin['validation_tanggal_mulai'] = "valid"

            if tanggal_tanda_tangan_dt >= tanggal_kontrak_dt:
                parsed_surat_izin['validation_ttd'] = "valid"
            else:
                parsed_surat_izin['validation_ttd'] = "invalid"

        except ValueError as e:
            logger.error(f"Date parsing error: {e}")
            parsed_surat_izin['validation_tanggal_mulai'] = "error_parsing"
            parsed_surat_izin['validation_ttd'] = "error_parsing"
    else:
        logger.warning("Missing required dates for validation")
        parsed_surat_izin['validation_tanggal_mulai'] = "missing_data"
        parsed_surat_izin['validation_ttd'] = "missing_data"

    # Date validation using existing signature date
    surat_perizinan_signature_date = parsed_sign.get("date", "")

    # Get reference dates from Waspang document  
    surat_pesanan_date, waspang_signature_date = get_waspang_reference_dates(temp_dir)

    # Validate signature date range
    date_validation_info = {
        "surat_perizinan_signature_date": surat_perizinan_signature_date,
        "reference_start_date": surat_pesanan_date, 
        "reference_end_date": waspang_signature_date,
        "is_valid_range": False,
        "validation_message": "Invalid date range"
    }

    if surat_pesanan_date and waspang_signature_date and surat_perizinan_signature_date:
        signature_date_valid = validate_signature_date_range(
            surat_perizinan_signature_date,
            surat_pesanan_date,
            waspang_signature_date
        )
        date_validation_info.update({
            "is_valid_range": signature_date_valid,
            "validation_message": "Valid date range" if signature_date_valid else "Signature date outside valid range"
        })
    elif not surat_pesanan_date or not waspang_signature_date:
        date_validation_info["validation_message"] = "Reference dates not available from Waspang document"
    elif not surat_perizinan_signature_date:
        date_validation_info["validation_message"] = "Surat perizinan signature date not available"

    return {
        "status": "success",
        "laporan_info": parsed_surat_izin,
        "tanda tangan surat izin": parsed_sign,
        "signature_validation": parsed_signature,
        "date_validation": date_validation_info
        # "laporan bact barang tiba": parsed_berita_acara,
        # "laporan cover": parsed_cover
    }
