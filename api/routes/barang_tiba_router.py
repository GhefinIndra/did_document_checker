# routers/checklist_router.py
from fastapi import APIRouter, Depends, HTTPException
from pathlib import Path
import asyncio
import base64
import json
import time
from typing import List, Dict, Any, Optional
from loguru import logger

from dependencies import get_api_key
from utils import json_parse, check_files_in_directory, validate_document_header, get_waspang_reference_dates, validate_signature_date_range
from docling.document_converter import DocumentConverter
from lib.prompt import (
    extraction_barang_tiba_prompt, 
    sign_check_prompt_multimodal, 
    extract_list_nama_volume_barang_tiba_prompt, 
    extract_list_keterangan_barang_tiba_prompt, 
    extract_list_satuan_barang_tiba_prompt,
    extract_list_designator_boq_prompt,
    extract_list_drm_boq_prompt,
    extract_list_realisasi_boq_prompt,
    signature_validation_prompt_barang_tiba,
    extract_barang_tiba_date_prompt
)
from llm_engine import telkomllm_call_ocr, telkommultimodal_call

router = APIRouter(tags=["Check Dokumen Checklist"])


class DocumentProcessor:
    """Handles document processing and text extraction"""
    
    @staticmethod
    def extract_text_with_docling(file_path: Path) -> str:
        """Extract text from document using docling"""
        try:
            converter = DocumentConverter()
            result = converter.convert(file_path).document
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
        logger.debug(f"Cleaned response: {cleaned}")
        return cleaned
    
    @staticmethod
    def safe_json_parse(response_str: str) -> Optional[Dict]:
        """Safely parse JSON with better error handling"""
        if not response_str:
            return None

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
            logger.error(f"Problematic JSON string: {response_str[:200]}...")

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
                # Handle cases like 2.715 -> 2715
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


class BarangProcessor:
    """Handles barang (items) data processing and combination"""
    
    @staticmethod
    def parse_nama_volume_item(item_data: Any) -> tuple[str, str]:
        """Parse name and volume from various item formats"""
        if isinstance(item_data, dict):
            if item_data:
                nama_barang = list(item_data.values())[0]
                logger.debug(f"Processing dict item: {item_data}    -> nama_barang: {nama_barang}")
                volume = list(item_data.values())[1]
                return nama_barang, volume
            return "", ""
        
        item_text = str(item_data)
        logger.debug(f"Processing string item: '{item_text}'")
        
        # Handle dictionary-like string format
        if item_text.startswith("{'") and item_text.endswith("'}"):
            try:
                clean_text = item_text[2:-2]  # Remove "{'  and  '}"
                if "': " in clean_text:
                    parts = clean_text.split("': ", 1)
                    return parts[0].strip(), parts[1].strip()
                return clean_text, ""
            except Exception as e:
                logger.error(f"Error parsing dict-like string: {e}")
                return item_text.strip(), ""
        
        # Handle various separators
        separators = [" - ", ": ", " "]
        for sep in separators:
            if sep in item_text:
                if sep == " ":
                    # For space separator, split by last space if last part looks like a number
                    parts = item_text.rsplit(" ", 1)
                    if len(parts) == 2 and parts[1].replace(".", "").replace(",", "").isdigit():
                        return parts[0].strip(), parts[1].strip()
                else:
                    parts = item_text.split(sep, 1)
                    return parts[0].strip(), parts[1].strip()
        
        return item_text.strip(), ""
    
    @staticmethod
    def combine_barang_lists(nama_volume_data: Dict, keterangan_data: Dict, satuan_data: Dict) -> List[Dict]:
        """Combine separate lists into a single list of barang objects"""

        # Safety check: ensure all inputs are dicts, not strings
        if isinstance(nama_volume_data, str):
            logger.warning("nama_volume_data is string, attempting to parse")
            try:
                nama_volume_data = json_parse(nama_volume_data)
                if not isinstance(nama_volume_data, dict):
                    nama_volume_data = {"List Barang": []}
            except:
                nama_volume_data = {"List Barang": []}

        if isinstance(keterangan_data, str):
            logger.warning("keterangan_data is string, attempting to parse")
            try:
                keterangan_data = json_parse(keterangan_data)
                if not isinstance(keterangan_data, dict):
                    keterangan_data = {"List Barang": []}
            except:
                keterangan_data = {"List Barang": []}

        if isinstance(satuan_data, str):
            logger.warning("satuan_data is string, attempting to parse")
            try:
                satuan_data = json_parse(satuan_data)
                if not isinstance(satuan_data, dict):
                    satuan_data = {"List Barang": []}
            except:
                satuan_data = {"List Barang": []}

        logger.info(f"Combining barang lists from: {len(nama_volume_data)}, {len(keterangan_data)}, {len(satuan_data)} items")

        # Extract lists
        nama_volume_list = nama_volume_data.get("List Barang", [])
        keterangan_list = keterangan_data.get("List Barang", [])
        satuan_list = satuan_data.get("List Barang", [])
        
        max_length = max(len(nama_volume_list), len(keterangan_list), len(satuan_list))
        list_barang = []
        
        for i in range(max_length):
            # Parse nama and volume
            nama_barang = ""
            volume = ""
            if i < len(nama_volume_list) and nama_volume_list[i]:
                nama_barang, volume = BarangProcessor.parse_nama_volume_item(nama_volume_list[i])
            
            # Get other fields
            keterangan = str(keterangan_list[i]) if i < len(keterangan_list) and keterangan_list[i] else ""
            satuan = str(satuan_list[i]) if i < len(satuan_list) and satuan_list[i] else ""
            
            barang_item = {
                "nama_barang": nama_barang,
                "volume": volume,
                "satuan": satuan,
                "keterangan": keterangan
            }
            
            list_barang.append(barang_item)
        
        logger.info(f"Combined {len(list_barang)} barang items")
        return list_barang


