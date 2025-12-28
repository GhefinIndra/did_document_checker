from fastapi import APIRouter, Depends, HTTPException
from dependencies import get_api_key
from utils import json_parse, validate_document_header
from pathlib import Path
import base64
from loguru import logger
from lib.prompt import (
    hasil_ukur_otdr_prompt, 
    event_table_prompt, 
    extract_form_opm,
    extract_header_otdr_prompt  
)
from llm_engine import telkomllm_call_ocr, telkommultimodal_call

router = APIRouter(tags=["Dokumen"])

@router.get("/DID_AI/get_hasil_ukur_otdr")
async def get_hasil_ukur_otdr(x_api_key: str = Depends(get_api_key)):
    temp_dir = Path("temp_uploads")
    base = "Hasil Ukur OTDR"
    txt = next(temp_dir.glob(f"{base}*.txt"), None)
    img = next(temp_dir.glob(f"{base}*.jpg"), None)

    base2 = "Form Pengukuran OPM"
    txt2 = next(temp_dir.glob(f"{base2}*.txt"), None)

    if not txt: raise HTTPException(404, "Text not found")
    if not img: raise HTTPException(404, "Image not found")
    if not txt2: raise HTTPException(404, "Form OPM text not found")

    with open(txt, "r", encoding="utf-8") as f:
        text = f.read()

    with open(txt2, "r", encoding="utf-8") as f:
        text2 = f.read()

        # Extract header information menggunakan MULTIMODAL (dari gambar)
    try:
        with open(img, "rb") as f:
            img_b64_header = base64.b64encode(f.read()).decode()
        
        header_extraction_prompt_multimodal = """
You are analyzing a "Hasil Ukur OTDR" (OTDR Measurement Report) document image in Bahasa Indonesia.

Extract the header information from the top section of the document.

Find these fields:
- Proyek: (full project name)
- Kontrak Nomor: (complete with "Tanggal DD Month YYYY")
- Nomor SP / Surat Pesanan: (complete with "Tanggal DD Month YYYY")
- Witel: (witel/region name, e.g., PALEMBANG)
- STO / SITE ID / Lokasi: (location code, e.g., PLG057)
- Pelaksana: (company name)

### Instructions:
1. Look at the header section at the top of the document
2. For "Kontrak" and "Surat Pesanan", extract COMPLETE text including date
3. For "Lokasi", extract the SITE ID or location code only
4. If a field is not found, return "Not Available"

### Output Format:
Return ONLY valid JSON:
{
  "nama_proyek": "",
  "nama_kontrak": "",
  "surat_pesanan": "",
  "witel": "",
  "lokasi": "",
  "pelaksana": ""
}
"""
        
        header_response = await telkommultimodal_call(
            header_extraction_prompt_multimodal, 
            img_b64_header
        )
        parsed_header = json_parse(header_response)
        
        if not isinstance(parsed_header, dict):
            logger.error(f"Parsed header is not dict: {type(parsed_header)}")
            parsed_header = {}
        
        # Map ke format yang diharapkan validate_document_header
        mapped_header = {
            "PROYEK": parsed_header.get("nama_proyek"),
            "KONTRAK": parsed_header.get("nama_kontrak"),
            "SURAT_PESANAN": parsed_header.get("surat_pesanan"),
            "WITEL": parsed_header.get("witel"),
            "LOKASI": parsed_header.get("lokasi"),
            "PELAKSANA": parsed_header.get("pelaksana")
        }
        
        # Validasi header
        header_validation = validate_document_header(mapped_header, temp_dir)
        logger.info(f"Header validation result: {header_validation['header_valid']}")
        
    except Exception as e:
        logger.error(f"Header extraction/validation failed: {e}")
        header_validation = {
            "header_valid": False,
            "error": str(e)
        }

    # Extract OTDR info
    info = await telkomllm_call_ocr(hasil_ukur_otdr_prompt, text)
    parsed_info = json_parse(info)

    # Extract OPM info
    info_opm = await telkomllm_call_ocr(extract_form_opm, text2)
    parsed_info_opm = json_parse(info_opm)

    # Extract table from image
    with open(img, "rb") as f:
        img_base64 = base64.b64encode(f.read()).decode()

    table = await telkommultimodal_call(event_table_prompt, img_base64)
    table = json_parse(table)

    # Validasi kabel
    try:
        # Ambil panjang kabel dari OPM (dalam meter)
        kabel1_str = parsed_info_opm.get('panjang_kabel (meter)', '0')
        kabel1 = float(kabel1_str.replace(",", "").replace(".", ""))
        
        # Ambil end_distance dari table (dalam km)
        end_distance_str = table.get('end_distance', '0').replace(",", ".")
        kabel2_km = float(end_distance_str)
        
        # Konversi km ke meter
        kabel2 = kabel2_km * 1000
        
        # Hitung selisih absolut
        selisih = abs(kabel1 - kabel2)
        
        # Validasi dengan toleransi 80 meter
        tolerance = 80
        cek = "VALID" if selisih <= tolerance else "INVALID"
        
        logger.info(f"Cable validation - OPM: {kabel1}m, OTDR: {kabel2}m, Diff: {selisih}m, Status: {cek}")
        
    except Exception as e:
        logger.error(f"Cable validation failed: {e}")
        cek = "ERROR"
        selisih = 0

    return {
        "status": "success",
        "laporan_info": parsed_info,
        "info_opm": parsed_info_opm,
        "laporan_table": table,
        "header_validation": header_validation,  
        "validasi kabel": cek,
        "selisih": selisih
    }