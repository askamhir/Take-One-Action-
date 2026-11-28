# TAKE one action — Frontend + API

A responsive, professional document-insight interface for the TAKE one action project.

## What's included

- `index.html` — application layout
- `static/style.css` — responsive visual design
- `static/app.js` — upload, paste, API request, results, copy and report download
- `server.py` — FastAPI backend that connects the interface to your fine-tuned Qwen + LoRA adapter
- `requirements.txt` — API dependencies

## 1. Put your trained adapter in place

After running the upgraded training notebook, it saves the LoRA adapter in:

`/kaggle/working/take_one_action_model/adapter`

Copy that complete `adapter` folder into this project at:

`model/adapter`

The folder should contain files such as `adapter_config.json` and adapter weight files. Do not copy only one weight file.

If your adapter is stored elsewhere, set `TAO_ADAPTER_DIR` to its full path.

## 2. Install Python dependencies

Use a Python environment with a compatible NVIDIA GPU/CUDA setup for the model. From this project folder:

```bash
python -m venv .venv
```

Windows PowerShell:
```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

If Unsloth installation fails, follow the current Unsloth installation instructions for your OS, CUDA and PyTorch version. The training notebook was designed for a compatible Kaggle/Colab GPU environment; a local Windows machine may not support the same Unsloth stack.

## 3. Start the web application

```bash
python server.py
```

Open this address in your browser:

`http://127.0.0.1:8000`

API health check:

`http://127.0.0.1:8000/api/health`

The frontend and API are served by the same FastAPI process, so do not open `index.html` directly as a file.

## 4. Configure model location (optional)

Windows PowerShell:
```powershell
$env:TAO_BASE_MODEL="Qwen/Qwen3.5-4B"
$env:TAO_ADAPTER_DIR="C:\path\to\model\adapter"
python server.py
```

The adapter must have been trained from the matching base model.

## Supported inputs

- PDF (text-based PDFs; scanned PDFs need OCR)
- DOCX
- TXT
- Markdown
- Pasted text

Maximum upload size: 10 MB. The API rejects empty or very short text and limits processing to 30 token chunks per request.

## Important notes

- The app is a frontend plus a real API integration. It requires your trained adapter and a compatible local GPU environment for live AI analysis.
- If the adapter is not present or the model cannot load, the interface still opens, but the health indicator will report that the AI service is not ready and analysis requests will return a clear error.
- The current UI does not store documents or reports in a database. Results are generated for the request and can be downloaded by the user.
- PDF extraction reads selectable text only. Use OCR separately for scanned/image-only PDFs.
- Keep original documents available. AI-generated summaries and action suggestions may omit information or be inaccurate.
- Before production deployment, add authentication, rate limiting, HTTPS, secure file handling, audit logging, privacy/retention controls and monitoring. Do not expose a GPU-backed development server directly to the public internet.