class ValidationProcessor:
    """Handles validation between barang and BOQ data"""
    
    @staticmethod
    def normalize_name(name: str) -> str:
        """Normalize item name for comparison"""
        if not name:
            return ""
        # Convert to lowercase, remove extra spaces, special characters
        normalized = name.lower().strip()
        # Remove common variations in naming
        normalized = normalized.replace("-", "").replace("_", "").replace(" ", "")
        return normalized
    
    @staticmethod
    def find_matching_boq_item(nama_barang: str, boq_items: List[Dict]) -> Optional[Dict]:
        """Find matching BOQ item based on designator/name"""
        if not nama_barang:
            return None
            
        normalized_nama = ValidationProcessor.normalize_name(nama_barang)
        
        for boq_item in boq_items:
            designator = boq_item.get("designator", "")
            normalized_designator = ValidationProcessor.normalize_name(designator)
            
            # Exact match after normalization
            if normalized_nama == normalized_designator:
                logger.debug(f"Found exact match: {nama_barang} -> {designator}")
                return boq_item
            
            # Partial match (designator contains nama_barang or vice versa)
            if normalized_nama in normalized_designator or normalized_designator in normalized_nama:
                logger.debug(f"Found partial match: {nama_barang} -> {designator}")
                return boq_item
        
        logger.warning(f"No matching BOQ item found for: {nama_barang}")
        return None
    
    @staticmethod
    def validate_volume_vs_realisasi(volume_str: str, realisasi: int) -> str:
        """Validate if volume matches realisasi"""
        if not volume_str:
            return "invalid" if realisasi > 0 else "valid"
        
        try:
            # Parse volume using NumberProcessor
            volume_cleaned = str(volume_str).replace(",", "").replace(".", "")
            volume = int(volume_cleaned) if volume_cleaned.isdigit() else 0
            
            # Compare volumes
            if volume == realisasi:
                return "valid"
            else:
                logger.debug(f"Volume mismatch: {volume} != {realisasi}")
                return "invalid"
        except (ValueError, AttributeError):
            logger.error(f"Failed to parse volume: {volume_str}")
            return "invalid"
    
    @staticmethod
    def create_validated_items(barang_list: List[Dict], boq_list: List[Dict]) -> List[Dict]:
        """Create validated items by comparing barang and BOQ data"""
        validated_items = []
        
        
        logger.info(f"Starting validation with {len(barang_list)} barang items and {len(boq_list)} BOQ items")
        logger.debug(f"Barang List Sample: {barang_list[:3]}")
        logger.debug(f"BOQ List Sample: {boq_list[:3]}")
        for barang_item in barang_list:
            nama_barang = barang_item.get("nama_barang", "")
            volume_barang = barang_item.get("volume", "")
            
            # Skip items without name
            if not nama_barang.strip():
                logger.debug("Skipping barang item without name")
                continue
            
            # Find matching BOQ item
            matching_boq = ValidationProcessor.find_matching_boq_item(nama_barang, boq_list)
            
            if matching_boq:
                realisasi_boq = matching_boq.get("realisasi", 0)
                
                # Validate volume vs realisasi
                validation_status = ValidationProcessor.validate_volume_vs_realisasi(volume_barang, realisasi_boq)
                
                validated_item = {
                    "nama_barang": nama_barang,
                    "volume_barang": volume_barang,
                    "realisasi_boq": realisasi_boq,
                    "validation": validation_status,
                    # Include additional info for reference
                    "boq_designator": matching_boq.get("designator", ""),
                    "boq_drm": matching_boq.get("drm", 0),
                    "boq_selisih": matching_boq.get("selisih"),
                    "satuan": barang_item.get("satuan", ""),
                    "keterangan": barang_item.get("keterangan", "")
                }
                
                validated_items.append(validated_item)
                logger.debug(f"Added validated item: {nama_barang} - {validation_status}")
            else:
                logger.info(f"No BOQ match found for '{nama_barang}', skipping")
        
        logger.info(f"Created {len(validated_items)} validated items")
        return validated_items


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
    def combine_boq_lists(designator_data: Dict, drm_data: Dict, realisasi_data: Dict) -> List[Dict]:
        """Combine BOQ lists into a single list and calculate differences"""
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
        
        max_length = max(len(designator_list), len(drm_list), len(realisasi_list))
        
        if max_length == 0:
            logger.warning("All BOQ lists are empty")
            return []
        
        combined_boq = []
        
        for i in range(max_length):
            # Get designator
            designator = str(designator_list[i]) if i < len(designator_list) and designator_list[i] else ""
            
            # Get and process DRM value
            drm = NumberProcessor.parse_indonesian_number(
                drm_list[i] if i < len(drm_list) else None
            )
            
            # Get and process realisasi value
            realisasi = NumberProcessor.parse_indonesian_number(
                realisasi_list[i] if i < len(realisasi_list) else None
            )
            
            # Calculate difference
            selisih = drm - realisasi
            
            boq_item = {
                "designator": designator,
                "drm": drm,
                "realisasi": realisasi,
                "selisih": selisih
            }
            
            combined_boq.append(boq_item)
        
        logger.info(f"Combined {len(combined_boq)} BOQ items")
        return combined_boq


