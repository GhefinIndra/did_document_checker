# routes/commissioning_router.py
from fastapi import APIRouter, Depends, HTTPException
from pathlib import Path
import json
from loguru import logger

from lib.prompt import commissioning_bact_extraction_prompt_ocr, checklist_extraction_prompt_ocr
from llm_engine import telkomllm_call_ocr
from dependencies import get_api_key

def json_parse(json_str: str) -> dict:
    if not json_str or not json_str.strip():
        return {}
    json_str = json_str.strip().removeprefix("```json").removesuffix("```").strip()
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return {"raw_response": json_str}

commissioning_router = APIRouter()

@commissioning_router.get("/get_bact_commissioning_signed")
async def check_bact_commissioning_signed(x_api_key: str = Depends(get_api_key)):
    try:
        temp_dir = Path("temp_uploads")
        base_filename = "Berita Acara Commissioning Test BACT Document Content"
        ref_filename = "Checklist Verifikasi BA Test Commissioning"
        doc_text_path = temp_dir / f"{base_filename}.txt"
        doc_image_path = temp_dir / f"{base_filename}.jpg"
        doc_text_path_ref = temp_dir / f"{ref_filename}.txt"

        if not doc_text_path.exists():
            raise HTTPException(status_code=404, detail="Commissioning Test BACT Document text file not found")
        if not doc_text_path_ref.exists():
            raise HTTPException(status_code=404, detail="Checklist Verifikasi BA Test Commissioning text file not found")

        with open(doc_text_path, "r", encoding="utf-8") as f:
            page_1_text = f.read()
        with open(doc_text_path_ref, "r", encoding="utf-8") as f:
            page_1_text_ref = f.read()

        llm_response = telkomllm_call_ocr(extraction_prompt=commissioning_bact_extraction_prompt_ocr, ocr_result=page_1_text)
        llm_response_ref = telkomllm_call_ocr(extraction_prompt=checklist_extraction_prompt_ocr, ocr_result=page_1_text_ref)

        parsed_response = json_parse(llm_response)
        parsed_response_ref = json_parse(llm_response_ref)

        date_check = "False"
        if isinstance(parsed_response, dict) and isinstance(parsed_response_ref, dict):
            commissioning_date = parsed_response.get("tanggal", "")
            checklist_date = parsed_response_ref.get("tanggal_tanda_tangan", "")
            if commissioning_date and checklist_date:
                date_match = commissioning_date.strip().lower() == checklist_date.strip().lower()
                date_check = "True" if date_match else "False"

        return {
            "status": "success",
            "llm_response": parsed_response,
            "date_check": {"date_match": date_check}
        }
    except Exception as e:
        logger.error(f"Error in /get_bact_commissioning_signed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")