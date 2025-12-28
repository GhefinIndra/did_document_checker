# DID Document Checker UI

Streamlit UI untuk upload dokumen, menjalankan validasi, dan melihat hasil dari API.

## Menjalankan Lokal

```bash
cd ui
python -m venv .venv
# Windows
.\.venv\Scripts\activate
# macOS/Linux
# source .venv/bin/activate

pip install -U pip
pip install -r requirements.txt
streamlit run streamlit_api_tester.py
```

## Konfigurasi

Atur `ui/.env` untuk kredensial dan API key:
- `X_API_KEY`
- `LOGIN_USERNAME`
- `LOGIN_PASSWORD`

Default API base URL di UI adalah `http://api:1234` saat dijalankan via docker-compose.
