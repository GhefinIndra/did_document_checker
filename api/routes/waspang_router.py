from fastapi import APIRouter, Depends, HTTPException
from dependencies import get_api_key
from utils import json_parse
from pathlib import Path
import base64
from loguru import logger
from lib.prompt import sign_check_prompt_multimodal, waspang_extraction_prompt, signature_validation_prompt_waspang
from llm_engine import telkomllm_call_ocr, telkommultimodal_call

router = APIRouter(tags=["Dokumen"])

@router.get("/DID_AI/get_laporan_waspang_summary")
async def get_laporan_waspang_summary(x_api_key: str = Depends(get_api_key)):
    temp_dir = Path("temp_uploads")
    base = "Laporan Pekerjaan Selesai 100"
    img = next(temp_dir.glob(f"{base}*.jpg"), None)
    if not img: 
        raise HTTPException(404, "Image not found")

    try:
        with open(img, "rb") as f:
            img_b64_info = base64.b64encode(f.read()).decode()
        
        # Prompt multimodal untuk ekstraksi info waspang
        waspang_extraction_prompt_multimodal = """
    You are analyzing a "Laporan Pekerjaan Selesai 100%" (Completion Report) document image in Bahasa Indonesia.

    Extract the following information from the document:
    - Nomor Kontrak: (contract number)
    - Nomor Pesanan: (order number)
    - Site ID: (site identification code)
    - Tanggal tanda tangan: (signature date in dd-mm-yyyy format)
    - Perusahaan Waspang: (company name that appears after "WASPANG" label)

    ### Instructions:
    1. Look for these fields visually in the document
    2. For "Perusahaan Waspang", find the company name after the "WASPANG" label/section
    3. For tanggal tanda tangan, ensure the date is in dd-mm-yyyy format
    4. Do not guess or infer - only extract what is clearly visible
    5. If not found, return "Not Available" for that field

    ### Output Format:
    Return ONLY valid JSON:
    {
    "nomor_kontrak": "",
    "nomor_pesanan": "",
    "site_id": "",
    "tanggal_tanda_tangan": "",
    "nama_tanda_tangan_waspang_telkom": "",
    "perusahaan_waspang": ""
    }
    """
        
        info = await telkommultimodal_call(waspang_extraction_prompt_multimodal, img_b64_info)
        parsed_info = json_parse(info)
        
        if not isinstance(parsed_info, dict):
            logger.error(f"Parsed info is not dict: {type(parsed_info)}")
            parsed_info = {}
            
    except Exception as e:
        logger.error(f"Multimodal waspang extraction failed: {e}")
        parsed_info = {}

    # Validasi perusahaan waspang (tetap sama)
    perusahaan_waspang = parsed_info.get("perusahaan_waspang", "").strip()
    valid_companies = ["PT. Telkom Indonesia", "PT Infrastruktur Telekomunikasi Indonesia"]
    valid_companies_clean = [c.lower() for c in valid_companies]
    waspang_valid = perusahaan_waspang.lower() in valid_companies_clean

    
    with open(img, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()

    sign = await telkommultimodal_call(sign_check_prompt_multimodal, b64)
    parsed_sign = json_parse(sign)

    signature_validation = await telkommultimodal_call(signature_validation_prompt_waspang, b64)
    parsed_signature = json_parse(signature_validation)

    return {
        "status": "success",
        "laporan_info": parsed_info,
        "signature_verification": parsed_sign,
        "signature_validation": parsed_signature,
        "waspang_valid": {
            "perusahaan_waspang": perusahaan_waspang,
            "is_valid": waspang_valid
        }
    }