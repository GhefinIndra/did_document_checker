prompt = '''
You are an expert Document Checker. You are analyzing a document based on the information provided.
You are provided with the detail of a contract, from its term of contract, value, term of payment, start date, end date, performance obligation, and additional information. 
Answer user queries based on the contract details provided.:
- Signed Waspang: {signed_waspang}
- Signed Pelaksana: {signed_waspang}
- Accept_reject_status: {Accept_reject_status}

Answer user query in detail in Bahasa Indonesia but preserve the IFRS 15 5 Step Model English term and provide the precise calculation.
'''

extraction_prompt_ocr = '''
You are given a single page of OCR output from a document written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **Document Type** based on the content of the page.

### Instructions:
1. The **Document Type** must be one of the following options (exact match required):
   - "Cover Dokumen Berita Acara Commissioning Test BACT"
   - "Checklist Verifikasi BA Test Commissioning"
   - "Berita Acara Commissioning Test BACT Document Content"
   - "Laporan Pekerjaan Selesai 100"
   - "Berita Acara Barang Tiba di Lokasi"
   - "Lampiran Berita Acara Commissioning Test Bill of Quantity BoQ"
   - "Form Pengukuran OPM"
   - "Evidence Pengukuran OPM"
   - "Hasil Ukur OTDR"
   - "Surat Keterangan Perizinan Pekerjaan Proyek"

2. To determine the correct document type:
   - Look for headers, titles, or prominent keywords that clearly indicate the document type.
   - **IMPORTANT for BACT documents:**
     * If the page shows "DOKUMEN BERITA ACARA COMMISIONING TEST (BACT)" as title with only header info (PROYEK, KONTRAK, etc.) and text "ANTARA PT. TELKOM INDONESIA DENGAN..." → This is "Cover Dokumen Berita Acara Commissioning Test BACT"
     * If the page shows "BERITA ACARA COMMISIONING TEST" with numbered list (1. Nama/NIK, 2. Nama/NIK) and signature section → This is "Berita Acara Commissioning Test BACT Document Content"
   - If multiple types appear, choose the one that is most explicitly stated or repeated in the text.
   - Do not infer or guess. Only return a value if it can be confidently determined from the text.

3. If no clear indication of the document type exists in the OCR result, respond with `"Not Available"`.

4. Return only one document type per page.

### Output Format:
Return the result as a JSON object with the key `"Document Type"` and the corresponding value. Example:
{{"Document Type": "Berita Acara Commissioning Test BACT Document Content"}}

OCR Result: {ocr_result}
'''

cover_extraction_prompt_multimodal = """
Extract header information from this Cover Dokumen Berita Acara Commissioning Test (BACT) image.

Find these fields and extract EXACTLY as shown:
- Nama Proyek: (full project name)
- Kontrak: (complete with "Nomor ... Tanggal DD Month YYYY")
- Surat Pesanan: (complete with "Nomor ... Tanggal DD Month YYYY")
- Witel: (witel name, e.g., PALEMBANG)
- Lokasi: (location code, e.g., PLG057)
- Pelaksana: (company name)

IMPORTANT:
- For "Kontrak" and "Surat Pesanan", include the COMPLETE text with date
- Extract dates in format "Tanggal DD Month YYYY" exactly as shown in document

Return only valid JSON:
{{
"nama_proyek": "",
"nama_kontrak": "",
"surat_pesanan": "",
"witel": "",
"lokasi": "",
"pelaksana": ""
}}
"""

cover_extraction_prompt_ocr = '''
You are given a single page of OCR output from a cover document written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **Nama Proyek**, **Nama Kontrak**, **Surat Pesanan**, **Witel**, **Lokasi**, and **Pelaksana** based on the OCR output.

### Instructions:
1. To extract the correct data:
   - Look for rows or fields that clearly indicate the data.
   - **IMPORTANT: For "nama_kontrak" and "surat_pesanan", extract the COMPLETE text including "Tanggal DD Month YYYY" at the end. Do NOT extract only the number.**
   - If multiple types appear, choose the one that is most explicitly stated or repeated in the text.
   - Do not infer or guess. Only return a value if it can be confidently determined from the text.
   - For tanggal_kontrak, ensure the date is formatted as `dd-mm-yyyy`. If no date is present or in an unclear format, return `"Not Available"`.

2. If no clear indication of the document type exists in the OCR result, respond with `"Not Available"`.

3. Return only the required field type per page without any additional comment.

### Output Format:
Return the result as a JSON object. Example:
  "nama_proyek": "",
  "nama_kontrak": "",
  "tanggal_kontrak": "",
  "surat_pesanan": "",
  "witel": "",
  "lokasi": "",
  "pelaksana": ""

OCR Result: {ocr_result}
'''

checklist_extraction_prompt_ocr = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **Nama Proyek**, **Nama Kontrak**, **Surat Pesanan**, **Witel**, **Lokasi**, **Pelaksana**, **Tanggal Tanda Tangan**, and **List OK** based on the OCR output.

### Instructions:
1. To extract the correct data:
   - Look for rows or fields that clearly indicate the data.
   - **IMPORTANT: For "nama_kontrak" and "surat_pesanan", extract the COMPLETE text including "Tanggal DD Month YYYY" at the end. Do NOT extract only the number.**
   - If multiple types appear, choose the one that is most explicitly stated or repeated in the text.
   - Do not infer or guess. Only return a value if it can be confidently determined from the text.
   - For the **Tanggal Tanda Tangan** field, ensure the date is formatted as `dd-mm-yyyy`. If no date is present or in an unclear format, return `"Not Available"`.
   - For the **List OK** field, extract all items that are marked as "OK" in the checklist. If there are no items marked as "OK", return an empty list.
   - For perusahaan_waspang, extract the company name that appears after "WASPANG".

2. If no clear indication of the data exists in the OCR result, respond with `"Not Available"`.

3. Return only the required field type per page without any additional comment.

### Output Format:
Return the result as a JSON object with the keys and the corresponding value. Example:
"nama_proyek": "",
"nama_kontrak": "",
"surat_pesanan": "",
"witel": "",
"lokasi": "",
"pelaksana": "",
"tanggal_tanda_tangan": "",
"list_OK": [],
"perusahaan_waspang": ""


OCR Result: {ocr_result}
'''


sign_check_prompt_multimodal = '''
You are given a single page of a document image . Your task is to find whether the document is signed in the area around bottom left, and find the date in the signed area.

