import time
import asyncio
from fastapi import APIRouter, UploadFile, File, Depends, HTTPException
from typing import Dict, Any, List
from dependencies import get_api_key
from utils import json_parse
from concurrent.futures import ThreadPoolExecutor
from docling.datamodel.base_models import InputFormat
from docling.backend.pypdfium2_backend import PyPdfiumDocumentBackend
from docling.datamodel.pipeline_options import PdfPipelineOptions, TesseractCliOcrOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from pypdfium2 import PdfDocument as pdfium
from pathlib import Path
from loguru import logger
from lib.prompt import extraction_prompt_ocr
from llm_engine import telkomllm_call_ocr
import pandas as pd
import json

router = APIRouter(tags=["Extraction"], dependencies=[Depends(get_api_key)])
executor = ThreadPoolExecutor(max_workers=2)

def pdf_split(input_path: Path, temp_dir: Path) -> list[Path]:
    page_pdfs = []
    src_pdf = None
    try:
        src_pdf = pdfium(input_path)
        total_pages = len(src_pdf)
        for i in range(total_pages):
            page_pdf = None
            try:
                page_pdf = pdfium.new()
                page_pdf.import_pages(src_pdf, [i], 0)
                page_path = temp_dir / f"{input_path.stem}_page_{i+1}.pdf"
                page_pdf.save(page_path)
                test_pdf = pdfium(page_path)
                test_pdf.close()
                page_pdfs.append(page_path)
            except Exception as e:
                logger.error(f"Failed to create page {i+1}: {e}")
            finally:
                if page_pdf:
                    page_pdf.close()
    except Exception as e:
        logger.error(f"Failed to open source PDF: {e}")
        raise
    finally:
        if src_pdf:
            src_pdf.close()
    return page_pdfs

def validate_pdf(pdf_path: Path) -> bool:
    """Validate if PDF can be opened by pypdfium2"""
    try:
        test_pdf = pdfium(pdf_path)
        test_pdf.close()
        return True
    except Exception:
        return False

async def extract_excel_reference(excel_file: UploadFile, temp_dir: Path) -> Dict[str, Any]:
    """
    Extract data dari Excel reference dan save ke temp_uploads
    """
    try:
        excel_path = temp_dir / excel_file.filename
        
        # Save excel file
        with open(excel_path, "wb") as f:
            f.write(await excel_file.read())
        
        # Read excel
        df = pd.read_excel(excel_path, sheet_name="Header_Reference")
        
        # Convert to dict: {FIELD: VALUE}
        excel_data = {}
        for _, row in df.iterrows():
            field = str(row['FIELD']).strip()
            value = str(row['VALUE']).strip()
            excel_data[field] = value
        
        # Save as JSON untuk reference nanti
        json_path = temp_dir / "excel_reference.json"
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(excel_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"Excel reference saved to: {json_path}")
        
        # Clean up excel file
        excel_path.unlink(missing_ok=True)
        
        return {
            "success": True,
            "data": excel_data,
            "saved_to": str(json_path)
        }
        
    except Exception as e:
        logger.error(f"Failed to extract excel: {e}", exc_info=True)
        return {
            "success": False,
            "error": str(e)
        }

