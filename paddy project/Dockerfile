FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/hf_cache

# System dependencies: Tesseract OCR (GPS overlay fallback) and OpenMP (PyTorch/SHAP)
RUN apt-get update && apt-get install -y --no-install-recommends \
    tesseract-ocr \
    libgomp1 \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Hugging Face Spaces runs containers as non-root UID 1000
RUN useradd -m -u 1000 user \
    && mkdir -p /app /app/models /app/hf_cache \
    && chown -R user:user /app

WORKDIR /app

# Install CPU-only PyTorch wheels first, then backend Python dependencies
COPY --chown=user:user backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r /app/backend/requirements.txt

# Pre-download all-MiniLM-L6-v2 while online so HF_HUB_OFFLINE=1 works at runtime
RUN python -c "from sentence_transformers import SentenceTransformer; m = SentenceTransformer('all-MiniLM-L6-v2'); m.save('/app/models/all-MiniLM-L6-v2')" \
    && chown -R user:user /app/models /app/hf_cache

# Runtime defaults (configure secrets & DB in Hugging Face Space Settings)
ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1 \
    EMBEDDING_MODEL_PATH=/app/models/all-MiniLM-L6-v2 \
    HOST=0.0.0.0 \
    PORT=7860 \
    WORKERS=1 \
    ALLOW_MULTI_WORKER=False

# Copy backend application and prebuilt ChromaDB store
COPY --chown=user:user backend /app/backend
COPY --chown=user:user advisory/__init__.py /app/advisory/__init__.py
COPY --chown=user:user advisory/chroma_store /app/advisory/chroma_store

# Copy only the production runtime & seeding subset from AI_model/
COPY --chown=user:user AI_model/Agricultural_Sources /app/AI_model/Agricultural_Sources
COPY --chown=user:user AI_model/step_1_to_4/models/dl/efficientnet_b4_phaseC_best.pth /app/AI_model/step_1_to_4/models/dl/efficientnet_b4_phaseC_best.pth
COPY --chown=user:user AI_model/step_1_to_4/photoes_graphs_csv_files/STEP_4A_EfficientNet_B4_metadata.json /app/AI_model/step_1_to_4/photoes_graphs_csv_files/STEP_4A_EfficientNet_B4_metadata.json
COPY --chown=user:user ["AI_model/step_5_to_10/Step 7/models_7/Step7L_Temporal_CrossAttention_m_1/step7L_controlled_best.pth", "/app/AI_model/step_5_to_10/Step 7/models_7/Step7L_Temporal_CrossAttention_m_1/step7L_controlled_best.pth"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 5/models_5/bilstm_sequences.npy", "/app/AI_model/step_5_to_10/Step 5/models_5/bilstm_sequences.npy"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 6/models_6/step6F_final_satellite_embeddings.npy", "/app/AI_model/step_5_to_10/Step 6/models_6/step6F_final_satellite_embeddings.npy"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 7/models_7/step7E_paired_satellite_embeddings_640x256.npy", "/app/AI_model/step_5_to_10/Step 7/models_7/step7E_paired_satellite_embeddings_640x256.npy"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 10/models_10/shap_satellite_background.npy", "/app/AI_model/step_5_to_10/Step 10/models_10/shap_satellite_background.npy"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 10/models_10/shap_background_indices.npy", "/app/AI_model/step_5_to_10/Step 10/models_10/shap_background_indices.npy"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 7/step7_verified_field_embedding_mapping.csv", "/app/AI_model/step_5_to_10/Step 7/step7_verified_field_embedding_mapping.csv"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 5/text_and_csv_files_5/field_locations.csv", "/app/AI_model/step_5_to_10/Step 5/text_and_csv_files_5/field_locations.csv"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 7/text_and_csv_files_7/step7I_final_11class_multimodal_dataset.csv", "/app/AI_model/step_5_to_10/Step 7/text_and_csv_files_7/step7I_final_11class_multimodal_dataset.csv"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 5/code_5/sentinel2_timeseries.csv", "/app/AI_model/step_5_to_10/Step 5/code_5/sentinel2_timeseries.csv"]
COPY --chown=user:user ["AI_model/step_5_to_10/Step 5/text_and_csv_files_5/sentinel2_timeseries_raw.csv", "/app/AI_model/step_5_to_10/Step 5/text_and_csv_files_5/sentinel2_timeseries_raw.csv"]

# Ensure runtime writable directories exist and are owned by UID 1000
RUN mkdir -p \
    /app/backend/static/visualizations/gradcam \
    /app/backend/static/visualizations/shap \
    /app/backend/reports_storage \
    /app/backend/advisory/logs \
    /app/backend/tmp_mpl \
    /app/advisory/logs \
    && chown -R user:user /app/backend /app/advisory

USER user
WORKDIR /app/backend

EXPOSE 7860

CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-7860} --workers 1"]
