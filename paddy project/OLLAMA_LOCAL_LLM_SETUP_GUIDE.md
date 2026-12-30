# Paddy Farming Assistant — Local LLM Setup & Integration Guide (Step 9)

**Target Model**: `qwen2.5:3b` (Qwen2.5 3B Instruct)  
**Runtime**: Ollama (CPU-friendly local execution)  
**Hardware Specifications**: Intel Core i7 CPU, 16 GB RAM, No Dedicated NVIDIA GPU  
**Backend Framework**: FastAPI on Windows (Python 3.12)  
**Embedding Model**: Sentence-Transformers `all-MiniLM-L6-v2` (CPU)  
**Vector Store**: ChromaDB (`advisory/chroma_store`)  
**Image Classifier Checkpoint**: PyTorch EfficientNet-B4 (`efficientnet_b4_phaseC_best.pth` — SHA-256 verified untouched)

---

## 1. System Architecture & Information Flow

The local LLM integrates directly into the existing verified Paddy Advisory and RAG pipeline without rebuilding the retrieval engine or modifying existing API contracts:

```
[Farmer Natural Language Question]
               │
               ▼
   [Disease Identification & Alias Normalization]
   (e.g., "Sheath Blight", "Leaf Streak", "Blast")
               │
               ▼
   [Authoritative Knowledge Retrieval]
   ├─ Disease-Specific Advisory: ICAR-IIRR / CIBRC Verified Records
   ├─ Blanket Agronomic Guides: GAP, Water (AWD), Fertilizer Schedules
   └─ Semantic Knowledge Base: ChromaDB Vector Retrieval (top_k=3)
               │
               ▼
   [Retrieved Source Context Records]
               │
               ▼
   [Ollama Local LLM Service (Qwen2.5 3B Instruct)]
   ├─ System Prompt: Strict Grounding, Zero Dosage Hallucination
   ├─ Temperature: 0.2 (High Factual Consistency)
   └─ Safety Filter: Strict Disease Disambiguation & Healthy Crop Protection
               │
               ▼ (Ollama Online: Generates Grounded Answer)
               ▼ (Ollama Offline: Seamless Fallback to Verified Deterministic Answer)
               │
   [FastAPI POST /qa Response Payload]
   {
       "status": "success",
       "category": "disease_chemical_management",
       "question": "...",
       "answer": "...",
       "retrieved_sources": [...],
       "is_grounded": true,
       "llm_used": true/false,
       "llm_model": "qwen2.5:3b",
       "llm_status": "success" / "ollama_unavailable"
   }
```

---

## 2. Ollama Installation on Windows

