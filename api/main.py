import sys
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from routes import (
    extraction_router,
    check_cover_router,
    checklist_router,
    waspang_router,
    bact_signed_router,
    ocr_router,
    health_router,
    barang_tiba_router,
    form_opm_router,
    ukur_otdr_router,
    surat_perizinan_router,
    lampiran_bact_router,
)
from loguru import logger

app = FastAPI(
    title='DID AI INSIGHT BOT',
    description='DID AI INSIGHT BOT services using FastAPI',
    version='0.1'
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=['*'],
    allow_credentials=True,
    allow_methods=["DELETE", "GET", "POST", "PUT"],
    allow_headers=["*"],
)

# Include all routers
app.include_router(extraction_router.router)
app.include_router(check_cover_router.router)
app.include_router(checklist_router.router)
app.include_router(waspang_router.router)
app.include_router(bact_signed_router.router)
app.include_router(ocr_router.router)
app.include_router(health_router.router)
app.include_router(barang_tiba_router.router)
app.include_router(form_opm_router.router)
app.include_router(ukur_otdr_router.router)
app.include_router(surat_perizinan_router.router)
app.include_router(lampiran_bact_router.router)

# Setup logging
logger.add(sys.stderr, level="TRACE")
logger.add(sys.stderr, format="{time} | {level} | {message}")
logger.add("/log/DID_AI_bot.log", rotation="1 hour")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=1234, workers=1, reload=True)