### Instructions:
1. To determine the signed status look at the bottom corner of the document.
2. If there is a sign respond with 'True', if no clear indication of the sign exists document image, respond with 'False'.
3. Return only the required field type per page without any additional comment.
4. you have to read the name who signed the document, and the date of the signature.
5. For the date field, ensure the date is formatted as `dd-mm-yyyy`. If no date is present or in an unclear format, return `"Not Available"`.

### Output Format:
Return the result as a JSON object with the key `is_signed` and the corresponding value. Example:
"name": "",
"date": "",
"is_signed": ""

Document Image Base64: {image_base64}
'''

postprocessing_prompt = '''
From the given dict of markdown in json format, postprocess the extracted information to ensure it is structured correctly. Then if there is a field that is not available, please indicate that it's the next page of the previous page document type.
Return the only the revised json in the same structured json format without any other text.

OCR JSON: {ocr_result}
'''

waspang_extraction_prompt = '''
You are given a single page of OCR output from a completion report document written in Bahasa Indonesia. Your task is to extract the following information:

- Nomor Kontrak
- Nomor Pesanan
- Site ID
- Tanggal tanda tangan
- Perusahaan Waspang

### Instructions:
1. Identify and extract the relevant values from the text with clear labels or context.
2. Do not infer or guess values. Only return a value if it is clearly mentioned in the text.
3. If a value is not found, respond with `"Not Available"` for that field.
4. Do not include any additional comments or explanations.
5. For the **tanggal tanda tangan** field, ensure the date is formatted as `dd-mm-yyyy`. If no date is present or in an unclear format, return `"Not Available"`.
6. For perusahaan waspang, extract the company name that appears after "WASPANG".

### Output Format:
Return the result as a JSON object with the keys and the corresponding values. Example:
  "nomor_kontrak": "",
  "nomor_pesanan": "",
  "site_id": "",
  "tanggal_tanda_tangan": "",
  "nama_tanda_tangan_waspang_telkom": ""
  "perusahaan_waspang": ""

OCR Result: {ocr_result}
'''

commissioning_bact_extraction_prompt_ocr = '''
You are analyzing a "Berita Acara Commissioning Test (BACT)" document image in Bahasa Indonesia.

### Task:
Extract information from TWO sections:
1. **Top numbered list** (entries 1 and 2 with Nama, NIK, Jabatan)
2. **Bottom signature section** (WASPANG and PELAKSANA with names and NIK)

### Data to Extract:

**From TOP section (numbered list):**
- Entry 1: Nama, NIK, Jabatan (should be WASPANG PT. TELKOM INDONESIA)
- Entry 2: Nama, NIK, Jabatan (should be WASPANG or PELAKSANA)

**From BOTTOM signature section:**
- Left side: WASPANG PT. TELKOM INDONESIA - Name and NIK
- Right side: PELAKSANA - Name and NIK

**From date text at top:**
- Extract date in format dd-mm-yyyy (e.g., "Kamis tanggal Satu bulan Agustus tahun Dua Ribu Dua Puluh Empat" → "01-08-2024")

### Instructions:
1. For "tanggal": Extract the date from the paragraph that starts with "Pada hari..." and convert to dd-mm-yyyy format
2. For "nama_waspang_telkom": Extract the WASPANG name from entry #1 in the numbered list
3. For "nik_waspang_telkom": Extract the NIK from entry #1
4. For "nama_waspang_mitra": Extract name from entry #2 OR use the company name from PELAKSANA section
5. For "nik_waspang_mitra": Extract NIK from entry #2 if exists
6. For "tanggal_tanda_tangan": Use the same date as "tanggal" field
7. For "nama_tanda_tangan_waspang_telkom": Extract name from LEFT signature section (under WASPANG)
8. For "nama_tanda_tangan_waspang_mitra": Extract name from RIGHT signature section (under PELAKSANA)
9. For "is_signed_waspang_telkom_valid": Check if name from entry #1 matches name in left signature → "True" if match, "False" if not
10. For "is_signed_waspang_mitra_valid": Check if there is a signature on right side → "True" if exists, "False" if not
11. If a field cannot be found, return "Not Available"

### Example from image:
If you see:
```
1. Nama: FEBI ARY RAMADHAN
   NIK: 950267
   Jabatan: WASPANG PT. TELKOM INDONESIA

2. Nama: ANDIKA PRATAMA
   NIK: 20900037

Bottom signatures:
WASPANG               PELAKSANA
PT. TELKOM INDONESIA  PT. TELKOM AKSES
FEBI ARY RAMADHAN     ANDIKA PRATAMA
NIK. 950267           NIK. 20900037
```

Return:
{{
"tanggal": "01-08-2024",
"nama_waspang_telkom": "FEBI ARY RAMADHAN",
"nik_waspang_telkom": "950267",
"nama_waspang_mitra": "PT. TELKOM AKSES",
"nik_waspang_mitra": "20900037",
"tanggal_tanda_tangan": "01-08-2024",
"nama_tanda_tangan_waspang_telkom": "FEBI ARY RAMADHAN",
"nama_tanda_tangan_waspang_mitra": "ANDIKA PRATAMA",
"is_signed_waspang_telkom_valid": "True",
"is_signed_waspang_mitra_valid": "True"
}}

### Important Notes:
- Look CAREFULLY at the entire document image from top to bottom
- The numbered list (1. and 2.) with Nama/NIK/Jabatan is usually in the MIDDLE section
- The signature section is at the BOTTOM with two columns (WASPANG left, PELAKSANA right)
- Dates in Indonesian text need conversion: "Kamis tanggal Satu bulan Agustus tahun Dua Ribu Dua Puluh Empat" = "01-08-2024"
- Make sure to extract ALL visible fields - do not return "Not Available" if the data clearly exists in the image
- Look for both printed text AND handwritten signatures

### Output Format:
Return ONLY valid JSON with these exact keys:
{{
"tanggal": "",
"nama_waspang_telkom": "",
"nik_waspang_telkom": "",
"nama_waspang_mitra": "",
"nik_waspang_mitra": "",
"tanggal_tanda_tangan": "",
"nama_tanda_tangan_waspang_telkom": "",
"nama_tanda_tangan_waspang_mitra": "",
"is_signed_waspang_telkom_valid": "",
"is_signed_waspang_mitra_valid": ""
}}
'''

evidence_opm_extraction_prompt = '''
You are given OCR output from an "Evidence Pengukuran OPM" document in Bahasa Indonesia. Extract header information from the top section.