### Step 2.1: Download the Official Windows Installer
Download the official Ollama Windows installer from the official website:
- **Download URL**: [https://ollama.com/download/windows](https://ollama.com/download/windows)
- **Direct Installer Link**: [https://ollama.com/download/OllamaSetup.exe](https://ollama.com/download/OllamaSetup.exe)

### Step 2.2: Run the Installer
1. Double-click `OllamaSetup.exe`.
2. Follow the setup wizard prompts. Ollama will install automatically to:
   ```
   C:\Users\<YourUsername>\AppData\Local\Programs\Ollama
   ```
3. The installer automatically adds Ollama to your system `PATH` and starts the background daemon in your Windows system tray.

### Step 2.3: Verify Installation
Open PowerShell or Command Prompt and verify:
```powershell
ollama --version
```
*Expected output*: `ollama version is 0.5.x` (or later).

---

## 3. Download the Qwen2.5 3B Instruct Model

### Step 3.1: Download Command
Run the following command in PowerShell or Command Prompt:
```powershell
ollama pull qwen2.5:3b
```
Alternatively, running:
```powershell
ollama run qwen2.5:3b
```
will automatically download the model (approx. 1.9 GB) and start an interactive test session. Type `/bye` to exit the interactive prompt.

### Why Qwen2.5 3B Instruct?
- **Parameters**: 3.09 Billion.
- **RAM Footprint**: ~2.0 GB in system memory.
- **CPU Speed**: Outstanding instruction following, structured output generation, and low inference latency on Intel Core i7 processors without GPU acceleration.
- **Multilingual Capability**: Native support for English and Indian regional languages (including Telugu).

### Step 3.2: Verify Model Availability
Run:
```powershell
ollama list
```
*Expected output*:
```
NAME            ID              SIZE      MODIFIED
qwen2.5:3b      b2a8d32b3147    1.9 GB    Just now
```

---

## 4. Verify that Ollama Daemon is Running

Ollama exposes a local REST API on port `11434`. You can verify it via curl or PowerShell:

```powershell
# Using PowerShell
Invoke-RestMethod -Uri "http://localhost:11434/api/tags"

# Or using Python
python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:11434/api/tags').read().decode('utf-8'))"
```

*Expected response*:
```json
{
  "models": [
    {
      "name": "qwen2.5:3b",
      "model": "qwen2.5:3b",
      "size": 1928000000,
      "details": {
        "format": "gguf",
        "family": "qwen2",
        "parameter_size": "3B",
        "quantization_level": "Q4_K_M"
      }
    }
  ]
}
```

---

## 5. Required Environment Variables

The Ollama configuration is managed entirely through environment variables in `backend/.env` and parsed by `backend/app/config.py`:

```env
# ============================================================
# Local LLM Runtime Configuration (Step 9 - Ollama Qwen2.5 3B)
# ============================================================
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen2.5:3b
LLM_REQUEST_TIMEOUT_SECONDS=60.0
LLM_TEMPERATURE=0.2
LLM_MAX_TOKENS=512
LLM_FALLBACK_TO_DETERMINISTIC=True
```

### Parameter Reference:
| Variable | Default Value | Description |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | `ollama` | Selected local inference runtime. |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama daemon REST API endpoint. |
| `OLLAMA_MODEL` | `qwen2.5:3b` | Target instruction model. |
| `LLM_REQUEST_TIMEOUT_SECONDS` | `60.0` | Maximum wait time for CPU generation. |
| `LLM_TEMPERATURE` | `0.2` | Low temperature for strict factual adherence. |
| `LLM_MAX_TOKENS` | `512` | Maximum generated token count per answer. |
| `LLM_FALLBACK_TO_DETERMINISTIC` | `True` | Seamless fallback when Ollama is offline. |

---

## 6. How to Start the FastAPI Backend

From the project root:

```powershell
# 1. Activate Python virtual environment
.\venv\Scripts\activate

# 2. Change directory to backend
cd backend

# 3. Start Uvicorn server
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

*Backend server will start and be accessible at*:
- Interactive Swagger API Documentation: `http://127.0.0.1:8000/docs`
- Health check: `http://127.0.0.1:8000/health`
- Q&A Endpoint: `http://127.0.0.1:8000/qa`

---

## 7. How to Test the Q&A Endpoint

You can submit questions via PowerShell `Invoke-RestMethod`, `curl`, or Python:

### Example: Testing Disease-Specific Chemical Treatment via PowerShell
```powershell
$body = @{
    question = "Which fungicide should be used to control Rice Blast? What is the recommended dosage per acre?"
} | ConvertTo-Json

Invoke-RestMethod -Uri "http://127.0.0.1:8000/qa" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body | Format-List
```

### Example: Testing via Python Script
```python
import requests

url = "http://127.0.0.1:8000/qa"
payload = {
    "question": "Which fungicide should be used to control Sheath Blight? What is the recommended dosage per acre?"
}
resp = requests.post(url, json=payload)
data = resp.json()

print(f"Status: {data.get('status')}")
print(f"Category: {data.get('category')}")
print(f"LLM Used: {data.get('llm_used')}")
print(f"LLM Model: {data.get('llm_model')}")
print(f"LLM Status: {data.get('llm_status')}")
print(f"Answer:\n{data.get('answer')}")
```

---

## 8. How to Verify Qwen2.5 3B is Generating Actual Responses

The response JSON payload includes diagnostic metadata fields:

```json
{
  "status": "success",
  "category": "disease_chemical_management",
  "question": "Which fungicide should be used to control Rice Blast? What is the recommended dosage per acre?",
  "answer": "**Recommendation for Rice Blast (Blast (Leaf, Collar, Node, and Neck Blast))**:\n\n• **Tricyclazole 75% WP**:\n  - Dose per Acre: **120–160 g per acre (0.6–0.8 g/L)**\n  - Dilution: Dissolve in 200 liters of water per acre\n  - Application Timing: Apply at early lesion appearance (2–5% leaf area). Prophylactic spray at late boot stage (5% panicle emergence) and repeat at 50% heading for neck blast.\n  - Pre-Harvest Interval (PHI): 30 days\n\n• **Critical Precautions**:\n  - Wear protective apron, rubber gloves, mask, and goggles.\n  - Re-entry Interval (REI): 24 hours.",
  "retrieved_sources": [
    "Paddy_Disease_Fertilizer_Pesticide_Advisory.md (Blast (Leaf, Collar, Node, and Neck Blast))"
  ],
  "is_grounded": true,
  "llm_used": true,
  "llm_model": "qwen2.5:3b",
  "llm_status": "success"
}
```

### Diagnostic Interpretation:
- `"llm_used": true` and `"llm_status": "success"`: The response was actively synthesized by local Ollama Qwen2.5 3B Instruct based on retrieved authoritative records.
- `"llm_used": false` and `"llm_status": "ollama_unavailable"`: Ollama daemon was not running; the service safely fell back to the verified deterministic response so the farmer received immediate, accurate guidance with zero downtime.
- `"llm_used": false` and `"llm_status": "timeout"`: Ollama generation took longer than `LLM_REQUEST_TIMEOUT_SECONDS`; deterministic response was returned safely.

---

## 9. Running the Automated Test Suite

A complete test suite covering all 10 evaluation requirements is available in `backend/test_ollama_llm_service.py`:

```powershell
.\venv\Scripts\python.exe backend/test_ollama_llm_service.py
```

*Results*:
```
Ran 10 tests in 5.845s

OK
```

### Covered Test Cases:
1. `test_01_ollama_connection_check`: Verifies connection checking for both online and offline daemon states.
2. `test_02_model_availability_check`: Verifies installed vs missing model detection.
3. `test_03_successful_answer_generation`: Verifies end-to-end grounded generation via Ollama chat API.
4. `test_04_generation_with_retrieved_disease_info`: Verifies prompt contains strict context and exact dosages.
5. `test_05_missing_retrieval_information`: Verifies refusal when query is outside verified agricultural knowledge.
6. `test_06_unsupported_pesticide_dosage_questions`: Verifies blanket fertilizer queries prompt for required acreage and soil test data.
7. `test_07_disease_routing_accuracy`: Verifies similar diseases are not confused (BLB vs Sheath Blight, Leaf Streak vs Brown Spot, Leaf Smut vs False Smut).
8. `test_08_low_confidence_predictions`: Verifies predictions below 70% confidence trigger uncertainty warnings and withhold chemical advice.
9. `test_09_normal_disease_classification`: Verifies healthy crops receive strict contraindication warnings against synthetic spraying.
10. `test_10_ollama_timeout_and_unavailable_fallback`: Verifies graceful fallback to verified deterministic answers when Ollama is offline or times out.