class LLMProcessor:
    """Handles LLM API calls and response processing"""
    
    def __init__(self):
        self.response_cleaner = ResponseCleaner()
    
    async def process_basic_info(self, text: str) -> Dict:
        """Process basic information extraction"""
        try:
            llm_response = await telkomllm_call_ocr(extraction_barang_tiba_prompt, text)
            return json_parse(llm_response)
        except Exception as e:
            logger.error(f"Basic info LLM call failed: {e}")
            raise HTTPException(500, "Basic info LLM call failed")
    
    async def process_nama_volume(self, text: str) -> Dict:
        """Process name and volume extraction"""
        try:
            llm_response = await telkomllm_call_ocr(extract_list_nama_volume_barang_tiba_prompt, text)
            logger.debug(f"Raw Nama Volume LLM Response: {llm_response}")
            return json_parse(llm_response)
        except Exception as e:
            logger.error(f"Name volume LLM call failed: {e}")
            return {"List Barang": []}
    
    async def process_keterangan(self, text: str) -> Dict:
        """Process keterangan extraction"""
        try:
            llm_response = await telkomllm_call_ocr(extract_list_keterangan_barang_tiba_prompt, text)
            return json_parse(llm_response)
        except Exception as e:
            logger.error(f"Keterangan LLM call failed: {e}")
            return {"List Barang": []}
    
    async def process_satuan(self, text: str) -> Dict:
        """Process satuan extraction"""
        try:
            llm_response = await telkomllm_call_ocr(extract_list_satuan_barang_tiba_prompt, text)
            return json_parse(llm_response)
        except Exception as e:
            logger.error(f"Satuan LLM call failed: {e}")
            return {"List Barang": []}
    
    async def process_sign_check(self, img_path: Path) -> Dict:
        """Process sign check"""
        try:
            with open(img_path, "rb") as f:
                img_base64 = base64.b64encode(f.read()).decode()
            
            sign_check = await telkommultimodal_call(sign_check_prompt_multimodal, img_base64)
            return json_parse(sign_check)
        except Exception as e:
            logger.error(f"Sign check failed: {e}")
            return {"is_signed": "False"}
    
    async def _process_boq_extraction(self, boq_files: List[Path], prompt: str, response_key: str) -> Dict:
        """Generic BOQ processing method"""
        try:
            if not boq_files:
                logger.warning(f"No BOQ files found for {response_key}")
                return {response_key: []}
            
            combined_text = ""
            with open(boq_files[0], 'r', encoding='utf-8') as file:
                combined_text = file.read()
            
            if not combined_text.strip():
                logger.warning("No text extracted from BOQ files")
                return {response_key: []}
            
            llm_response = await telkomllm_call_ocr(prompt, combined_text)
            logger.debug(f"Raw {response_key} BOQ LLM Response: {llm_response}")
            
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
    
    async def process_signature_validation(self, img_path: Path) -> Dict:
        """Process signature validation"""
        try:
            with open(img_path, "rb") as f:
                img_base64 = base64.b64encode(f.read()).decode()
            
            signature_validation = await telkommultimodal_call(signature_validation_prompt_barang_tiba, img_base64)
            return json_parse(signature_validation)
        except Exception as e:
            logger.error(f"Signature validation failed: {e}")
            return {"waspang_signature_valid": False, "pelaksana_signature_valid": False}
        
    async def process_barang_tiba_date(self, text: str) -> Dict:
        """Process barang tiba date extraction"""
        try:
            llm_response = await telkomllm_call_ocr(extract_barang_tiba_date_prompt, text)
            return json_parse(llm_response)
        except Exception as e:
            logger.error(f"Barang tiba date extraction failed: {e}")
            return {"date": None}

