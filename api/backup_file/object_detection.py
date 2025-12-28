import os
import json
import httpx
from dotenv import load_dotenv

load_dotenv('.env')

URL_OBJECT_DETECTION = os.getenv('URL_OBJECT_DETECTION')
KEY_OBJECT_DETECTION = os.getenv('KEY_OBJECT_DETECTION')

async def call_object_detection(files, result):
    """
    Detecting the location of tools
    
    Args:
        files: Dictionary with file data for HTTP request, format:
               {"file": (filename, file_content, "image/jpeg")}
        result: Additional result parameter (currently unused)
    """

    url = URL_OBJECT_DETECTION
    key = KEY_OBJECT_DETECTION
    
    headers = {
        "accept": "application/json",
        "x-api-key": KEY_OBJECT_DETECTION
    }

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, files=files, headers=headers)
        
        if response.status_code == 200:
            return response.json()
        else:
            error_message = response.text
            print(f"API Error {response.status_code}: {error_message}")
            return {"error": f"API call failed with status {response.status_code}"}
    except Exception as e:
        print(f"Exception during API call: {e}")
        return {"error": str(e)}

# Alternative version that accepts file path directly
async def call_object_detection_from_path(image_path, result):
    """
    Detecting the location of tools from file path
    
    Args:
        image_path: Path to the image file
        result: Additional result parameter (currently unused)
    """
    url = URL_OBJECT_DETECTION
    headers = {
        "accept": "application/json",
        "x-api-key": KEY_OBJECT_DETECTION
    }

    try:
        with open(image_path, "rb") as file:
            files = {
                "file": (os.path.basename(image_path), file, "image/jpeg")
            }
            async with httpx.AsyncClient() as client:
                response = await client.post(url, files=files, headers=headers)
        
        if response.status_code == 200:
            return response.json()
        else:
            error_message = response.text
            print(f"API Error {response.status_code}: {error_message}")
            return {"error": f"API call failed with status {response.status_code}"}
    except Exception as e:
        print(f"Exception during API call: {e}")
        return {"error": str(e)}