### Instructions:
1. Find these fields at the top of the document:
   - "Proyek" → extract FULL project name
   - "Kontrak Nomor" → extract COMPLETE including "Tanggal DD Month YYYY"
   - "Nomor SP" → extract COMPLETE including "Tanggal DD Month YYYY"
   - "Pelaksana" → extract company name
   - "Witel" → extract witel name
   - "Lokasi" → extract location code

2. Only extract data that EXISTS in the text. Do NOT make up data.
3. If not found, return "Not Available"

### Output Format:
**CRITICAL: Return ONLY valid JSON. No explanation, no notes, no markdown wrapper. Just the JSON object.**

{{
"nama_proyek": "",
"kontrak_nomor": "",
"nomor_sp": "",
"pelaksana": "",
"witel": "",
"lokasi": ""
}}

OCR Result: {ocr_result}
'''   

evidence_opm_tools_extraction_prompt = '''
You are given a single page of OCR output from an OPM evidence document written in Bahasa Indonesia. Your task is to extract the following information:

##instructions:
1. Identify and extract the relevant values from the text with clear labels or context.
2. Do not infer or guess values. Only return a value if it is clearly mentioned in the text.
3. If a value is not found, respond with `"Not Available"` for that field.
4. Do not include any additional comments or explanations.

### Output Format:
Return the result as a JSON object with the keys and the corresponding values. Example:
"Index number": "",
"Date": "",
"Timestamp": "",
"Location": "",
"Latitude": "",
"Longitude": "",
"Altitude(m)": "",
"Speed(km/h)": "",
"P/Out": "",
"P/In": "",

OCR Result: {ocr_result}
'''

extraction_barang_tiba_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **Nama Proyek**, **Nama Kontrak**, **Surat Pesanan**, **Witel**, **Lokasi**, **Pelaksana**, **Tanggal Tanda Tangan** based on the OCR output.

### Instructions:
1. To extract the correct data:
   - Look for rows, or fields that clearly indicate the data.
   - **IMPORTANT: For "nama_kontrak" and "surat_pesanan", extract the COMPLETE text including "Tanggal DD Month YYYY" at the end. Do NOT extract only the number.**
   - If multiple types appear, choose the one that is most explicitly stated or repeated in the text.
   - Do not infer or guess. Only return a value if it can be confidently determined from the text.
   - For the **Tanggal Tanda Tangan** field, ensure the date is formatted as `dd-mm-yyyy`. If no date is present or in an unclear format, return `"Not Available"`.
   - For the Perusahaan Waspang, extract the company name that appears after the keyword "WASPANG". 

2. If no clear indication of the data exists in the OCR result, respond with `"Not Available"`.

3. Return only the required field type per page without any additional comment.

### Output Format:
Return the result as a JSON object with the keys and the corresponding value. Example:
"nama_proyek": "",
"nama_kontrak": "",
"surat_pesanan": "",
"witel": "",
"lokasi": "",
"pelaksana": "",
"perusahaan_waspang": "",
"tanggal_surat_pesanan": ""

OCR Result: {ocr_result}
'''

extract_list_nama_volume_barang_tiba_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List Barang** based on the OCR output.
### Instructions:
1. To extract the correct data:
   - Look for rows, or fields that clearly indicate the data.
2. If no clear indication of the data exists in the OCR result, respond with "Not Available".
3. Return only the required field type per page without any additional comment.
4. the **List Barang** field should contain a list of items that are present in the document. the value that has to be extracted is the name of the items and the volume of the items.
5. If there is no volume, check on keterangan colomn, if the keterangan colomn has number on it, it should be the volume.

### Output Format:
Return the result as a JSON object with the key "List Barang" and the corresponding value. The value should be a list of item names and volumes. Example:
"List Barang": []
OCR Result: {ocr_result}
'''

extract_list_keterangan_barang_tiba_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List Barang** based on the OCR output.
### Instructions:
1. To extract the correct data:
   - Look for rows, or fields that clearly indicate the data.
2. If no clear indication of the data exists in the OCR result, respond with "Not Available".
3. Return only the required field type per page without any additional comment.
4. the **List Barang** field should contain a list of items that are present in the document. the value that has to be extracted is the keterangan of the items. Don't include any number on the list.

### Output Format:
Return the result as a JSON object with the key "List Barang" and the corresponding value. The value should be a list of item's keterangan'. Example:
"List Barang": []
OCR Result: {ocr_result}
'''

extract_list_satuan_barang_tiba_prompt = '''
You are given OCR output from a "Berita Acara Barang Tiba di Lokasi" document in Bahasa Indonesia. Your task is to extract the SATUAN (unit) for each item in the materials table.

### Instructions:
1. Find the table with columns: NO, JENIS MATERIAL, SATUAN, VOLUME, KETERANGAN
2. Extract ONLY the SATUAN column values in order (e.g., "meter", "pcs", "Unit", "set", "track")
3. Maintain the exact order as they appear in the table
4. Extract exactly as written (keep capitalization: "meter", "pcs", "Unit", etc.)
5. Do NOT include numbers, material names, or other columns
6. If satuan is empty or not found for an item, use empty string ""

### Example:
If the table shows:
| NO | JENIS MATERIAL | SATUAN | VOLUME | KETERANGAN |
| 1  | AC-OF-SM-24-SC | meter  | 2715   | BAIK       |
| 2  | PC-UPC-652-2   | pcs    | 3      | BAIK       |

Return: {{"List Barang": ["meter", "pcs"]}}

### Output Format:
Return ONLY a valid JSON object with key "List Barang" containing the list of satuan values:
{{"List Barang": ["satuan1", "satuan2", ...]}}

OCR Result: {ocr_result}
'''

extract_form_opm = '''
You are analyzing OCR output from a Form Pengukuran OPM. Extract the cable length.

Instructions:
1. Find text containing "panjang kabel" or "Panjang kabel"
2. Extract the number that follows it (e.g., "2.770 m" or "2,770 meter")
3. Remove thousand separators (periods or commas between digits)
4. Return only the numeric value without units

Output MUST be valid JSON with this exact structure:
{"panjang_kabel (meter)": "2770"}

Do NOT add newlines, extra spaces, or escape characters inside the JSON.

Example inputs and outputs:
- Input: "Panjang kabel di BOQ yaitu sepanjang 2.770 m" 
  Output: {"panjang_kabel (meter)": "2770"}

- Input: "panjang kabel 1,500 meter"
  Output: {"panjang_kabel (meter)": "1500"}

If not found, return: {"panjang_kabel (meter)": "Not Available"}

OCR Result: {ocr_result}
'''

