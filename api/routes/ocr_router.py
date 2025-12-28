# routers/ocr_router.py
from fastapi import APIRouter, Depends, HTTPException
from dependencies import get_api_key
from pathlib import Path
import pytesseract
import base64
from PIL import Image, ImageFilter
from loguru import logger
from lib.prompt import evidence_opm_tools_extraction_prompt
import asyncio
from typing import Tuple
import time
import json

from llm_engine import telkomllm_call_ocr, telkommultimodal_call
from utils import json_parse, validate_document_header

router = APIRouter(tags=["Evidence OPM"])

DEFAULT_COORDINATES = [
    (0.28876106194690265, 0.32037109375, 0.232275600505689, 0.22697265625),
    (0.5299241466498104, 0.3201171875, 0.22212389380530972, 0.226484375),
    (0.7653729456384323, 0.32037109375, 0.22212389380530972, 0.22697265625),
    (0.7653729456384323, 0.55494140625, 0.22084702907711756, 0.226484375),
    (0.5299241466498104, 0.55494140625, 0.22084702907711756, 0.226484375),
    (0.28876106194690265, 0.55494140625, 0.23353982300884954, 0.227470703125),
    (0.2889506953223767, 0.7896875, 0.23199747155499367, 0.22765625),
    (0.5292920353982301, 0.789326171875, 0.22101137800252843, 0.226943359375),
    (0.7653982300884955, 0.789501953125, 0.2209228824273072, 0.226591796875)
]

async def process_single_crop(
    img: Image.Image, 
    coordinate: Tuple[float, float, float, float], 
    crop_index: int, 
    temp_dir: Path
) -> dict:
    try:
        start_time = time.time()
        x_center_rel, y_center_rel, width_rel, height_rel = coordinate
        width, height = img.size
        
        x_min_rel = x_center_rel - (width_rel / 2)
        y_min_rel = y_center_rel - (height_rel / 2)
        x_max_rel = x_center_rel + (width_rel / 2)
        y_max_rel = y_center_rel + (height_rel / 2)

        left = max(0, int(x_min_rel * width))
        top = max(0, int(y_min_rel * height))
        right = min(width, int(x_max_rel * width))
        bottom = min(height, int(y_max_rel * height))

        cropped_img = img.crop((left, top, right, bottom))
        processed_img = cropped_img.convert("L")
        processed_img = processed_img.filter(ImageFilter.SHARPEN)
        
        if crop_index == -1:
            processed_path = "temp_uploads/processed_cropped_PIn.jpg"
        else:
            processed_path = temp_dir / f"processed_cropped_{crop_index}.jpg"
        
        processed_img.save(processed_path)
        ocr_text = pytesseract.image_to_string(processed_img, config='--psm 6')
        logger.debug(f"OCR Text for Crop {crop_index}:\n{ocr_text}")
        
        llm_crop_response = await telkomllm_call_ocr(
            extraction_prompt=evidence_opm_tools_extraction_prompt,
            ocr_result=ocr_text
        )

        llm_crop_response = json_parse(llm_crop_response)
        end_time = time.time() - start_time
        
        return {
            "status": "success",
            "llm_response": llm_crop_response
        }
        
    except Exception as e:
        logger.error(f"Error processing crop {crop_index}: {e}", exc_info=True)
        return {
            "crop_index": crop_index,
            "status": "error",
            "error": str(e),
            "ocr_text": "",
            "llm_response": None
        }

@router.get("/DID_AI/extract_text_and_image_data")
async def extract_text_and_image_data():
    try:
        base_filename = "Evidence Pengukuran OPM"
        temp_dir = Path("temp_uploads")

        txt_files = list(temp_dir.glob(f"{base_filename}*.txt"))
        img_files = list(temp_dir.glob(f"{base_filename}*.jpg"))

        if not txt_files:
            raise HTTPException(status_code=404, detail="File teks laporan tidak ditemukan")
        if not img_files:
            raise HTTPException(status_code=404, detail="File gambar tanda tangan tidak ditemukan")

        txt_path = txt_files[0]
        img_path = img_files[0]

        try:
            with open(img_path, "rb") as f:
                img_b64_header = base64.b64encode(f.read()).decode()
            
            header_prompt_multimodal = """
Extract header information from the top table in this Evidence Pengukuran OPM image.

Find these fields:
- Proyek: (full project name)
- Kontrak Nomor: (complete with "Tanggal DD Month YYYY")
- Nomor SP: (complete with "Tanggal DD Month YYYY")
- Pelaksana: (company name)
- Witel: (witel name)
- Lokasi: (location code)

Return ONLY valid JSON:
{
  "nama_proyek": "",
  "kontrak_nomor": "",
  "nomor_sp": "",
  "pelaksana": "",
  "witel": "",
  "lokasi": ""
}
"""
            
            header_info = await telkommultimodal_call(header_prompt_multimodal, img_b64_header)
            extracted_info = json_parse(header_info)
            
            if isinstance(extracted_info, str):
                if "{" in extracted_info and "}" in extracted_info:
                    start = extracted_info.find("{")
                    end = extracted_info.rfind("}") + 1
                    json_str = extracted_info[start:end]
                    extracted_info = json.loads(json_str)
                else:
                    extracted_info = {}
                    
        except Exception as e:
            logger.error(f"Header extraction failed: {e}")
            extracted_info = {}

        mapped_header = {
            "PROYEK": extracted_info.get("nama_proyek"),
            "KONTRAK": extracted_info.get("kontrak_nomor"),
            "SURAT_PESANAN": extracted_info.get("nomor_sp"),
            "WITEL": extracted_info.get("witel"),
            "LOKASI": extracted_info.get("lokasi"),
            "PELAKSANA": extracted_info.get("pelaksana")
        }
        
        header_validation = validate_document_header(mapped_header, temp_dir)
        coordinates = DEFAULT_COORDINATES

        with Image.open(img_path) as img:
            tasks = [
                process_single_crop(img.copy(), coord, i+1, temp_dir) 
                for i, coord in enumerate(coordinates)
            ]
            
            crop_results = await asyncio.gather(*tasks, return_exceptions=True)

        failed_crops = []
        
        for result in crop_results:
            if isinstance(result, Exception):
                failed_crops.append({
                    "error": str(result),
                    "status": "exception"
                })
            elif result["status"] != "success":
                failed_crops.append(result)

        return {
            "status": "success",
            "crop_results": crop_results,
            "failed_crops": len(failed_crops),
            "extracted_info": extracted_info,
            "header_validation": header_validation
        }

    except Exception as e:
        logger.error(f"Error in extract_text_and_image_data: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error processing image and text: {str(e)}")