@router.get("/DID_AI/get_barang_tiba")
async def barang_tiba(x_api_key: str = Depends(get_api_key)):
    """Main endpoint for processing barang tiba documents"""
    start_time = time.time()
    
    # Initialize processors
    doc_processor = DocumentProcessor()
    llm_processor = LLMProcessor()
    barang_processor = BarangProcessor()
    boq_processor = BOQProcessor()
    validation_processor = ValidationProcessor()
    
    # Setup paths
    temp_dir = Path("temp_uploads")
    base_name = "Berita Acara Barang Tiba di Lokasi"
    txt_path = temp_dir / f"{base_name}.txt"
    img_paths = list(temp_dir.glob(f"{base_name}*.jpg"))
    
    # Validate required files
    if not txt_path.exists(): 
        raise HTTPException(404, "Text file not found")
    if not img_paths: 
        raise HTTPException(404, "Image file not found")
    
    # Read text content
    with open(txt_path, "r", encoding="utf-8") as f:
        text = f.read()
    
    # Find BOQ files
    boq_files = doc_processor.find_boq_files(temp_dir)
    
    try:
        # Execute all processing tasks concurrently
        tasks = [
            llm_processor.process_basic_info(text),
            llm_processor.process_nama_volume(text),
            llm_processor.process_keterangan(text),
            llm_processor.process_satuan(text),
            llm_processor.process_barang_tiba_date(text),
            llm_processor.process_sign_check(img_paths[0]),
            llm_processor.process_signature_validation(img_paths[0]),
            llm_processor.process_designator_boq(boq_files),
            llm_processor.process_drm_boq(boq_files),
            llm_processor.process_realisasi_boq(boq_files)
        ]
        
        results = await asyncio.gather(*tasks)
        (basic_info, nama_volume_data, keterangan_data, satuan_data, date_data, 
         sign_data, signature_validation_data, designator_data, drm_data, realisasi_data) = results

        barang_tiba_date = date_data.get("date")

        # Get reference dates from Waspang document
        surat_pesanan_date, waspang_signature_date = get_waspang_reference_dates(temp_dir)

        # Validate date range
        date_validation_info = {
            "barang_tiba_date": barang_tiba_date,
            "reference_start_date": surat_pesanan_date,
            "reference_end_date": waspang_signature_date,
            "is_valid_range": False,
            "validation_message": "Invalid date range"
        }

        if surat_pesanan_date and waspang_signature_date and barang_tiba_date:
            signature_date_valid = validate_signature_date_range(
                barang_tiba_date, 
                surat_pesanan_date, 
                waspang_signature_date
            )
            date_validation_info.update({
                "is_valid_range": signature_date_valid,
                "validation_message": "Valid date range" if signature_date_valid else "Date outside valid range"
            })
        elif not surat_pesanan_date or not waspang_signature_date:
            date_validation_info["validation_message"] = "Reference dates not available from Waspang document"
        elif not barang_tiba_date:
            date_validation_info["validation_message"] = "Barang Tiba date not found in document"

        perusahaan_waspang = basic_info.get("perusahaan_waspang", "").strip()
        valid_companies = ["PT. Telkom Indonesia", "PT Infrastruktur Telekomunikasi Indonesia"]
        valid_companies_clean = [c.lower() for c in valid_companies]
        waspang_valid = perusahaan_waspang.lower() in valid_companies_clean

        mapped_header = {
            "PROYEK": basic_info.get("nama_proyek"),
            "KONTRAK": basic_info.get("nama_kontrak"),
            "SURAT_PESANAN": basic_info.get("surat_pesanan"),
            "WITEL": basic_info.get("witel"),
            "LOKASI": basic_info.get("lokasi"),
            "PELAKSANA": basic_info.get("pelaksana")
        }
        
        header_validation = validate_document_header(mapped_header, temp_dir)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Concurrent processing failed: {e}")
        raise HTTPException(500, "Processing failed")
    
    # Combine results
    combined_list_barang = barang_processor.combine_barang_lists(
        nama_volume_data, keterangan_data, satuan_data
    )
    
    combined_boq_barang = boq_processor.combine_boq_lists(
        designator_data, drm_data, realisasi_data
    )
    
    # Create validated items by comparing barang and BOQ
    validated_items = validation_processor.create_validated_items(
        combined_list_barang, combined_boq_barang
    )

    validated_items_clean = []
    for item in validated_items:
        filtered_item = {
            "nama_barang": item.get("nama_barang"),
            "volume_barang": item.get("volume_barang"),
            "realisasi_boq": item.get("realisasi_boq"),
            "validation": item.get("validation")
        }
        
        # Append filtered item to validated_items list
        validated_items_clean.append(filtered_item)
    
    processing_time = time.time() - start_time
    
    return {
        "status": "success",
        "time": processing_time,
        "llm_response": basic_info,
        "list_barang": combined_list_barang,
        "boq_barang": combined_boq_barang,
        "validated_items": validated_items_clean,  # New validated data
        "boq_files_found": [f.name for f in boq_files],
        "sign_check": sign_data,
        "signature_validation": signature_validation_data,
        "waspang_valid": {
            "perusahaan_waspang": perusahaan_waspang,
            "is_valid": waspang_valid
        },
        "header_validation": header_validation,
        "date_validation": date_validation_info
    }