import os
import re
from pathlib import Path
from contextlib import asynccontextmanager

import torch
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pypdf import PdfReader
from docx import Document

BASE_MODEL = os.getenv("TAO_BASE_MODEL", "Qwen/Qwen3.5-4B")
ADAPTER_DIR = os.getenv("TAO_ADAPTER_DIR", "./model/adapter")
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_CHUNKS = 30
CHUNK_TOKENS = 1400
MAX_SEQ_LENGTH = 2048
MAX_NEW_TOKENS = 220

model = None
tokenizer = None
model_error = None

def clean_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").replace("\x00", " ")).strip()

def load_ai_model():
    global model, tokenizer, model_error
    try:
        from unsloth import FastLanguageModel
        adapter = Path(ADAPTER_DIR)
        if not adapter.exists():
            raise FileNotFoundError(
                f"LoRA adapter not found at {adapter.resolve()}. "
                "Copy the trained adapter folder here or set TAO_ADAPTER_DIR."
            )
        model, tokenizer = FastLanguageModel.from_pretrained(
            model_name=str(adapter),
            max_seq_length=MAX_SEQ_LENGTH,
            load_in_4bit=True,
        )
        FastLanguageModel.for_inference(model)
        if tokenizer.pad_token is None:
            tokenizer.pad_token = tokenizer.eos_token
        model_error = None
        print("TAKE one action AI model loaded.")
    except Exception as exc:
        model = tokenizer = None
        model_error = f"{type(exc).__name__}: {exc}"
        print("AI model could not be loaded:", model_error)

@asynccontextmanager
async def lifespan(app: FastAPI):
    load_ai_model()
    yield

app = FastAPI(
    title="TAKE one action API",
    description="Information overload reduction and document summarization API",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/")
def home():
    return FileResponse("index.html")

@app.get("/api/health")
def health():
    return {
        "status": "online",
        "model_loaded": model is not None,
        "model_error": model_error,
    }

def make_prompt(instruction: str, content: str) -> str:
    system = (
        "You are TAKE one action, an information-management assistant. "
        "Summarize accurately. Preserve important facts, names, dates and figures. "
        "Do not invent information. Clearly distinguish stated facts from suggestions."
    )
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": instruction + "\n\n" + content},
    ]
    return tokenizer.apply_chat_template(
        messages, tokenize=False, add_generation_prompt=True
    )

def generate(prompt: str, max_new_tokens: int = MAX_NEW_TOKENS) -> str:
    inputs = tokenizer(
        prompt, return_tensors="pt",
        truncation=True, max_length=MAX_SEQ_LENGTH - max_new_tokens
    )
    device = next(model.parameters()).device
    inputs = {key: value.to(device) for key, value in inputs.items()}
    with torch.inference_mode():
        output = model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=False,
            repetition_penalty=1.08,
            pad_token_id=tokenizer.pad_token_id,
            eos_token_id=tokenizer.eos_token_id,
        )
    new_tokens = output[0][inputs["input_ids"].shape[1]:]
    return tokenizer.decode(new_tokens, skip_special_tokens=True).strip()

def token_chunks(text: str):
    ids = tokenizer.encode(text, add_special_tokens=False)
    return [
        tokenizer.decode(ids[i:i + CHUNK_TOKENS], skip_special_tokens=True)
        for i in range(0, len(ids), CHUNK_TOKENS)
    ]

def summarize_document(document: str):
    if model is None or tokenizer is None:
        raise RuntimeError("The AI model is not loaded. Check /api/health and model setup.")
    document = clean_text(document)
    if len(document) < 30:
        raise ValueError("Please provide at least 30 characters of readable text.")

    chunks = token_chunks(document)
    if len(chunks) > MAX_CHUNKS:
        raise ValueError(
            f"This document is too large ({len(chunks)} sections). "
            f"Please split it into documents of up to {MAX_CHUNKS} sections."
        )

    summaries = []
    for number, chunk in enumerate(chunks, 1):
        prompt = make_prompt(
            f"Summarize section {number} of {len(chunks)} in 2-4 concise sentences. "
            "Keep important facts, names, dates and figures.",
            chunk,
        )
        summaries.append(generate(prompt))

    # Hierarchical reduction prevents a long list of chunk summaries being truncated.
    level = summaries
    while len(level) > 1:
        next_level = []
        for start in range(0, len(level), 5):
            group = "\n".join(level[start:start + 5])
            prompt = make_prompt(
                "Combine these section summaries into one concise, non-repetitive summary. "
                "Preserve important details and add no facts.",
                group,
            )
            next_level.append(generate(prompt, max_new_tokens=260))
        level = next_level
    final_summary = level[0]

    key_points = generate(make_prompt(
        "Extract up to 5 important takeaways as a concise bullet list. "
        "Use only information in the source summary.",
        final_summary,
    ), 180)
    action_items = generate(make_prompt(
        "List practical actions explicitly suggested by the source summary. "
        "Do not invent tasks. If none are stated, write 'No explicit action items found.'",
        final_summary,
    ), 140)

    return {
        "summary": final_summary,
        "key_points": key_points,
        "action_items": action_items,
        "source_chunks_processed": len(chunks),
        "source_character_count": len(document),
    }

def extract_upload(filename: str, raw: bytes) -> str:
    suffix = Path(filename).suffix.lower()
    if suffix in {".txt", ".md"}:
        return raw.decode("utf-8-sig", errors="replace")
    if suffix == ".pdf":
        from io import BytesIO
        reader = PdfReader(BytesIO(raw))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        from io import BytesIO
        doc = Document(BytesIO(raw))
        return "\n".join(p.text for p in doc.paragraphs)
    raise ValueError("Unsupported file. Upload PDF, DOCX, TXT or MD.")

@app.post("/api/summarize")
async def summarize_endpoint(
    file: UploadFile | None = File(default=None),
    text: str = Form(default=""),
):
    if model is None:
        raise HTTPException(
            status_code=503,
            detail="AI model is not ready. Check /api/health and follow the model setup in README."
        )
    content_parts = []
    if file is not None:
        raw = await file.read()
        if len(raw) > MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail="File exceeds the 10 MB limit.")
        try:
            content_parts.append(extract_upload(file.filename or "document.txt", raw))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not read file: {exc}")
    if text.strip():
        content_parts.append(text)
    document = "\n\n".join(content_parts)
    try:
        return {"success": True, "data": summarize_document(document)}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {type(exc).__name__}: {exc}")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("server:app", host="127.0.0.1", port=8000, reload=False)
