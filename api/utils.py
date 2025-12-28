# utils.py
import json
from typing import Dict, Any, Union
from pathlib import Path
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple
import os
import re

def json_parse(json_str: str) -> Union[Dict[str, Any], str]:
    if isinstance(json_str, dict):
        return json_str
    if not isinstance(json_str, str):
        return str(json_str)
    
    json_str = json_str.strip()
    
    # Remove markdown code blocks
    if "```json" in json_str:
        # Extract content between ```json and ```
        start = json_str.find("```json") + 7
        end = json_str.find("```", start)
        if end != -1:
            json_str = json_str[start:end].strip()
    elif "```" in json_str:
        # Extract content between ``` and ```
        start = json_str.find("```") + 3
        end = json_str.find("```", start)
        if end != -1:
            json_str = json_str[start:end].strip()
    
    # Find JSON object boundaries
    start = json_str.find("{")
    end = json_str.rfind("}") + 1
    if start == -1 or end <= start:
        return json_str
    
    json_str = json_str[start:end]
    
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return json_str

def check_files_in_directory(list_ok, directory):
    filename_mapping = {
        "BA Test Commissioning": "Berita Acara Commissioning Test BACT Document Content.txt",
        "BA Test Commisioning": "Berita Acara Commissioning Test BACT Document Content.txt",
        "Laporan 100% Waspang": "Laporan Pekerjaan Selesai 100.txt",
        "BoQ hasil opname": "Lampiran Berita Acara Commissioning Test Bill of Quantity BoQ.txt",
        "Hasil ukur OTDR": "Hasil Ukur OTDR.txt",
        "Hasil ukur Power Meter": "Evidence Pengukuran OPM.txt"
    }
    directory = os.path.abspath(directory)
    result = []
    for item in list_ok:
        # Clean item: remove prefix (a, b, c, etc.) and extra spaces
        cleaned_item = re.sub(r'^[a-z]\s+', '', item.strip(), flags=re.IGNORECASE)
        cleaned_item = re.sub(r'\s+', ' ', cleaned_item).strip()

        expected_file = filename_mapping.get(cleaned_item)
        if expected_file is None:
            result.append({"item": cleaned_item, "exists": False, "note": "No mapping defined"})
            continue
        full_path = os.path.join(directory, expected_file)
        found = os.path.isfile(full_path)
        result.append({"item": cleaned_item, "exists": found})
    return result

def get_waspang_reference_dates(temp_dir: Path) -> Tuple[Optional[str], Optional[str]]:
    """
    Extract reference dates from Waspang document.
    
    Returns:
        Tuple of (surat_pesanan_date, tanggal_tanda_tangan) in dd-mm-yyyy format
        Returns (None, None) if files not found or dates cannot be extracted
    """
    try:
        # Look for Waspang document
        base_name = "Laporan Pekerjaan Selesai 100"
        txt_path = temp_dir / f"{base_name}.txt"
        
        if not txt_path.exists():
            # Try to find any file that starts with the base name
            txt_files = list(temp_dir.glob(f"{base_name}*.txt"))
            if not txt_files:
                print(f"No Waspang document found in {temp_dir}")
                return None, None
            txt_path = txt_files[0]
        
        print(f"Reading Waspang document: {txt_path}")
        
        with open(txt_path, "r", encoding="utf-8") as f:
            text = f.read()
        
        print(f"Document length: {len(text)} characters")
        
        # Extract surat pesanan date using regex
        # Looking for pattern like "Tanggal 17 Juli 2024" after surat pesanan
        surat_pesanan_pattern = r'Surat Pesanan.*?Tanggal\s+(\d{1,2})\s+(\w+)\s+(\d{4})'
        surat_match = re.search(surat_pesanan_pattern, text, re.IGNORECASE | re.DOTALL)
        
        surat_pesanan_date = None
        if surat_match:
            day, month_name, year = surat_match.groups()
            print(f"Found surat pesanan date: {day} {month_name} {year}")
            surat_pesanan_date = convert_indonesian_date_to_ddmmyyyy(day, month_name, year)
        else:
            print("Surat pesanan date pattern not found")
        
        # Extract tanggal tanda tangan using multiple regex patterns
        # Try different date formats that might appear in the document
        
        # Pattern 1: dd-mm-yyyy or dd/mm/yyyy
        tanda_tangan_pattern1 = r'(\d{1,2})[/-](\d{1,2})[/-](\d{4})'
        matches1 = re.findall(tanda_tangan_pattern1, text)
        
        # Pattern 2: dd Month yyyy format
        tanda_tangan_pattern2 = r'(\d{1,2})\s+(januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)\s+(\d{4})'
        matches2 = re.findall(tanda_tangan_pattern2, text, re.IGNORECASE)
        
        # Pattern 3: Look for dates after specific keywords
        signature_keywords = ['tanda tangan', 'ttd', 'ditandatangani', 'palembang,', 'jakarta,']
        date_after_keyword = None
        
        for keyword in signature_keywords:
            pattern = rf'{keyword}[^0-9]*(\d{{1,2}})[/-](\d{{1,2}})[/-](\d{{4}})'
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                day, month, year = match.groups()
                date_after_keyword = f"{day.zfill(2)}-{month.zfill(2)}-{year}"
                print(f"Found date after keyword '{keyword}': {date_after_keyword}")
                break
        
        tanggal_tanda_tangan = None
        
        # Prioritize date found after signature keywords
        if date_after_keyword:
            tanggal_tanda_tangan = date_after_keyword
        elif matches2:
            # Convert Indonesian date to dd-mm-yyyy
            day, month_name, year = matches2[-1]  # Take last match
            tanggal_tanda_tangan = convert_indonesian_date_to_ddmmyyyy(day, month_name, year)
            print(f"Indonesian format date found: {day} {month_name} {year} -> {tanggal_tanda_tangan}")
        elif matches1:
            # Take the last date found (usually the signature date)
            day, month, year = matches1[-1]
            tanggal_tanda_tangan = f"{day.zfill(2)}-{month.zfill(2)}-{year}"
            print(f"Numeric date found: {tanggal_tanda_tangan}")
        else:
            print("No signature date patterns found")
        
        print(f"All dd-mm-yyyy matches found: {matches1}")
        print(f"All Indonesian format matches found: {matches2}")
        
        print(f"Final result: surat_pesanan_date={surat_pesanan_date}, tanggal_tanda_tangan={tanggal_tanda_tangan}")
        return surat_pesanan_date, tanggal_tanda_tangan
        
    except Exception as e:
        print(f"Error extracting reference dates: {e}")
        return None, None

