from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv
from os import getenv

from .modules.transcripts.routes import router as transcript_router
from .modules.translations.routes import router as translation_router
from .modules.tts.routes import router as tts_router
from .modules.pipeline.routes import router as pipeline_router

load_dotenv()

app = FastAPI(title="Video localization Server")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


app.include_router(transcript_router)
app.include_router(translation_router)
app.include_router(tts_router)
app.include_router(pipeline_router)


@app.get("/health")
def health():
    return {"status": "ok"}

if __name__ == "__main__":
    print("api key: ", getenv("OPENAI_API_KEY"))
    print("base url: ", getenv("BASE_URL"))
    print("model id: ", getenv("MODEL_ID"))