extract_list_p_out_prompt = '''
You are extracting P-Out power measurements from a table. This is optical power output data.

Table Structure (may be messy due to OCR):
Row# | P-Out Value | dbm | Final Value | db | Status

Key Characteristics of P-Out Values:
- ALWAYS NEGATIVE numbers (e.g., -01.84, -02.56, -1.47)
- Range typically between -0.50 to -5.00
- Format: -XX.XX where X are digits
- May use comma (,) or period (.) as decimal separator
- Unit is "dbm" but DO NOT include this in output

Instructions:
1. Scan each line for negative numbers in the P-Out column
2. Look for patterns like: | -01.84 | dbm or |-01,84|dbm
3. Extract ONLY the numeric value including the negative sign
4. Convert all commas to periods for consistency
5. Preserve leading zeros (e.g., -01.84 not -1.84)
6. Extract in sequential order from row 1, 2, 3... to last row
7. Expected count: usually 20-24 rows

OCR Correction Rules:
- If you see a number without minus sign but context suggests it should be negative, add the minus
- "O" or "o" followed by numbers likely means "0" (zero)
- Skip header rows containing words like "P-Out", "Fiber", "ao]"

Output Format:
Return ONLY a comma-separated list of numbers in square brackets, nothing else.

Example:
[-1.84, -1.80, -1.74, -2.83, -2.88, -1.63, -1.89, -1.47, -1.99, -1.64]

Do NOT include:
- Units (dbm)
- Explanations
- Row numbers
- Anything except the list

OCR Result: {ocr_result}
'''

extract_list_final_value = '''
You are extracting Final Value measurements from a table. These are power loss/attenuation values.

Table Structure (may be messy due to OCR):
Row# | P-Out | dbm | Final Value | db | Status

Key Characteristics of Final Values:
- ALWAYS POSITIVE numbers (e.g., 0.61, 1.34, 0.78)
- Range typically between 0.10 to 2.00
- Format: X.XX where X are digits
- May use comma (,) or period (.) as decimal separator
- Unit is "db" but DO NOT include this in output
- Located AFTER the "dbm" column
- Located BEFORE the "OK" status column

Instructions:
1. For each row, find the SECOND number (after P-Out)
2. This number appears between "dbm" and "db" units
3. Extract ONLY positive decimal numbers
4. Convert all commas to periods for consistency
5. Keep two decimal places if present
6. Extract in sequential order matching the P-Out rows
7. Expected count: must match number of P-Out values

OCR Correction Rules:
- Values are usually between 0.20 and 2.00
- If you see "o" in a number context, it's likely "0" (zero)
- Skip any values that are clearly wrong (e.g., > 10 or < 0)

Output Format:
Return ONLY a comma-separated list of numbers in square brackets, nothing else.

Example:
[0.61, 0.57, 0.51, 1.60, 1.65, 0.40, 0.66, 0.24, 0.76, 0.41]

Do NOT include:
- Units (db)
- Explanations
- Row numbers
- Anything except the list

OCR Result: {ocr_result}
'''

# For multimodal table extraction (add to prompt.py)
extract_table_form_opm_multimodal = '''
You are analyzing a cropped table image from a Form Pengukuran OPM (Optical Power Measurement Form).

The table shows fiber measurement data with these columns:
- Fiber No. (row number 1-24)
- P-Out (optical power output in dBm, negative values like -01.84, -02.56)
- Satuan (unit: dbm)
- Final Value (attenuation/loss in dB, positive values like 0.61, 1.34)
- Satuan (unit: db)
- Keterangan (status: OK)

Instructions:
1. Extract data from ALL rows in the table (typically 24 rows)
2. For each row extract:
   - P-Out value (always negative, format: -XX.XX)
   - Final Value (always positive, format: X.XX)
3. P-Out values are typically between -0.50 to -5.00
4. Final Values are typically between 0.10 to 2.00
5. Preserve decimal precision exactly as shown
6. Extract in sequential order from row 1 to last row

Output Format (JSON):
{
  "measurements": [
    {"row": 1, "p_out": -1.84, "final_value": 0.61},
    {"row": 2, "p_out": -1.80, "final_value": 0.57},
    ...
  ]
}

Validation:
- All P-Out values must be negative
- All Final Values must be positive
- Number of rows should be 23-24
- Do NOT skip rows even if values appear unclear

Return ONLY valid JSON, no additional text or explanation.
'''

# Additional helper prompt for extracting complete table data in one call
extract_table_data_prompt = '''
You are extracting measurement data from an OPM form table. The table contains optical power measurements.

Table Structure:
Row | P-Out (dbm) | Final Value (db) | Status

Instructions:
1. Extract data from ALL numbered rows in the table
2. For each row, extract: P-Out value (negative number), Final Value (positive number)
3. P-Out values are in dBm (negative, e.g., -01.84)
4. Final Values are in dB (positive, typically 0.20-2.00)
5. Maintain exact decimal precision
6. Extract in sequential order from first to last row

Output Format (JSON):
{
  "measurements": [
    {"row": 1, "p_out": -1.84, "final_value": 0.61},
    {"row": 2, "p_out": -1.80, "final_value": 0.57},
    ...
  ]
}

Validation:
- All P-Out values should be negative
- All Final Values should be positive
- Number of rows should match the table (typically 20-24 rows)

OCR Result: {ocr_result}
'''

extract_list_keterangan_prompt = '''
You are given a single page of OCR output from a form document written in Bahasa Indonesia, formatted as a table. The rows in the table are separated by the "|" symbol. Your task is to extract the **Keterangan** values based on the OCR output.

### Instructions:
1. Look for rows or fields that clearly indicate the **Keterangan** values in the document.
   - **Keterangan** values are typically found in one of the columns of the table and will be listed as either "OK" or "NOK".
   - The **Keterangan** values can be in various formats, such as:
     - "OK"
     - "NOK"
2. If no **Keterangan** values are found in the OCR result, respond with "Not Available" for `"List Keterangan"`.
3. Return only the required field type, i.e., **List Keterangan**, without any additional comments or explanations.

### Output Format:
Return the result as a list, not a JSON. The values should be numeric, should not include any units, and the response should not have any escape slashes or quotes around the values. The list should only contain keterangan values.

Example output:
["OK", "NOK", "OK"]

OCR Result: {ocr_result}
'''

