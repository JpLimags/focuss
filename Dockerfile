# API do Focuss (FastAPI + RAG). O LLM roda à parte, no serviço "ollama" do compose.yaml.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/opt/hf

WORKDIR /app

# PyTorch só de CPU: a versão padrão traz CUDA e deixa a imagem com vários GB a mais.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu

# Mesmas versões testadas no CI (requirements.txt). Em camada separada: mudar só o
# código não reinstala as dependências.
COPY requirements.txt ./
RUN pip install -r requirements.txt
COPY pyproject.toml ./
COPY src ./src
RUN pip install --no-deps .

# Modelo de embeddings dentro da imagem: o container sobe sem baixar nada da internet.
RUN python -c "from sentence_transformers import SentenceTransformer; \
SentenceTransformer('sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2')"

# Banco SQLite e índices FAISS ficam em /app/data (volume no compose.yaml).
RUN useradd --create-home focuss && mkdir -p /app/data && chown focuss /app/data
USER focuss

EXPOSE 8000
CMD ["uvicorn", "focuss.api.app:criar_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--no-server-header"]