def convert_indonesian_date_to_ddmmyyyy(day: str, month_name: str, year: str) -> str:
    """Convert Indonesian month name to dd-mm-yyyy format"""
    month_mapping = {
        'januari': '01', 'februari': '02', 'maret': '03', 'april': '04',
        'mei': '05', 'juni': '06', 'juli': '07', 'agustus': '08',
        'september': '09', 'oktober': '10', 'november': '11', 'desember': '12'
    }
    
    month_num = month_mapping.get(month_name.lower())
    if month_num:
        return f"{day.zfill(2)}-{month_num}-{year}"
    return None
    

def validate_signature_date_range(
    signature_date: str, 
    start_date: str, 
    end_date: str
) -> bool:
    """
    Validate if signature date is within the valid range.
    
    Args:
        signature_date: Date in dd-mm-yyyy format
        start_date: Start of valid range in dd-mm-yyyy format  
        end_date: End of valid range in dd-mm-yyyy format
    
    Returns:
        bool: True if signature date is within range, False otherwise
    """
    try:
        if not all([signature_date, start_date, end_date]):
            return False
        
        # Convert to datetime objects for comparison
        sig_date = datetime.strptime(signature_date, "%d-%m-%Y")
        start_dt = datetime.strptime(start_date, "%d-%m-%Y") 
        end_dt = datetime.strptime(end_date, "%d-%m-%Y")
        
        return start_dt <= sig_date <= end_dt
        
    except (ValueError, TypeError) as e:
        print(f"Date validation error: {e}")
        return False

def load_excel_reference(temp_dir: Path) -> Optional[Dict[str, str]]:
    """
    Load Excel reference data from JSON file in temp directory.
    
    Args:
        temp_dir: Path to temporary directory containing excel_reference.json
    
    Returns:
        Dictionary with reference data or None if file not found
    """
    try:
        json_path = temp_dir / "excel_reference.json"
        
        if not json_path.exists():
            print(f"Excel reference file not found: {json_path}")
            return None
        
        with open(json_path, "r", encoding="utf-8") as f:
            reference_data = json.load(f)
        
        print(f"Loaded Excel reference with {len(reference_data)} fields")
        return reference_data
        
    except Exception as e:
        print(f"Error loading Excel reference: {e}")
        return None


def normalize_text(text: str) -> str:
    """Normalize text for comparison: lowercase, remove extra spaces, remove punctuation"""
    import re
    if not text:
        return ""
    
    # Convert to lowercase
    text = text.lower()
    
    # Remove common punctuation (keep alphanumeric, space, and dash)
    text = re.sub(r'[^\w\s\-/]', '', text)
    
    # Replace multiple spaces with single space
    text = re.sub(r'\s+', ' ', text)
    
    # Strip leading/trailing spaces
    text = text.strip()
    
    return text


def validate_document_header(
    document_header: Dict[str, Any],
    temp_dir: Path,
    required_fields: list = None
) -> Dict[str, Any]:
    if required_fields is None:
        required_fields = ["PROYEK", "KONTRAK", "SURAT_PESANAN", "WITEL", "LOKASI", "PELAKSANA"]

    excel_reference = load_excel_reference(temp_dir)

    result = {
        "excel_reference_found": excel_reference is not None,
        "header_validation": {}
    }

    if excel_reference is None:
        result["error"] = "Excel reference file not found"
        return result

    all_valid = True

    for field in required_fields:
        expected_value = excel_reference.get(field)
        found_value = document_header.get(field)

        if found_value is None or expected_value is None:
            result["header_validation"][field] = {
                "valid": False,
                "expected": expected_value,
                "found": found_value
            }
            all_valid = False
            continue

        expected_normalized = normalize_text(str(expected_value))
        found_normalized = normalize_text(str(found_value))
        is_valid = expected_normalized == found_normalized

        if is_valid:
            result["header_validation"][field] = True
        else:
            result["header_validation"][field] = {
                "valid": False,
                "expected": str(expected_value).strip(),
                "found": str(found_value).strip()
            }
            all_valid = False

    result["header_valid"] = all_valid
    return result
