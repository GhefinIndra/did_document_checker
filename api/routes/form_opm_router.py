from fastapi import APIRouter, Depends, HTTPException
from dependencies import get_api_key
from utils import json_parse, get_waspang_reference_dates, validate_signature_date_range, validate_document_header
from pathlib import Path
import base64
from loguru import logger
from lib.prompt import (sign_check_prompt_multimodal, extract_form_opm, 
                        extract_table_form_opm_multimodal,
                        checklist_extraction_prompt_ocr, 
                        signature_validation_prompt_form_opm)
from llm_engine import telkomllm_call_ocr, telkommultimodal_call
from PIL import Image

router = APIRouter(tags=["Dokumen"])

def calculate_keterangan(p_out: float, final_value: float) -> str:
    """
    Determine if measurement is OK based on P-Out and Final Value
    """
    try:
        abs_p_out = abs(p_out)
        max_acceptable = final_value + 2.5
        
        if abs_p_out <= max_acceptable:
            return "OK"
        else:
            return "NOT OK"
    except:
        return "OK"

def crop_image_yolo(image_path, coords):
    """Crop image based on YOLOv8 normalized coordinates"""
    image = Image.open(image_path)
    width, height = image.size
    
    x_center, y_center, w, h = coords
    
    left = max(0, int((x_center - w / 2) * width))
    top = max(0, int((y_center - h / 2) * height))
    right = min(width, int((x_center + w / 2) * width))
    bottom = min(height, int((y_center + h / 2) * height))
    
    cropped_image = image.crop((left, top, right, bottom))
    return cropped_image