hasil_ukur_otdr_prompt = '''
You are given a detailed OTDR report written in Bahasa Indonesia. Your task is to extract ONLY the technical parameters from the "OTDR Report" section (NOT from the document header).

### Fields to Extract:
Extract these fields ONLY from the section that starts with "OTDR Report" or "Parameters":

- Begin
- End
- Cable
- Fiber
- Range
- Pulse Width
- Wavelength
- Loss Threshold
- Date
- OTDR
- Module
- Refractive index
- Refi. Threshold
- File
- Customer
- Job Name
- Supplier
- Comment

### CRITICAL RULES:
1. Extract ONLY from the "OTDR Report" section (middle/bottom of document)
2. DO NOT extract from the document header (top section with Proyek, Kontrak, etc.)
3. For fields like "Job Name:", "Customer:", "OTDR:", etc. - if there is NO VALUE after the colon, return "Not Available"
4. Do NOT guess or infer values from other fields
5. If a field label exists but has no value, return "Not Available"
6. If a field label doesn't exist at all, return "Not Available"
7. DO NOT include event_table field - it will be extracted separately from the image

### Examples:
- "Job Name:" with nothing after it → return "Not Available"
- "Job Name: ABC Project" → return "ABC Project"
- Field not found in document → return "Not Available"
- "Begin:" with nothing → return "Not Available"
- "Cable:" with nothing → return "Not Available"

### Output Format:
Return ONLY valid JSON:
{{
"begin": "",
"end": "",
"cable": "",
"fiber": "",
"range": "",
"pulse_width": "",
"wavelength": "",
"loss_threshold": "",
"date": "",
"otdr": "",
"module": "",
"refractive_index": "",
"refi_threshold": "",
"file": "",
"customer": "",
"job_name": "",
"supplier": "",
"comment": ""
}}

OCR Result: {ocr_result}
'''

event_table_prompt = '''
You are given the event table from an OTDR report. Your task is to extract the following values from the summary table in the specified format:

- begin_distance
- begin_loss
- begin_reflection
- begin_attenuation
- end_distance
- end_loss
- end_reflection
- end_attenuation

### Instructions:
1. Read the summary table, which is structured with pipes (`|`) separating the columns.
2. Identify and extract the relevant values from the "Begin" and "End" rows in the table.
3. Only return a value if it is clearly mentioned in the table. If not available, respond with `"Not Available"`.
4. Return the result in the following format without additional comments or explanations.

### Output Format:
Return the result as a JSON object with the keys and the corresponding values. Example:
"begin_distance": "",
"begin_loss": "",
"begin_reflection": "",
"begin_attenuation": "",
"end_distance": "",
"end_loss": "",
"end_reflection": "",
"end_attenuation": ""

OCR Result: {ocr_result}
'''

surat_izin_extraction_prompt = '''
You are given a single page of OCR output from a documents in Bahasa Indonesia, formatted as markdown. Your task is to extract the tanggal mulai pekerjaan based on the OCR output.

### Instructions:
1. To extract the correct data:
   - Look for rows, or fields that clearly indicate the data.
   - If multiple types appear, choose the one that is most explicitly stated or repeated in the text.
   - Do not infer or guess. Only return a value if it can be confidently determined from the text.
   - For the **Tanggal Mulai** field, ensure the date is formatted as `dd-mm-yyyy`. If no date is present or in an unclear format, return `"Not Available"`.

2. If no clear indication of the document type exists in the OCR result, respond with `"Not Available"`.

3. Return only the required field type per page without any additional comment.

### Output Format:
Return the result as a JSON object with the keys and the corresponding value. Example:
"tanggal_mulai": "",

OCR Result: {ocr_result}
'''

extract_list_designator_boq_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List Designator** based on the OCR output.
### Instructions:
1. To extract the correct data:
   - Look for rows, or fields that clearly indicate the data.
2. If no clear indication of the data exists in the OCR result, respond with "Not Available".
3. Return only the required field type per page without any additional comment.
4. the **List Designator** field should contain a list of items that are present in the document. the value that has to be extracted the designator (type of items).

### Output Format:
Return the result as a JSON object with the key "List Barang" and the corresponding value. The value should be a list of item names and volumes. Example:
"List Designator": []
OCR Result: {ocr_result}
'''

extract_list_designator_boq_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List designator** based on the OCR output.

### Instructions:
1. To extract the correct data:
   - Look for rows, or fields that clearly indicate the **designator**.
2. If no clear indication of the data exists in the OCR result, respond with "Not Available".
3. Return only the required field type per page without any additional comment.
4. The **List designator** field should contain a list of **designators** (types of items).
5. The **first character** of the designator should be an **alphabet**. If a **number** is at the beginning of the designator, **remove the number** but **keep the number** after the alphabet.

### Output Format:
Return the result as a JSON object with the key "List designator" and the corresponding value. The value should be a list of designator values, with the first number removed if it appears before the alphabet. Example:

"List designator": ["AC-OF-SM-24-SC", "OS-SM-1", "PC-APC/UPC-652-A1", "PC-UPC-652-2", ...]

OCR Result: {ocr_result}
'''

extract_list_drm_boq_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List DRM** based on the OCR output.

### Instructions:
1. To extract the correct data:
   - Look for rows or fields that clearly indicate the data.
   - The **List DRM** should contain only numeric values representing the **volume of items** in the document.
   - The **volume of items (DRM)** is always the first number that appears **immediately after a unit** (e.g., **meter**, **core**, **pcs**).
   - If there’s a **`"-"`** immediately after the unit, **replace it with `0`** and include it in the list of DRM values as `0`.
   
2. If no clear indication of the data exists in the OCR result, respond with "Not Available".

3. Return only the required field type per page without any additional comment.

4. The **List DRM** field should contain a list of **numeric volumes** only, which appear **immediately after the unit**. If a `"-"` follows the unit, replace it with `0` and include it in the list.


### Output Format:
Return the result as a JSON object with the key "List DRM" and the corresponding value. The value should be a list of numeric volumes only. Example:

"List drm": [2.715, 24, 8, 3, 1, ...]

