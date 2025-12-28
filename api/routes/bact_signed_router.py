# routers/bact_signed_router.py
from fastapi import APIRouter, Depends, HTTPException
from dependencies import get_api_key
from utils import json_parse, validate_document_header , get_waspang_reference_dates, validate_signature_date_range
from pathlib import Path
import base64
from lib.prompt import checklist_extraction_prompt_ocr, commissioning_bact_extraction_prompt_ocr, signature_validation_prompt_bact, extract_bact_date_prompt
from llm_engine import telkomllm_call_ocr, telkommultimodal_call

router = APIRouter(tags=["Check Signed BA Commissioning Test (BACT)"])

@router.get("/DID_AI/get_bact_commissioning_signed")
async def check_bact_commissioning_signed(x_api_key: str = Depends(get_api_key)):
    temp_dir = Path("temp_uploads")
    bact_txt = temp_dir / "Berita Acara Commissioning Test BACT Document Content.txt"
    ref_txt = temp_dir / "Checklist Verifikasi BA Test Commissioning.txt"
    img_path = temp_dir / "Berita Acara Commissioning Test BACT Document Content.jpg"

    if not bact_txt.exists(): raise HTTPException(404, "BACT text missing")
    if not ref_txt.exists(): raise HTTPException(404, "Checklist text missing")
    if not img_path.exists(): raise HTTPException(404, "Image missing")

    with open(bact_txt, "r", encoding="utf-8") as f:
        bact_text = f.read()
    with open(ref_txt, "r", encoding="utf-8") as f:
        ref_text = f.read()
    
    with open(img_path, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    # Extract date from BACT text
    bact_date_response = await telkomllm_call_ocr(extract_bact_date_prompt, bact_text)
    bact_date_data = json_parse(bact_date_response)
    bact_date = bact_date_data.get("date")

    # resp_bact = await telkomllm_call_ocr(commissioning_bact_extraction_prompt_ocr, bact_text)
    resp_ref = await telkomllm_call_ocr(checklist_extraction_prompt_ocr, ref_text)
    info = await telkommultimodal_call(commissioning_bact_extraction_prompt_ocr, b64)
    info2 = json_parse(info)

    signature_validation = await telkommultimodal_call(signature_validation_prompt_bact, b64)
    parsed_signature = json_parse(signature_validation)

    # parsed_bact = json_parse(resp_bact)
    parsed_ref = json_parse(resp_ref)
    perusahaan_waspang = parsed_ref.get("perusahaan_waspang", "").strip()
    valid_companies = ["PT. Telkom Indonesia", "PT Infrastruktur Telekomunikasi Indonesia"]
    valid_companies_clean = [c.lower() for c in valid_companies]
    waspang_valid = perusahaan_waspang.lower() in valid_companies_clean

    mapped_header = {
        "PROYEK": parsed_ref.get("nama_proyek"),
        "KONTRAK": parsed_ref.get("nama_kontrak"),
        "SURAT_PESANAN": parsed_ref.get("surat_pesanan"),
        "WITEL": parsed_ref.get("witel"),
        "LOKASI": parsed_ref.get("lokasi"),
        "PELAKSANA": parsed_ref.get("pelaksana")
    }
    
    header_validation = validate_document_header(mapped_header, temp_dir)

    # Get reference dates from Waspang document
    surat_pesanan_date, waspang_signature_date = get_waspang_reference_dates(temp_dir)
    
    # Validate date range
    date_validation_info = {
        "bact_date": bact_date,
        "reference_start_date": surat_pesanan_date,
        "reference_end_date": waspang_signature_date,
        "is_valid_range": False,
        "validation_message": "Invalid date range"
    }
    
    if surat_pesanan_date and waspang_signature_date and bact_date:
        signature_date_valid = validate_signature_date_range(
            bact_date, 
            surat_pesanan_date, 
            waspang_signature_date
        )
        date_validation_info.update({
            "is_valid_range": signature_date_valid,
            "validation_message": "Valid date range" if signature_date_valid else "Date outside valid range"
        })
    elif not surat_pesanan_date or not waspang_signature_date:
        date_validation_info["validation_message"] = "Reference dates not available from Waspang document"
    elif not bact_date:
        date_validation_info["validation_message"] = "BACT date not found in document"

    # date_match = "False"

    # bact_date = parsed_bact.get("tanggal", "").strip().lower()
    # ref_date = parsed_ref.get("tanggal_tanda_tangan", "").strip().lower()
    # if bact_date and ref_date:
    #     date_match = "True" if bact_date == ref_date else "False"

    return {
        "status": "success",
        # "llm_response": parsed_bact,
        "new_response": info2,
        "signature_validation": parsed_signature,
        # "date_check": {"date_match": date_match},
        "header_validation": header_validation,
        "waspang_valid": {
            "perusahaan_waspang": perusahaan_waspang,
            "is_valid": waspang_valid
        },
        "date_validation": date_validation_info
    }