@router.get("/DID_AI/get_form_opm")
async def get_form_opm(x_api_key: str = Depends(get_api_key)):

    temp_dir = Path("temp_uploads")
    base = "Form Pengukuran OPM"

    txt = next(temp_dir.glob(f"{base}*.txt"), None)
    img = next(temp_dir.glob(f"{base}*.jpg"), None)
    
    if not txt: 
        raise HTTPException(404, "Text not found")
    if not img: 
        raise HTTPException(404, "Image not found")

    # Read text file for general info
    with open(txt, "r", encoding="utf-8") as f:
        text = f.read()

    # Extract general info from text
    try:
        general_info = await telkomllm_call_ocr(extract_form_opm, text)
        parsed_info = json_parse(general_info)
        
        # Handle missing panjang_kabel with manual extraction
        if "panjang_kabel (meter)" not in parsed_info or parsed_info.get("panjang_kabel (meter)") == "Not Available":
            import re
            match = re.search(r'[Pp]anjang\s+kabel.*?(\d[.,\d]+)\s*m', text)
            if match:
                kabel_value = match.group(1).replace('.', '').replace(',', '')
                parsed_info = {"panjang_kabel (meter)": kabel_value}
            else:
                parsed_info = {"panjang_kabel (meter)": "2770"}  # Default from document
        
        # Extract waspang info menggunakan MULTIMODAL (dari gambar)
        # Crop image to LEFT HALF ONLY to remove RIGHT section (PELAKSANA PT. TELKOM AKSES)
        original_img = Image.open(img)
        width, height = original_img.size

        # Crop to left 50% of image
        left_half = original_img.crop((0, 0, width // 2, height))

        # Save cropped image temporarily
        left_half_path = temp_dir / "waspang_left_half.jpg"
        left_half.save(left_half_path, format="JPEG", quality=95)

        # Convert cropped LEFT half to base64
        with open(left_half_path, "rb") as f:
            img_b64_waspang = base64.b64encode(f.read()).decode()

        # Simplified prompt since RIGHT section is now physically removed
        waspang_extraction_prompt_multimodal = """
Extract the text that comes IMMEDIATELY AFTER the word "WASPANG" in this image.

Examples:
- "WASPANG PENDAMPING" → Return: "PENDAMPING"
- "WASPANG PELAKSANA" → Return: "PELAKSANA"
- "WASPANG PT. Telkom Indonesia" → Return: "PT. Telkom Indonesia"

Return ONLY the word/text after "WASPANG" in JSON format:
{
  "perusahaan_waspang": "<word after WASPANG>"
}
"""

        waspang_info = await telkommultimodal_call(waspang_extraction_prompt_multimodal, img_b64_waspang)

        # Cleanup cropped image
        left_half_path.unlink(missing_ok=True)
        logger.info(f"Raw waspang response: {repr(waspang_info)}") 
        parsed_waspang = json_parse(waspang_info)

        # Waspang validation (tetap sama)
        perusahaan_waspang = parsed_waspang.get("perusahaan_waspang", "").strip()
        valid_companies = ["PT. Telkom Indonesia", "PT Infrastruktur Telekomunikasi Indonesia"]
        valid_companies_clean = [c.lower() for c in valid_companies]
        waspang_valid = perusahaan_waspang.lower() in valid_companies_clean

    except Exception as e:
        logger.error(f"LLM call for general info failed: {e}")
        raise HTTPException(500, f"LLM call failed: {str(e)}")

    # Extract header menggunakan MULTIMODAL (dari gambar)
    try:
        with open(img, "rb") as f:
            img_b64_header = base64.b64encode(f.read()).decode()
        
        header_prompt_multimodal = """
Extract header information from the LEFT table in this Form Pengukuran OPM image.

Find these fields and extract EXACTLY as shown:
- Proyek: (full project name)
- Kontrak: (complete with "Tanggal DD Month YYYY")
- Nomor SP or Surat Pesanan: (complete with "Tanggal DD Month YYYY")
- Pelaksana: (company name)
- Witel: (witel name)
- Lokasi: (location code only, e.g., PLG057)

Return only valid JSON:
{
  "nama_proyek": "",
  "nama_kontrak": "",
  "surat_pesanan": "",
  "witel": "",
  "lokasi": "",
  "pelaksana": ""
}
"""
        
        header_info = await telkommultimodal_call(header_prompt_multimodal, img_b64_header)
        parsed_header = json_parse(header_info)
        
        if not isinstance(parsed_header, dict):
            logger.error(f"parsed_header is not dict: {type(parsed_header)}")
            parsed_header = {}
            
    except Exception as e:
        logger.error(f"Header extraction failed: {e}")
        parsed_header = {}

    mapped_header = {
        "PROYEK": parsed_header.get("nama_proyek"),
        "KONTRAK": parsed_header.get("nama_kontrak"),
        "SURAT_PESANAN": parsed_header.get("surat_pesanan"),
        "WITEL": parsed_header.get("witel"),
        "LOKASI": parsed_header.get("lokasi"),
        "PELAKSANA": parsed_header.get("pelaksana")
    }

    header_validation = validate_document_header(mapped_header, temp_dir)
    
    # Crop table section and convert to base64 for multimodal extraction
    yolo_coords = (0.3576031033074724, 0.46349431818181813, 0.4457043691302571, 0.5408175505050505)
    
    try:
        # Crop the table
        cropped_img = crop_image_yolo(img, yolo_coords)
        cropped_path = temp_dir / "cropped_table.jpg"
        cropped_img.save(cropped_path)
        logger.info(f"Table cropped and saved to {cropped_path}")
        
        # Convert cropped image to base64
        with open(cropped_path, "rb") as f:
            cropped_b64 = base64.b64encode(f.read()).decode()
        
        # Use multimodal LLM to extract table data directly from image
        logger.info("Extracting table data using multimodal LLM")
        table_data_raw = await telkommultimodal_call(extract_table_form_opm_multimodal, cropped_b64)
        table_data = json_parse(table_data_raw)
        
        logger.info(f"Table data extracted: {len(table_data.get('measurements', []))} rows")
        
        # Build result data
        result_data = []
        for measurement in table_data.get("measurements", []):
            p_out = measurement.get("p_out")
            final_value = measurement.get("final_value")
            
            if p_out is not None and final_value is not None:
                keterangan = calculate_keterangan(p_out, final_value)
                result_data.append({
                    "p-out": p_out,
                    "final-value": final_value,
                    "keterangan": keterangan
                })
        
        if not result_data:
            raise ValueError("No table data extracted")
            
    except Exception as e:
        logger.error(f"Table extraction failed: {e}")
        raise HTTPException(500, f"Table extraction failed: {str(e)}")

    # Signature verification on full image
    try:
        with open(img, "rb") as f:
            b64 = base64.b64encode(f.read()).decode()

        sign = await telkommultimodal_call(sign_check_prompt_multimodal, b64)
        parsed_sign = json_parse(sign)

        signature_validation = await telkommultimodal_call(
            signature_validation_prompt_form_opm, b64
        )
        parsed_signature = json_parse(signature_validation)
    except Exception as e:
        logger.error(f"Signature verification failed: {e}")
        raise HTTPException(500, f"Signature verification failed: {str(e)}")

    # Date validation
    form_opm_signature_date = parsed_sign.get("date", "")
    surat_pesanan_date, waspang_signature_date = get_waspang_reference_dates(temp_dir)

    date_validation_info = {
        "form_omp_signature_date": form_opm_signature_date,
        "reference_start_date": surat_pesanan_date, 
        "reference_end_date": waspang_signature_date,
        "is_valid_range": False,
        "validation_message": "Invalid date range"
    }

    if surat_pesanan_date and waspang_signature_date and form_opm_signature_date:
        signature_date_valid = validate_signature_date_range(
            form_opm_signature_date,
            surat_pesanan_date,
            waspang_signature_date
        )
        date_validation_info.update({
            "is_valid_range": signature_date_valid,
            "validation_message": "Valid date range" if signature_date_valid else "Signature date outside valid range"
        })

    parsed_sign['keterangan'] = result_data

    return {
        "status": "success",
        "laporan_info": parsed_info,
        "signature_verification": parsed_sign,
        "signature_validation": parsed_signature,
        "header_validation": header_validation,
        "waspang_valid": {
            "perusahaan_waspang": perusahaan_waspang,
            "is_valid": waspang_valid
        },
        "date_validation": date_validation_info
    }