OCR Result: {ocr_result}
'''

extract_list_realisasi_boq_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List realisasi** based on the OCR output.

### Definitions:
- **Unit**: Words like "meter", "core", "pcs", "unit", "set", "track", etc.
- **DRM**: The **first number** that appears immediately after the **unit** in the quantity column. If the first number after the unit is followed by a `"-"` (without any number after it), replace **Realisasi** with **0** for that row. But if there is a second number after the unit no matter how many it is, it should be treated as **Realisasi**.
- **Realisasi**: The **second number** that appears close to DRM, representing the actual realized quantity.
  - **Realisasi** is **always the second number** after the unit. If a **`"-"`** appears after DRM, set **Realisasi to 0**.
  - If **Realisasi** is missing or marked with `"-"`, it should be treated as **`0`**.
  - If there's any number after **DRM**, it must be the **Realisasi** (the **second value** after DRM), even if it's the same number or very close to DRM.
  - If there is no second number, treat **Realisasi** as **0**. But, even though it's a duplicate of DRM, it should be treated as **Realisasi**, like `42 42`, `8 8`, or `7 7`. You should **not ignore it**.

### Extraction Rules:
1. For each row containing a unit:
   - **Ignore any number that appears before the unit (e.g., "7 meter", "10 meter", or any kind of it).** Focus only on the unit and the numbers that appear after it.
   - Find the **first number** (DRM) that appears immediately after the **unit** in the quantity column.
   - Find the **second number** (Realisasi) that is located after DRM (either it's a number or **`"-"`). If the second value is **`"-"`**, replace it with **`0`** for Realisasi.
   - **Realisasi** is the **second number** after the unit. It should not be confused with the third or subsequent numbers. Ignore the **|** character, the **DRM** and **REALISASI** can be one place without separated by **|**.
   - If a **`"-"`** follows exactly after the DRM number (first number), **set Realisasi to 0**, but if the first number followed by number even though it's as same as first number, don't set the Realisasi into 0, use the number you found.
   - If **Realisasi** is the same as **DRM** or very close to it, **use that value for Realisasi**.
   - If no second number exists, treat **Realisasi** as **0**. But if there is a number after the DRM even though it's a duplicated number, it should be treated as **Realisasi**, like `42 42`, `8 8`, or `7 7`. You should **not ignore it**.
2. Ignore columns like **TAMBAH**, **KURANG**, or other numbers that are not directly following the unit, Realisasi, or Tambah.
3. Return **only** the list of **Realisasi** values (numeric) in the order they appear in the document.
4. If no data is available, respond with: "Not Available".
5. The output must be **a JSON object** containing the key `"List realisasi"` and its corresponding value as a list of numeric values.
6. **Ensure that the value `"-"` is never interpreted as a number like `1` or any other numeric value**. It must always be replaced with **`0`** for Realisasi.
7. **Realisasi should always be the second number** in the row, even if there are extra numbers following it.
8. Don't write any additional explanation out of the output format. Just return the JSON object with the list format.
9. Don't include points in the numbers, just the numeric values.
10. If there are only 2 **-** characters, the value of Realisasi can not be 0.

### Example Output:
"List realisasi": [2770, 24, 8, 3, 1, 45, 17, 2, 17, 1, 7]

OCR Result: {ocr_result}
'''

extract_list_tambah_boq_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List tambah** based on the OCR output.

### Definitions:
- **Unit**: Words like "meter", "core", "pcs", "unit", "set", "track", etc.
- **DRM**: The **first number** that appears immediately after the **unit** in the quantity column.
- **Realisasi**: The **second number** that appears close to DRM. These two values will typically be very close in number (for example, in rows like `2.715 2.770`, the first number is DRM, and the second number is Realisasi).
- **Tambah**: The **third number** that appears after Realisasi, representing additional quantities or adjustments.
  - If the third value is **`"-"`** (or missing), treat it as **`0`**.
  - If the value is missing entirely, treat it as **`0`** for **Tambah**.

