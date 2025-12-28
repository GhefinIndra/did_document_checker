from fastapi import APIRouter, Depends
from dependencies import get_api_key
from utils import (
    json_parse, 
    check_files_in_directory,
    get_waspang_reference_dates,
    validate_signature_date_range,
    validate_document_header  
)
from pathlib import Path
from fastapi import HTTPException

import base64
import os
from loguru import logger
import http
import time

from lib.prompt import checklist_extraction_prompt_ocr, sign_check_prompt_multimodal, signature_validation_prompt_checklist
from llm_engine import telkomllm_call_ocr, telkommultimodal_call

router = APIRouter(tags=["Check Dokumen Checklist"])

@router.get("/DID_AI/get_bact_checklist_check")
async def check_bact_checklist(x_api_key: str = Depends(get_api_key)):

    start_time = time.time()

    temp_dir = Path("temp_uploads")
    base_name = "Checklist Verifikasi BA Test Commissioning"
    txt_path = temp_dir / f"{base_name}.txt"
    img_paths = list(temp_dir.glob(f"{base_name}*.jpg"))

    if not txt_path.exists(): raise HTTPException(404, "Text file not found")
    if not img_paths: raise HTTPException(404, "Image file not found")

    with open(txt_path, "r", encoding="utf-8") as f:
        text = f.read()

    try:
        llm_response = await telkomllm_call_ocr(checklist_extraction_prompt_ocr, text)
        parsed_llm = json_parse(llm_response)
        
        perusahaan_waspang = parsed_llm.get("perusahaan_waspang", "").strip()
        valid_companies = ["PT. Telkom Indonesia", "PT Infrastruktur Telekomunikasi Indonesia"]
        valid_companies_clean = [c.lower() for c in valid_companies]
        waspang_valid = perusahaan_waspang.lower() in valid_companies_clean

    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        raise HTTPException(500, "LLM call failed")

    mapped_header = {
        "PROYEK": parsed_llm.get("nama_proyek"),
        "KONTRAK": parsed_llm.get("nama_kontrak"),
        "SURAT_PESANAN": parsed_llm.get("surat_pesanan"),
        "WITEL": parsed_llm.get("witel"),
        "LOKASI": parsed_llm.get("lokasi"),
        "PELAKSANA": parsed_llm.get("pelaksana")
    }
    
    header_validation = validate_document_header(mapped_header, temp_dir)
    logger.info(f"Header validation result: {header_validation['header_valid']}")
    # ================================================

    with open(img_paths[0], "rb") as f:
        img_base64 = base64.b64encode(f.read()).decode()

    sign_check = await telkommultimodal_call(sign_check_prompt_multimodal, img_base64)
    parsed_sign = json_parse(sign_check)

    signature_validation = await telkommultimodal_call(signature_validation_prompt_checklist, img_base64)
    logger.info(f"Raw signature validation response: {signature_validation}")
    parsed_signature = json_parse(signature_validation)

    if isinstance(parsed_llm, dict) and "list_OK" in parsed_llm:
        parsed_llm["list_OK"] = check_files_in_directory(parsed_llm["list_OK"], temp_dir)
    
    # Date validation logic
    checklist_signature_date = parsed_sign.get("date", "")
    
    # Get reference dates from Waspang document
    surat_pesanan_date, waspang_signature_date = get_waspang_reference_dates(temp_dir)
    
    # Validate signature date range
    signature_date_valid = False
    date_validation_info = {
        "checklist_signature_date": checklist_signature_date,
        "reference_start_date": surat_pesanan_date,
        "reference_end_date": waspang_signature_date,
        "is_valid_range": False,
        "validation_message": "Invalid date range"
    }
    
    if surat_pesanan_date and waspang_signature_date and checklist_signature_date:
        signature_date_valid = validate_signature_date_range(
            checklist_signature_date, 
            surat_pesanan_date, 
            waspang_signature_date
        )
        date_validation_info.update({
            "is_valid_range": signature_date_valid,
            "validation_message": "Valid date range" if signature_date_valid else "Signature date outside valid range"
        })
    elif not surat_pesanan_date or not waspang_signature_date:
        date_validation_info["validation_message"] = "Reference dates not available from Waspang document"
    elif not checklist_signature_date:
        date_validation_info["validation_message"] = "Checklist signature date not available"
    
    end_time = time.time() - start_time

    return {
        "status": "success",
        "time": end_time,
        "llm_response": parsed_llm,
        "sign_check": parsed_sign,
        "signature_validation": parsed_signature,
        "header_validation": header_validation,  
        "waspang_valid": {
            "perusahaan_waspang": perusahaan_waspang,
            "is_valid": waspang_valid
        },
        "date_validation": date_validation_info
    }