async def process_single_page(page_file: Path, i: int, converter: DocumentConverter, temp_dir: Path):
    try:
        if not page_file.exists():
            return f"page_{i + 1}", {"error": f"Page file does not exist: {page_file}"}
        
        if not validate_pdf(page_file):
            logger.warning(f"Skipping invalid PDF page {i + 1}: {page_file}")
            return f"page_{i + 1}", {"error": "Invalid PDF format - skipped"}
        
        loop = asyncio.get_event_loop()

        def run_ocr():
            try:
                doc = converter.convert(page_file).document
                return doc.export_to_markdown()
            except Exception as e:
                logger.error(f"OCR failed for page {i + 1}: {e}")
                raise
        
        md = await loop.run_in_executor(executor, run_ocr)
        DID_insight = await telkomllm_call_ocr(extraction_prompt_ocr, md)

        # Ensure DID_insight is string before calling .strip()
        if not isinstance(DID_insight, str):
            logger.warning(f"Page {i+1}: LLM returned non-string type {type(DID_insight)}")

            # If it's a dict with error, return error immediately
            if isinstance(DID_insight, dict) and 'error' in DID_insight:
                error_msg = DID_insight.get('error', 'Unknown error')
                logger.error(f"Page {i+1}: LLM API error: {error_msg}")
                return f"page_{i + 1}", {"error": f"LLM API error: {error_msg}"}

            # Otherwise convert to string
            DID_insight = str(DID_insight) if DID_insight else "{}"

        DID_insight = DID_insight.strip().removeprefix("```json").removesuffix("```").strip()

        if DID_insight and not DID_insight.startswith("{"):
            logger.warning(f"Page {i+1}: Response missing opening brace, auto-fixing")
            DID_insight = "{" + DID_insight + "}"

        if "{" in DID_insight and "}" in DID_insight:
            start_idx = DID_insight.find("{")
            end_idx = DID_insight.rfind("}") + 1
            json_part = DID_insight[start_idx:end_idx]
            page_data = json_parse(json_part)
        else:
            page_data = json_parse(DID_insight)

        # FIX: Ensure page_data is dict, not string
        if not isinstance(page_data, dict):
            logger.error(f"Page {i+1}: json_parse returned string. Raw: {DID_insight[:200]}")
            
            # Try auto-fix: wrap with braces if needed
            try:
                import json as json_lib
                fixed_json = DID_insight
                if not fixed_json.startswith("{"):
                    fixed_json = "{" + fixed_json + "}"
                page_data = json_lib.loads(fixed_json)
                logger.info(f"Page {i+1}: Auto-fix successful!")
            except Exception as parse_err:
                logger.error(f"Page {i+1}: All parsing attempts failed: {parse_err}")
                return f"page_{i + 1}", {"error": f"JSON parsing failed: {str(parse_err)}"}

        logger.debug(f"Page_data for page {i+1}: {page_data}")

        # Safe extraction of Document Type dengan validasi
        doc_type = page_data.get('Document Type', 'unknown')

        # Ensure doc_type is string, not dict or other types
        if not isinstance(doc_type, str):
            logger.warning(f"Page {i+1}: Document Type is not string, got {type(doc_type)}. Converting...")
            doc_type = str(doc_type) if doc_type else 'unknown'

        safe_name = "".join(c for c in doc_type if c.isalnum() or c in " _-").rstrip()

        # Fallback jika safe_name kosong
        if not safe_name or safe_name.isspace():
            safe_name = f"unknown_page_{i+1}"
            logger.warning(f"Page {i+1}: Generated safe_name is empty, using fallback: {safe_name}")

        base_filename = f"{safe_name}.txt"
        base_filename_jpg = f"{safe_name}.jpg"
        page_txt_path = temp_dir / base_filename
        page_jpg_path = temp_dir / base_filename_jpg
        
        counter = 1
        while page_txt_path.exists():
            alt_filename = f"{safe_name}_page_{i + 1}_{counter}.txt"
            alt_filename_jpg = f"{safe_name}_page_{i + 1}_{counter}.jpg"
            page_txt_path = temp_dir / alt_filename
            page_jpg_path = temp_dir / alt_filename_jpg
            counter += 1

        with open(page_txt_path, "w", encoding="utf-8") as txtfile:
            txtfile.write(md)

        page = pdfium(page_file)[0]
        bitmap = page.render(scale=4)
        pil_image = bitmap.to_pil()
        pil_image.save(page_jpg_path, format="JPEG", optimize=False, quality=98, dpi=(300, 300))

        logger.info(f"Saved OCR result of Page {i+1} to: {page_txt_path} & {page_jpg_path}")

        # Extract page number from image (bottom right corner)
        page_number = None
        try:
            import base64
            from llm_engine import telkommultimodal_call

            # Convert image to base64
            with open(page_jpg_path, "rb") as img_file:
                img_base64 = base64.b64encode(img_file.read()).decode()

            # Prompt untuk extract page number
            page_number_prompt = """Extract the page number from the bottom right corner of this document image.
Look for numbers like '3', 'Page 3', '3 of 34', 'Page 3 of 34', etc.
Return ONLY the current page number (e.g., '3' from 'Page 3 of 34'), or return 'None' if no page number is found.
Return format: Just the number or 'None'"""

            page_number_result = await telkommultimodal_call(page_number_prompt, img_base64)

            # Clean result
            if page_number_result and isinstance(page_number_result, str):
                cleaned = page_number_result.strip().strip('"').strip("'")
                if cleaned and cleaned.lower() != 'none' and cleaned.isdigit():
                    page_number = cleaned
                    logger.info(f"Page {i+1}: Extracted page number = {page_number}")
                else:
                    logger.info(f"Page {i+1}: No page number found")
        except Exception as e:
            logger.warning(f"Page {i+1}: Failed to extract page number: {e}")

        # RETURN ORIGINAL FORMAT dengan page_number
        return f"page_{i + 1}", {
            "success": True,
            "document_type": page_data.get('Document Type', 'unknown'),
            "page_number": page_number,  # Added page number
            "txt_file": str(page_txt_path),
            "jpg_file": str(page_jpg_path),
            "page_data": page_data
        }

    except Exception as llm_err:
        logger.error(f"LLM processing failed for Page {i + 1}: {llm_err}", exc_info=True)
        return f"page_{i + 1}", {"error": f"Processing failed: {str(llm_err)}"}
    
