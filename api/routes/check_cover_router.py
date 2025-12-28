from fastapi import APIRouter, Depends
from dependencies import get_api_key
from utils import json_parse, validate_document_header
from pathlib import Path
from loguru import logger
from llm_engine import telkomllm_call_ocr, telkommultimodal_call
from lib.prompt import cover_extraction_prompt_multimodal
import time
import base64

router = APIRouter(tags=["Check Cover"])

@router.get("/DID_AI/get_bact_cover_check")
async def check_bact_cover(x_api_key: str = Depends(get_api_key)):

    start_time = time.time()

    temp_dir = Path("temp_uploads")

    # Cari file image dengan berbagai pattern
    # Coba pattern dengan "Cover Dokumen" dulu
    img = next(temp_dir.glob("Cover Dokumen Berita Acara Commissioning Test BACT*.jpg"), None)

    # Jika tidak ada, coba pattern tanpa "Cover Dokumen"
    if not img:
        img = next(temp_dir.glob("Berita Acara Commissioning Test BACT Document Content*.jpg"), None)

    # Jika masih tidak ada, coba pattern lebih umum
    if not img:
        img = next(temp_dir.glob("*Berita Acara Commissioning Test BACT*.jpg"), None)

    if not img:
        # List semua file .jpg untuk debugging
        available_files = list(temp_dir.glob("*.jpg"))
        logger.error(f"Cover image file not found. Available .jpg files: {[f.name for f in available_files]}")
        raise FileNotFoundError("Cover image file not found")

    logger.info(f"Found cover image: {img.name}")

    # Extract header menggunakan MULTIMODAL
    try:
        with open(img, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        llm_response = await telkommultimodal_call(cover_extraction_prompt_multimodal, img_b64)
        parsed = json_parse(llm_response)
        
        if not isinstance(parsed, dict):
            logger.error(f"Parsed result is not dict: {type(parsed)}")
            parsed = {}
            
    except Exception as e:
        logger.error(f"Multimodal header extraction failed: {e}")
        parsed = {}

    logger.info(f"Parsed result: {parsed}")
    mapped_header = {
        "PROYEK": parsed.get("nama_proyek"),
        "KONTRAK": parsed.get("nama_kontrak"),
        "SURAT_PESANAN": parsed.get("surat_pesanan"),
        "WITEL": parsed.get("witel"),
        "LOKASI": parsed.get("lokasi"),
        "PELAKSANA": parsed.get("pelaksana")
    }

    # Validate header
    header_validation = validate_document_header(mapped_header, temp_dir)
    
    logger.info(f"Header validation result: {header_validation['header_valid']}")

    end_time = time.time() - start_time

    return {
        "status": "success",
        "time": end_time,
        "title_found": True,
        "llm_response": parsed,
        "header_validation": header_validation
    }