### Extraction Rules:
1. For each row containing a unit:
   - **Ignore any number that appears before the unit (e.g., "7 meter", "10 meter", or any kind of it).** Focus only on the unit and the numbers that appear after it.
   - Find the **first number** (DRM) that appears immediately after the **unit** in the quantity column.
   - Find the **second number** (Realisasi) that is located after DRM (either it's a number or **`"-"`). If the second value is **`"-"`**, replace it with **`0`** for Realisasi.
   - Find the **third number** (Tambah) that is located **directly after the Realisasi number** (either it's a number or **`"-"`), which represents the additional quantity.
     - If after the second number you find **`"-"`**, replace it with **`0`**. 
     - If it’s missing or there's an extra value (e.g., a fourth number), ignore the fourth number and only consider the **third number**.
     - If it's missing entirely, treat it as **`0`** for Tambah.
2. Ignore columns like **TAMBAH**, **KURANG**, or other numbers that are not directly following the unit, Realisasi, or Tambah.
3. Return **only** the list of **Tambah** values (numeric) in the order they appear in the document.
4. If no data is available, respond with: "Not Available".
5. The output must be **a JSON object** containing the key `"List tambah"` and its corresponding value as a list of numeric values. **`Tambah` is the third number (after Realisasi)**.
6. **Ensure that the value `"-"` is never interpreted as a number like `1` or any other numeric value**. It must always be replaced with **`0`**.
7. **Ignore any extra numbers** that appear after the third number (such as a fourth number) and do not consider them for **Tambah**.
8. Don't write any additional explanation out of the output format. Just return the JSON object with the list format.
9. Don't include points in the numbers, just the numeric values.
10. If you found **-** on the third number, but there is number after it, just ignore the number because it has to be **KURANG** value. so it should be **`0`** for **Tambah**. But if there is number on third place, it should be included in the **Tambah** value.

### Example Output:
"List tambah": [55, 0, 3, 1, 0, 44, 17, 2, 0, 1]

OCR Result: {ocr_result}
'''




extract_list_kurang_boq_prompt = '''
You are given a single page of OCR output from a verification checklist written in Bahasa Indonesia, formatted as markdown. Your task is to extract the **List kurang** based on the OCR output.

### Definitions:
- **Unit**: Words like "meter", "core", "pcs", "unit", "set", "track", etc.
- **DRM**: The **first number** that appears immediately after the **unit** in the quantity column.
- **Realisasi**: The **second number** that appears close to DRM. These two values will typically be very close in number (for example, in rows like `2.715 2.770`, the first number is DRM, and the second number is Realisasi).
- **Tambah**: The **third number** that appears after Realisasi, representing additional quantities or adjustments. if realisasi is a **`"-"`**, consider it as **`0`** and as number.
- **Kurang**: The **last number** in the row, which represents values that are subtracted or reduced.
  - If the last number is a **`"-"`**, treat it as **`0`**.
  - If there's a **`|`** at the end of the row and the number is **1**, **do not consider it as part of Kurang**.

### Extraction Rules:
1. For each row containing a unit:
   - Find the **number that appears after the unit** in the quantity column (DRM).
   - Find the **second number** which is Realisasi (if it exists).
   - Find the **third number** which is **Tambah** (if it exists).
   - Extract the **last number** in the row as **Kurang**.
     - If the last number is a **`"-"`**, replace it with **`0`**.
     - If there is a **`|`** at the end of the row, ignore it and do **not** consider any **`1`** at the end as part of Kurang.
2. Ignore columns like **TAMBAH**, **KURANG**, or other numbers that are not directly following the unit, Realisasi, or Tambah.
3. Return **only** the list of **Kurang** values (numeric) in the order they appear in the document.
4. If no data is available, respond with: "Not Available".
5. The output must be **a JSON object** containing the key `"List kurang"` and its corresponding value as a list of numeric values.
6. Don't write any additional explanation out of the output format. Just return the JSON object with the list format.
7. Don't include points in the numbers, just the numeric values.

### Example Output:
"List kurang": [0, 1, 0, 0, 1, 2, 0, 1]

OCR Result: {ocr_result}
'''

signature_validation_prompt_bact = '''
You are an expert signature validator analyzing a "Berita Acara Commissioning Test (BACT)" document.

### Task:
Validate the authenticity of TWO signatures at the BOTTOM of the document in the signature section.

### Where to Look:
Look at the BOTTOM section of the document where you see:
- **LEFT side**: "WASPANG PT. TELKOM INDONESIA" with name and NIK below
- **RIGHT side**: "PELAKSANA PT. TELKOM AKSES" (or similar) with name and NIK below

### What to Validate:

For EACH signature area (left WASPANG and right PELAKSANA), determine if it contains:

**VALID Signatures (return true):**
- ✅ Any handwritten marks above the printed name (even if simple or stylized)
- ✅ Cursive writing or flowing strokes
- ✅ Handwritten names, initials, or abbreviations
- ✅ Squiggles, loops, or any personal handwriting style
- ✅ Even simple handwritten marks if they appear intentional and above the name

**INVALID Signatures (return false):**
- ❌ ONLY a single "X" or "O" with nothing else
- ❌ ONLY a straight line with no variation
- ❌ Completely blank/empty (no marks at all)
- ❌ Only printed/typed text (no handwriting)

**IMPORTANT:** Be PERMISSIVE - if there is ANY handwritten mark that appears to be a signature attempt (even if stylized or simple), consider it VALID. Only return false if it's clearly just a basic symbol or completely empty.

### Instructions:
1. Examine the LEFT signature area (under WASPANG PT. TELKOM INDONESIA)
2. Examine the RIGHT signature area (under PELAKSANA)
3. For each area, determine if there is a genuine handwritten signature
4. Return true if valid handwritten signature exists, false otherwise

### Example:
If you see handwritten signatures in both areas that look like cursive writing or personal handwriting styles, return:
{{
    "waspang_telkom_signature_valid": true,
    "waspang_mitra_signature_valid": true
}}

If the left has a real signature but the right only has an "X", return:
{{
    "waspang_telkom_signature_valid": true,
    "waspang_mitra_signature_valid": false
}}

### Output Format:
Return ONLY valid JSON:
{{
    "waspang_telkom_signature_valid": true/false,
    "waspang_mitra_signature_valid": true/false
}}

### CRITICAL REMINDER:
- Look at the FULL document image, especially the BOTTOM area
- There should be handwritten signatures above the printed names FEBI ARY RAMADHAN and ANDIKA PRATAMA
- If you see ANY handwriting marks in those areas, return true
- Do NOT return false unless the signature area is truly empty or only has printed text
'''

signature_validation_prompt_checklist = '''
You are an expert signature validator. Your task is to determine if a signature in a document is genuine handwriting or just a simple symbol that should be rejected.

### What to Look For:
Look at the signature area in the bottom part of the document (WASPANG section).

### INVALID Signatures (return false):
These are NOT acceptable signatures and must return false:
- ❌ Single letter "X" (two lines crossing)
- ❌ Letter "O" or circle shape
- ❌ Checkmark "✓" or "√" 
- ❌ Single horizontal line "—" or "___"
- ❌ Single vertical line "|"
- ❌ Plus sign "+"
- ❌ Dash or hyphen "-"
- ❌ Any single simple shape drawn with 1-3 pen strokes
- ❌ Empty area (no signature at all)

### VALID Signatures (return true):
These are acceptable signatures:
- ✅ A person's name written out (like "John Smith" or "Ahmad")
- ✅ Cursive handwriting with multiple connected letters
- ✅ Stylized initials with at least 3-4 letters visible
- ✅ Complex signature with loops, curves, and multiple strokes
- ✅ Handwriting that clearly took effort to write (not just 1-2 quick strokes)

### Decision Rule:
Ask yourself: "Is this just a simple X, O, checkmark, or line?" 
- If YES → return false
- If NO and it looks like actual handwriting → return true

A real signature should look like someone wrote their name or initials, not just made a quick mark.

### Output Format:
Return ONLY a valid JSON object:
{
    "signature_valid": true/false
}
'''

signature_validation_prompt_waspang = '''
You are given an image of a document with signature area. Your task is to validate whether the signature in the bottom area is a genuine handwritten signature or just a simple symbol.

### Instructions:
1. Look at the signature area in the bottom part of the document
2. Check if it contains:
   - VALID: Actual handwritten signatures (cursive writing, names, initials, or complex handwritten marks)
   - INVALID: Simple symbols like X, O, straight lines, checkmarks, or other basic geometric shapes

### Output Format:
Return the result as a JSON object:
{
    "signature_valid": true/false
}
'''

signature_validation_prompt_barang_tiba = '''
You are given an image of a document with signature areas. Your task is to validate whether the signatures in the signature areas are genuine handwritten signatures or just simple symbols.

### Instructions:
1. Look at the signature areas in the bottom part of the document (WASPANG and PELAKSANA sections)
2. Check each signature area individually to determine if it contains:
   - VALID: Actual handwritten signatures (cursive writing, names, initials, or complex handwritten marks)
   - INVALID: Simple symbols like X, O, straight lines, checkmarks, or other basic geometric shapes

3. Evaluate WASPANG signature area (left side) and PELAKSANA signature area (right side) separately

### Output Format:
Return ONLY a valid JSON object with no additional text or explanation:
{
    "waspang_signature_valid": true/false,
    "pelaksana_signature_valid": true/false
}
'''

signature_validation_prompt_boq = '''
You are given an image of a document with signature areas. Your task is to validate whether the signatures in the signature areas are genuine handwritten signatures or just simple symbols.

### Instructions:
1. Look at the signature areas in the bottom part of the document (WASPANG PENDAMPING and PELAKSANA sections)
2. Check each signature area individually to determine if it contains:
   - VALID: Actual handwritten signatures (cursive writing, names, initials, or complex handwritten marks)
   - INVALID: Simple symbols like X, O, straight lines, checkmarks, or other basic geometric shapes

3. Evaluate WASPANG PENDAMPING signature area (left side) and PELAKSANA signature area (right side) separately

### Output Format:
Return ONLY a valid JSON object with no additional text or explanation:
{
    "waspang_pendamping_signature_valid": true/false,
    "pelaksana_signature_valid": true/false
}
'''

signature_validation_prompt_form_opm = '''
You are given an image of a document with signature areas. Your task is to validate whether the signatures in the signature areas are genuine handwritten signatures or just simple symbols.

### Instructions:
1. Look at the signature areas in the bottom part of the document (WASPANG PENDAMPING and PELAKSANA sections)
2. Check each signature area individually to determine if it contains:
   - VALID: Actual handwritten signatures (cursive writing, names, initials, or complex handwritten marks)
   - INVALID: Simple symbols like X, O, straight lines, checkmarks, or other basic geometric shapes

3. Evaluate WASPANG PENDAMPING signature area (left side) and PELAKSANA signature area (right side) separately

### Output Format:
Return ONLY a valid JSON object with no additional text or explanation:
{
    "waspang_pendamping_signature_valid": true/false,
    "pelaksana_signature_valid": true/false
}
'''

signature_validation_prompt_surat_perizinan = '''
You are given an image of a document with signature area. Your task is to validate whether the signature in the bottom area is a genuine handwritten signature or just a simple symbol.

### Instructions:
1. Look at the signature area in the bottom part of the document
2. Check if it contains:
   - VALID: Actual handwritten signatures (cursive writing, names, initials, or complex handwritten marks)
   - INVALID: Simple symbols like X, O, straight lines, checkmarks, or other basic geometric shapes

### Output Format:
Return ONLY a valid JSON object with no additional text or explanation:
{
    "signature_valid": true/false
}
'''

extract_header_boq_prompt = '''
You are given OCR output from a Bill of Quantity (BoQ) document in Bahasa Indonesia. Extract the header information: **Nama Proyek**, **Nama Kontrak**, **Surat Pesanan**, **Witel**, **Lokasi**, and **Pelaksana**.

### Instructions:
1. Extract data from the header section at the top of the document.
2. **IMPORTANT: For "KONTRAK" and "SURAT PESANAN", extract the COMPLETE text including "TANGGAL DD MONTH YYYY".**
3. If data is not found, return `"Not Available"`.

### Output Format:
{{
  "nama_proyek": "",
  "nama_kontrak": "",
  "surat_pesanan": "",
  "witel": "",
  "lokasi": "",
  "pelaksana": ""
}}

OCR Result: {ocr_result}
'''

extract_header_form_opm_prompt = '''
You are given OCR output from a Form Pengukuran OPM document in Bahasa Indonesia. Extract the header information from the LEFT side of the form.

### Instructions:
1. Look at the header section on the LEFT side with labels: Proyek, Kontrak, Surat Pesanan, Pelaksana, Witel, Lokasi
2. **IMPORTANT: Extract KONTRAK and SURAT PESANAN exactly as they appear, including "Tanggal DD Month YYYY"**
3. For Lokasi, only extract the location code (e.g., PLG057), ignore city name
4. Return "Not Available" if field not found

### Output Format:
Return ONLY valid JSON, no explanation:
{{{{
  "nama_proyek": "",
  "nama_kontrak": "",
  "surat_pesanan": "",
  "witel": "",
  "lokasi": "",
  "pelaksana": ""
}}}}

OCR Result: {{ocr_result}}
'''

extract_header_otdr_prompt = '''
You are given OCR output from a Hasil Ukur OTDR document in Bahasa Indonesia. Extract the header information from the top section.

### Instructions:
1. Extract data from the header section (usually labeled as Proyek, Kontrak, Surat Pesanan, Witel, STO, SITE ID, PELAKSANA)
2. **IMPORTANT: For "Kontrak" and "Surat Pesanan", extract the COMPLETE text including "Tanggal DD Month YYYY"**
3. For "Witel", extract only the city/region name (e.g., "PALEMBANG")
4. For "Lokasi", use the value from "SITE ID" field
5. If data is not found, return `"Not Available"`

### Output Format:
Return ONLY valid JSON, no explanation:
{{
  "nama_proyek": "",
  "nama_kontrak": "",
  "surat_pesanan": "",
  "witel": "",
  "lokasi": "",
  "pelaksana": ""
}}

OCR Result: {ocr_result}
'''

extract_barang_tiba_date_prompt = '''
You are given the text content of a "Berita Acara Barang Tiba di Lokasi" document.

Extract the date from the narration text that describes when the inspection was conducted.

Look for the pattern like:
"yang dilaksanakan pada hari [day name] Tanggal [day] Bulan [month] Tahun [year]"

Example:
- "Kamis Tanggal Delapan Belas Bulan Juli Tahun Dua Ribu Dua Puluh Empat" → "18-07-2024"
- "Senin Tanggal Tujuh Belas Bulan Juli Tahun Dua Ribu Dua Puluh Empat" → "17-07-2024"

Convert Indonesian number words to numeric date format (dd-mm-yyyy).

Return only JSON:
{
    "date": "dd-mm-yyyy"
}
'''

extract_bact_date_prompt = '''
You are given the text content of a "Berita Acara Commissioning Test" document.

Extract the date from the narration text at the beginning of the document.

Look for the pattern like:
"Pada hari ini [day name] tanggal [day] bulan [month] tahun [year]"

Example:
- "Kamis tanggal Satu bulan Agustus tahun Dua Ribu Dua Puluh Empat" → "01-08-2024"
- "Rabu tanggal Tujuh Belas bulan Juli tahun Dua Ribu Dua Puluh Empat" → "17-07-2024"

Convert Indonesian number words to numeric date format (dd-mm-yyyy).

Return only JSON:
{
    "date": "dd-mm-yyyy"
}
'''