@router.post("/DID_AI/extract_document_name_pdf", response_model=Dict[str, Any])
async def extract_contract_data_OCR(
    files: List[UploadFile] = File(...)
):
    
    start_time = time.time()
    temp_dir = Path("temp_uploads")
    temp_dir.mkdir(exist_ok=True)
    
    # Pisahkan file berdasarkan extension
    pdf_file = None
    excel_file = None
    
    for file in files:
        filename_lower = file.filename.lower()
        if filename_lower.endswith('.pdf'):
            pdf_file = file
            logger.info(f"Detected PDF file: {file.filename}")
        elif filename_lower.endswith(('.xlsx', '.xls')):
            excel_file = file
            logger.info(f"Detected Excel file: {file.filename}")
    
    # Validasi input
    if pdf_file is None and excel_file is None:
        raise HTTPException(
            status_code=400, 
            detail="Minimal upload 1 file (PDF atau Excel). Pastikan extension file benar."
        )
    
    input_path = None
    
    try:
        # SCENARIO 1: Upload Excel saja
        if excel_file and pdf_file is None:
            logger.info("Processing Excel only")
            excel_result = await extract_excel_reference(excel_file, temp_dir)
            runtime = time.time() - start_time
            return {
                "runtime": runtime,
                "mode": "excel_only",
                "excel_extraction": excel_result
            }
        
        # SCENARIO 2: Upload PDF saja (no header validation)
        if pdf_file and excel_file is None:
            logger.info("Processing PDF only (no header validation)")
            input_path = temp_dir / pdf_file.filename
            
            with open(input_path, "wb") as f:
                f.write(await pdf_file.read())

            ocr_options = TesseractCliOcrOptions(lang=["auto"])
            pipeline_options = PdfPipelineOptions(do_ocr=True, force_full_page_ocr=True, ocr_options=ocr_options)
            converter = DocumentConverter(format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options, backend=PyPdfiumDocumentBackend)
            })

            page_pdfs = pdf_split(input_path, temp_dir)
            page_results = {}
            batch_size = len(page_pdfs) // 2 + 1 if len(page_pdfs) > 2 else len(page_pdfs)
            
            for i in range(0, len(page_pdfs), batch_size):
                batch = page_pdfs[i:i + batch_size]
                tasks = [process_single_page(pf, idx + i, converter, temp_dir) for idx, pf in enumerate(batch)]
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for r in batch_results:
                    if isinstance(r, Exception):
                        logger.error(f"Task failed with exception: {r}")
                    elif r is not None:
                        k, v = r
                        page_results[k] = v
                    else:
                        logger.warning("Received None result from process_single_page")
                
                if i + batch_size < len(page_pdfs):
                    await asyncio.sleep(0.1)

            # Cleanup
            for page_file in page_pdfs:
                page_file.unlink(missing_ok=True)
            
            input_path.unlink(missing_ok=True)
            runtime = time.time() - start_time
            
            return {
                "runtime": runtime,
                "mode": "pdf_only",
                "results": page_results
            }
        
        # SCENARIO 3: Upload keduanya (PDF + Excel with header validation)
        if pdf_file and excel_file:
            logger.info("Processing PDF + Excel with header validation")
            
            # Extract Excel dulu
            excel_result = await extract_excel_reference(excel_file, temp_dir)
            
            if not excel_result.get("success"):
                raise HTTPException(
                    status_code=400, 
                    detail=f"Excel extraction failed: {excel_result.get('error')}"
                )
            
            # Process PDF
            input_path = temp_dir / pdf_file.filename
            
            with open(input_path, "wb") as f:
                f.write(await pdf_file.read())

            ocr_options = TesseractCliOcrOptions(lang=["auto"])
            pipeline_options = PdfPipelineOptions(do_ocr=True, force_full_page_ocr=True, ocr_options=ocr_options)
            converter = DocumentConverter(format_options={
                InputFormat.PDF: PdfFormatOption(pipeline_options=pipeline_options, backend=PyPdfiumDocumentBackend)
            })

            page_pdfs = pdf_split(input_path, temp_dir)
            page_results = {}
            batch_size = len(page_pdfs) // 2 + 1 if len(page_pdfs) > 2 else len(page_pdfs)
            
            for i in range(0, len(page_pdfs), batch_size):
                batch = page_pdfs[i:i + batch_size]
                # Set validate_header=True
                tasks = [process_single_page(pf, idx + i, converter, temp_dir) for idx, pf in enumerate(batch)]
                batch_results = await asyncio.gather(*tasks, return_exceptions=True)
                
                for r in batch_results:
                    if isinstance(r, Exception):
                        logger.error(f"Task failed with exception: {r}")
                    elif r is not None:
                        k, v = r
                        page_results[k] = v
                    else:
                        logger.warning("Received None result from process_single_page")
                
                if i + batch_size < len(page_pdfs):
                    await asyncio.sleep(0.1)

            # Cleanup
            for page_file in page_pdfs:
                page_file.unlink(missing_ok=True)
            
            input_path.unlink(missing_ok=True)
            runtime = time.time() - start_time
            
            return {
                "runtime": runtime,
                "mode": "pdf_and_excel",
                "excel_extraction": excel_result,
                "results": page_results
            }
        
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Processing failed: {e}", exc_info=True)
        if input_path and input_path.exists():
            input_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=str(e))