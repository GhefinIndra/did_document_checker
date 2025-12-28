# routes/lampiran_bact_router.py
from fastapi import APIRouter, Depends, HTTPException
from pathlib import Path
import asyncio
import base64
import json
import time
from typing import List, Dict, Any, Optional
from loguru import logger

from dependencies import get_api_key
from utils import json_parse, check_files_in_directory, get_waspang_reference_dates, validate_signature_date_range, validate_document_header
from docling.document_converter import DocumentConverter
from lib.prompt import (
    extract_list_designator_boq_prompt,
    extract_list_drm_boq_prompt,
    extract_list_realisasi_boq_prompt,
    extract_list_tambah_boq_prompt,
    extract_list_kurang_boq_prompt,
    signature_validation_prompt_boq,
    sign_check_prompt_multimodal,
    extract_header_boq_prompt
)
from llm_engine import telkomllm_call_ocr, telkommultimodal_call

router = APIRouter(tags=["BOQ Processor"])


class DocumentProcessor:
    """Handles document processing and text extraction"""
    
    @staticmethod
    def extract_text_with_docling(file_path: Path) -> str:
        """Extract text from document using docling"""
        try:
            # Skip docling for .txt files, go straight to fallback
            if file_path.suffix.lower() == '.txt':
                raise Exception("Skip docling for .txt files")
            
            converter = DocumentConverter()
            result = converter.convert(file_path)
            return result.document.export_to_markdown()
        except Exception as e:
            logger.error(f"Docling extraction failed for {file_path}: {e}")
            # Fallback to reading as text file
            try:
                with open(file_path, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as fallback_e:
                logger.error(f"Fallback text reading failed for {file_path}: {fallback_e}")
                return ""
    
    @staticmethod
    def find_boq_files(temp_dir: Path) -> List[Path]:
        """Find BOQ files in the temp directory"""
        boq_patterns = [
            "*Bill of Quantity*",
            "*BoQ*", 
            "*BOQ*",
            "*boq*"
        ]
        
        file_extensions = [".txt", ".xlsx", ".xls", ".pdf", ".docx", ".doc"]
        boq_files = []
        
        for pattern in boq_patterns:
            for ext in file_extensions:
                boq_files.extend(temp_dir.glob(f"{pattern}{ext}"))
        
        # Remove duplicates
        boq_files = list(set(boq_files))
        logger.info(f"Found BOQ files: {[f.name for f in boq_files]}")
        return boq_files


class ResponseCleaner:
    """Handles cleaning and parsing of LLM responses"""
    
    @staticmethod
    def clean_llm_response(response: str) -> str:
        """Clean LLM response that might be wrapped in markdown code blocks"""
        if not isinstance(response, str):
            return response
        
        response = response.strip()
        
        # Remove markdown code block wrapper
        if response.startswith('```json'):
            response = response[7:]
        elif response.startswith('```'):
            response = response[3:]
        
        if response.endswith('```'):
            response = response[:-3]
        
        cleaned = response.strip()
        
        if "{" in cleaned and "}" in cleaned:
            start_idx = cleaned.find("{")
            end_idx = cleaned.rfind("}") + 1
            cleaned = cleaned[start_idx:end_idx]
        
        logger.debug(f"Cleaned response: {cleaned}")
        return cleaned
    
    @staticmethod
    def safe_json_parse(response_str: str) -> Optional[Dict]:
        """Safely parse JSON with better error handling"""
        if not response_str:
            return None
        
        try:
            return json.loads(response_str)
        except json.JSONDecodeError as e:
            logger.error(f"JSON decode error: {e}")
            logger.error(f"Problematic JSON string: {response_str}")
            
            # Try the original json_parse from utils as fallback
            try:
                return json_parse(response_str)
            except Exception as e2:
                logger.error(f"Fallback json_parse also failed: {e2}")
                return None


class NumberProcessor:
    """Handles Indonesian number format processing"""
    
    @staticmethod
    def parse_indonesian_number(value: Any) -> int:
        """Parse Indonesian number format (dot as thousands separator)"""
        if value is None:
            return 0
            
        if isinstance(value, (int, float)):
            if isinstance(value, float):
                value_str = str(value).replace(".", "")
                return int(value_str) if value_str.isdigit() else int(value)
            return int(value)
        
        try:
            # Remove commas and dots (Indonesian thousands separator)
            clean_str = str(value).replace(",", "").replace(".", "")
            return int(clean_str) if clean_str.isdigit() else 0
        except (ValueError, AttributeError):
            logger.error(f"Failed to convert to int: {value}")
            return 0


class BOQProcessor:
    """Handles BOQ (Bill of Quantity) data processing"""
    
    @staticmethod
    def extract_list_safely(data: Any, expected_key: str, fallback_keys: Optional[List[str]] = None) -> List:
        """Extract list from response data with fallback options"""
        if fallback_keys is None:
            fallback_keys = []
            
        if not data:
            logger.warning(f"Data is empty for key {expected_key}")
            return []
        
        if isinstance(data, dict):
            # Try expected key first
            if expected_key in data and isinstance(data[expected_key], list):
                return data[expected_key]
            
            # Try fallback keys
            for key in fallback_keys:
                if key in data and isinstance(data[key], list):
                    logger.info(f"Found data using fallback key: {key}")
                    return data[key]
            
            # Find any list in the dict
            for key, value in data.items():
                if isinstance(value, list):
                    logger.info(f"Found list data in key: {key}")
                    return value
            
            return []
        
        elif isinstance(data, str):
            try:
                parsed_data = json_parse(data)
                return BOQProcessor.extract_list_safely(parsed_data, expected_key, fallback_keys)
            except Exception as e:
                logger.error(f"Failed to parse string data for {expected_key}: {e}")
                return []
        
        elif isinstance(data, list):
            return data
        
        return []
    
    @staticmethod
    def combine_boq_lists(designator_data: Dict, drm_data: Dict, realisasi_data: Dict, tambah_data: Dict, kurang_data: Dict) -> List[Dict]:
        """Combine BOQ lists into a single list and calculate final values"""
        logger.info("Combining BOQ lists")
        
        # Extract lists with fallbacks
        designator_list = BOQProcessor.extract_list_safely(
            designator_data, "List designator", 
            ["list_designator", "designator", "List Designator"]
        )
        
        drm_list = BOQProcessor.extract_list_safely(
            drm_data, "List drm", 
            ["list_drm", "drm", "List DRM", "List Drm"]
        )
        
        realisasi_list = BOQProcessor.extract_list_safely(
            realisasi_data, "List realisasi", 
            ["list_realisasi", "realisasi", "List Realisasi"]
        )
        
        tambah_list = BOQProcessor.extract_list_safely(
            tambah_data, "List tambah", 
            ["list_tambah", "tambah", "List Tambah"]
        )
        
        kurang_list = BOQProcessor.extract_list_safely(
            kurang_data, "List kurang", 
            ["list_kurang", "kurang", "List Kurang"]
        )
        
        max_length = max(len(designator_list), len(drm_list), len(realisasi_list), len(tambah_list), len(kurang_list))
        
        if max_length == 0:
            logger.warning("All BOQ lists are empty")
            return []
        
        combined_boq = []
        
        for i in range(max_length):
            # Get designator
            designator = str(designator_list[i]) if i < len(designator_list) and designator_list[i] else ""
            
            # Get and process values
            drm = NumberProcessor.parse_indonesian_number(
                drm_list[i] if i < len(drm_list) else None
            )
            
            realisasi = NumberProcessor.parse_indonesian_number(
                realisasi_list[i] if i < len(realisasi_list) else None
            )
            
            tambah = NumberProcessor.parse_indonesian_number(
                tambah_list[i] if i < len(tambah_list) else None
            )
            
            kurang = NumberProcessor.parse_indonesian_number(
                kurang_list[i] if i < len(kurang_list) else None
            )
            
            # Calculate final values: drm + tambah - kurang
            calculated_realisasi = drm + tambah - kurang
            
            # Check if calculated equals actual realisasi
            is_valid = calculated_realisasi == realisasi
            
            boq_item = {
                "designator": designator,
                "drm": drm,
                "tambah": tambah,
                "kurang": kurang,
                "calculated_realisasi": calculated_realisasi,
                "actual_realisasi": realisasi,
                "is_valid": is_valid
            }
            
            combined_boq.append(boq_item)
        
        logger.info(f"Combined {len(combined_boq)} BOQ items")
        return combined_boq


class LLMProcessor:
    """Handles LLM API calls and response processing for BOQ data"""
    
    def __init__(self):
        self.response_cleaner = ResponseCleaner()
    
    async def _process_boq_extraction(self, boq_files: List[Path], prompt: str, response_key: str) -> Dict:
        """Generic BOQ processing method"""
        try:
            if not boq_files:
                logger.warning(f"No BOQ files found for {response_key}")
                return {response_key: []}
            
            combined_text = ""
            for file_path in boq_files:
                text = DocumentProcessor.extract_text_with_docling(file_path)
                combined_text += f"\n--- File: {file_path.name} ---\n{text}\n"
            
            if not combined_text.strip():
                logger.warning("No text extracted from BOQ files")
                return {response_key: []}
            
            logger.debug(f"Sending to LLM for {response_key}: {combined_text[-500:]}")

            llm_response = await telkomllm_call_ocr(prompt, combined_text)
            logger.debug(f"Raw {response_key} BOQ LLM Response: {llm_response}")

            # Check if response is error dict
            if isinstance(llm_response, dict) and 'error' in llm_response:
                logger.error(f"LLM returned error for {response_key}: {llm_response['error']}")
                return {response_key: []}
            
            cleaned_response = self.response_cleaner.clean_llm_response(llm_response)
            parsed_response = self.response_cleaner.safe_json_parse(cleaned_response)
            
            if parsed_response is None:
                logger.error(f"Failed to parse {response_key} BOQ response")
                return {response_key: []}
            
            if isinstance(parsed_response, dict):
                return parsed_response
            elif isinstance(parsed_response, list):
                return {response_key: parsed_response}
            else:
                logger.warning(f"Unexpected response type for {response_key} BOQ: {type(parsed_response)}")
                return {response_key: []}
                
        except Exception as e:
            logger.error(f"{response_key} BOQ LLM call failed: {e}")
            return {response_key: []}
    
    async def process_designator_boq(self, boq_files: List[Path]) -> Dict:
        """Process designator BOQ extraction"""
        return await self._process_boq_extraction(boq_files, extract_list_designator_boq_prompt, "List designator")
    
    async def process_drm_boq(self, boq_files: List[Path]) -> Dict:
        """Process DRM BOQ extraction"""
        return await self._process_boq_extraction(boq_files, extract_list_drm_boq_prompt, "List drm")
    
    async def process_realisasi_boq(self, boq_files: List[Path]) -> Dict:
        """Process realisasi BOQ extraction"""
        return await self._process_boq_extraction(boq_files, extract_list_realisasi_boq_prompt, "List realisasi")
    
    async def process_tambah_boq(self, boq_files: List[Path]) -> Dict:
        """Process tambah BOQ extraction"""
        return await self._process_boq_extraction(boq_files, extract_list_tambah_boq_prompt, "List tambah")
    
    async def process_kurang_boq(self, boq_files: List[Path]) -> Dict:
        """Process kurang BOQ extraction"""
        return await self._process_boq_extraction(boq_files, extract_list_kurang_boq_prompt, "List kurang")
    
    async def process_waspang_boq(self, boq_files: List[Path]) -> Dict:
        """Process perusahaan Waspang extraction using simple text search"""
        try:
            for file_path in boq_files:
                text = DocumentProcessor.extract_text_with_docling(file_path)
                for line in text.split('\n'):
                    if "WASPANG" in line.upper():
                        parts = line.upper().split("WASPANG", 1)
                        if len(parts) > 1 and parts[1].strip():
                            return {"List perusahaan": [parts[1].strip()]}
            return {"List perusahaan": []}
        except Exception as e:
            logger.error(f"Waspang BOQ processing failed: {e}")
            return {"List perusahaan": []}
    
    async def process_signature_validation(self, boq_files: List[Path]) -> Dict:
        """Process signature validation for BOQ documents"""
        try:
            temp_dir = boq_files[0].parent if boq_files else Path("temp_uploads")
            img_files = list(temp_dir.glob("*Bill of Quantity*.jpg")) + list(temp_dir.glob("*BoQ*.jpg"))
            
            logger.info(f"Looking for BOQ images in: {temp_dir}")
            logger.info(f"Found BOQ image files: {[f.name for f in img_files]}")

            if not img_files:
                logger.warning("No BOQ image files found for signature validation")
                return {"waspang_pendamping_signature_valid": False, "pelaksana_signature_valid": False}
            
            with open(img_files[0], "rb") as f:
                img_base64 = base64.b64encode(f.read()).decode()
            
            signature_validation = await telkommultimodal_call(signature_validation_prompt_boq, img_base64)
            return json_parse(signature_validation)
        except Exception as e:
            logger.error(f"BOQ signature validation failed: {e}")
            return {"waspang_pendamping_signature_valid": False, "pelaksana_signature_valid": False}
        
    async def process_boq_multimodal_signature(self, boq_files: List[Path]) -> Dict:
        """Process multimodal signature extraction for BOQ documents"""
        try:
            temp_dir = boq_files[0].parent if boq_files else Path("temp_uploads")
            img_files = list(temp_dir.glob("*Bill of Quantity*.jpg")) + list(temp_dir.glob("*BoQ*.jpg"))
            
            if not img_files:
                logger.warning("No BOQ image files found for multimodal signature extraction")
                return {"name": "", "date": "", "is_signed": "False"}
            
            with open(img_files[0], "rb") as f:
                img_base64 = base64.b64encode(f.read()).decode()
            
            multimodal_result = await telkommultimodal_call(sign_check_prompt_multimodal, img_base64)
            return json_parse(multimodal_result)
        except Exception as e:
            logger.error(f"BOQ multimodal signature extraction failed: {e}")
            return {"name": "", "date": "", "is_signed": "False"}
    async def process_header_boq(self, boq_files: List[Path]) -> Dict:
        """Process header extraction from BOQ documents"""
        try:
            if not boq_files:
                return {}

            # Ambil file pertama untuk extract header
            text = DocumentProcessor.extract_text_with_docling(boq_files[0])

            llm_response = await telkomllm_call_ocr(extract_header_boq_prompt, text)

            if isinstance(llm_response, dict) and 'error' in llm_response:
                logger.error(f"LLM returned error for header: {llm_response['error']}")
                return {}

            cleaned_response = self.response_cleaner.clean_llm_response(llm_response)
            parsed_response = self.response_cleaner.safe_json_parse(cleaned_response)

            return parsed_response if parsed_response else {}

        except Exception as e:
            logger.error(f"Header BOQ extraction failed: {e}")
            return {}

    async def process_boq_table_multimodal(self, boq_files: List[Path]) -> List[Dict]:
        """Extract complete BOQ table using multimodal LLM (all columns at once)"""
        try:
            if not boq_files:
                logger.warning("No BOQ files found for multimodal extraction")
                return []

            # Find image file
            temp_dir = boq_files[0].parent if boq_files else Path("temp_uploads")
            img_files = list(temp_dir.glob("*Bill of Quantity*.jpg")) + list(temp_dir.glob("*BoQ*.jpg"))

            if not img_files:
                logger.warning("No BOQ image files found for multimodal extraction")
                return []

            logger.info(f"Using BOQ image: {img_files[0].name}")

            # Convert image to base64
            with open(img_files[0], "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()

            # Multimodal prompt untuk ekstrak tabel BoQ
            boq_table_extraction_prompt = """
You are analyzing a Bill of Quantity (BoQ) table image from a commissioning test document in Bahasa Indonesia.

Extract ALL rows from the main BoQ table with these columns:
- NO: Row number
- DESIGNATOR: Item code (e.g., AC-OF-SM-24-SC, OS-SM-1, PC-APC/UPC-652-A1)
- URAIAN PEKERJAAN: Work description (can be ignored)
- SATUAN: Unit (meter, core, pcs, set, unit, track)
- JUMLAH section with sub-columns:
  - DRM: First number after unit (e.g., 2.715 means 2715)
  - REALISASI: Second number (actual quantity)
  - TAMBAH: Third number (additions, can be "-" meaning 0)
  - KURANG: Fourth number (reductions, can be "-" meaning 0)

### IMPORTANT Number Format Rules:
1. Indonesian format uses DOT (.) as thousands separator
   - "2.715" means 2715 (two thousand seven hundred fifteen)
   - "24" means 24 (twenty four)
2. Dash "-" means 0 (zero)
3. Remove dots when extracting numbers: 2.715 → 2715
4. Extract in the exact order: DRM, REALISASI, TAMBAH, KURANG

### Instructions:
1. Look at the table structure visually
2. Identify column positions: DRM is first after SATUAN, REALISASI is second, etc.
3. Extract ALL rows from the table (typically 10-20 rows)
4. For each row extract: NO, DESIGNATOR, DRM, REALISASI, TAMBAH, KURANG
5. Convert dots to actual numbers: 2.715 → 2715

### Output Format (JSON):
{
  "boq_items": [
    {
      "no": 23,
      "designator": "AC-OF-SM-24-SC",
      "drm": 2715,
      "realisasi": 2770,
      "tambah": 55,
      "kurang": 0
    },
    {
      "no": 29,
      "designator": "OS-SM-1",
      "drm": 24,
      "realisasi": 24,
      "tambah": 0,
      "kurang": 0
    }
  ]
}

### Validation:
- All DRM, REALISASI, TAMBAH, KURANG must be integers (not strings)
- Dash "-" must be converted to 0
- Dots in numbers must be removed (2.715 → 2715)
- Extract ALL rows visible in the table

Return ONLY valid JSON, no additional text.
"""

            logger.info("Sending BOQ image to multimodal LLM for table extraction")
            llm_response = await telkommultimodal_call(boq_table_extraction_prompt, img_b64)

            logger.debug(f"Raw multimodal BOQ response: {llm_response}")

            # Parse response
            cleaned_response = self.response_cleaner.clean_llm_response(llm_response)
            parsed_response = self.response_cleaner.safe_json_parse(cleaned_response)

            if not parsed_response or not isinstance(parsed_response, dict):
                logger.error("Failed to parse multimodal BOQ response")
                return []

            boq_items = parsed_response.get("boq_items", [])

            if not boq_items:
                logger.warning("No BOQ items found in multimodal response")
                return []

            logger.info(f"Successfully extracted {len(boq_items)} BOQ items using multimodal")

            # Process and validate each item
            processed_items = []
            for item in boq_items:
                try:
                    drm = NumberProcessor.parse_indonesian_number(item.get("drm", 0))
                    realisasi = NumberProcessor.parse_indonesian_number(item.get("realisasi", 0))
                    tambah = NumberProcessor.parse_indonesian_number(item.get("tambah", 0))
                    kurang = NumberProcessor.parse_indonesian_number(item.get("kurang", 0))

                    calculated_realisasi = drm + tambah - kurang
                    is_valid = calculated_realisasi == realisasi

                    processed_item = {
                        "designator": str(item.get("designator", "")).strip(),
                        "drm": drm,
                        "tambah": tambah,
                        "kurang": kurang,
                        "calculated_realisasi": calculated_realisasi,
                        "actual_realisasi": realisasi,
                        "is_valid": is_valid
                    }

                    processed_items.append(processed_item)

                except Exception as e:
                    logger.error(f"Error processing BOQ item: {e}")
                    continue

            return processed_items

        except Exception as e:
            logger.error(f"Multimodal BOQ table extraction failed: {e}", exc_info=True)
            return []
   
@router.get("/DID_AI/validate_boq_attachment")
async def process_boq(x_api_key: str = Depends(get_api_key)):

    """Main endpoint for processing BOQ documents"""
    start_time = time.time()
    
    # Initialize processors
    doc_processor = DocumentProcessor()
    llm_processor = LLMProcessor()
    
    # Setup paths
    temp_dir = Path("temp_uploads")
    
    # Find BOQ files
    boq_files = doc_processor.find_boq_files(temp_dir)
    
    if not boq_files:
        raise HTTPException(404, "No BOQ files found")
    
    try:
        # Execute all BOQ processing tasks concurrently
        # NEW: Using multimodal for table extraction instead of 5 separate OCR calls
        tasks = [
            llm_processor.process_boq_table_multimodal(boq_files),  # Multimodal extraction
            llm_processor.process_waspang_boq(boq_files),
            llm_processor.process_signature_validation(boq_files),
            llm_processor.process_boq_multimodal_signature(boq_files),
            llm_processor.process_header_boq(boq_files)
        ]

        results = await asyncio.gather(*tasks)
        combined_boq_barang, waspang_data, signature_validation_data, multimodal_signature_data, header_data = results

        logger.info(f"Multimodal extraction returned {len(combined_boq_barang)} BOQ items")

        mapped_header = {
            "PROYEK": header_data.get("nama_proyek"),
            "KONTRAK": header_data.get("nama_kontrak"),
            "SURAT_PESANAN": header_data.get("surat_pesanan"),
            "WITEL": header_data.get("witel"),
            "LOKASI": header_data.get("lokasi"),
            "PELAKSANA": header_data.get("pelaksana")
        }

        header_validation = validate_document_header(mapped_header, temp_dir)
        perusahaan_waspang = waspang_data.get("List perusahaan", [""])[0].strip()
        valid_companies = ["PT. Telkom Indonesia", "PT Infrastruktur Telekomunikasi Indonesia"]
        valid_companies_clean = [c.lower() for c in valid_companies]
        waspang_valid = perusahaan_waspang.lower() in valid_companies_clean

    except Exception as e:
        logger.error(f"BOQ processing failed: {e}", exc_info=True)
        raise HTTPException(500, f"BOQ processing failed: {str(e)}")
    
    # Date validation logic 
    boq_signature_date = multimodal_signature_data.get("date", "")

    # Get reference dates from Waspang document  
    surat_pesanan_date, waspang_signature_date = get_waspang_reference_dates(temp_dir)

    # Validate signature date range
    date_validation_info = {
        "boq_signature_date": boq_signature_date,
        "reference_start_date": surat_pesanan_date, 
        "reference_end_date": waspang_signature_date,
        "is_valid_range": False,
        "validation_message": "Invalid date range"
    }

    if surat_pesanan_date and waspang_signature_date and boq_signature_date != "Not Available":
        signature_date_valid = validate_signature_date_range(
            boq_signature_date,
            surat_pesanan_date,
            waspang_signature_date
        )
        date_validation_info.update({
            "is_valid_range": signature_date_valid,
            "validation_message": "Valid date range" if signature_date_valid else "Signature date outside valid range"
        })
    elif not surat_pesanan_date or not waspang_signature_date:
        date_validation_info["validation_message"] = "Reference dates not available from Waspang document"
    elif boq_signature_date == "Not Available":
        date_validation_info["validation_message"] = "BoQ signature date not available"
        
    processing_time = time.time() - start_time
    
    return {
        "status": "success",
        "time": processing_time,
        "boq_barang": combined_boq_barang,
        "boq_files_found": [f.name for f in boq_files],
        "signature_validation": signature_validation_data,
        "header_validation": header_validation,
        "waspang_check": {
            "perusahaan_waspang": perusahaan_waspang,
            "is_valid": waspang_valid
        },
        "date_validation": date_validation_info
    }