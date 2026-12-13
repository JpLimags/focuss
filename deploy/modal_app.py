"""Focuss na nuvem (Modal): site + API num container comum e a IA em outro, com GPU.

    modal deploy deploy/modal_app.py        publica (passo a passo em deploy/README.md)

- `site` é o único endereço público (https). Guarda banco e índices no volume "focuss-dados".
- `IA` roda o Ollama com o modelo já dentro da imagem. Não tem endereço na internet: só o
  `site` a chama, por dentro do Modal. Liga quando chega um pedido e desliga sozinha.
- Um container de `site` no máximo: o SQLite e o contador de tentativas de login supõem um
  processo só.
"""

from pathlib import Path

import modal

RAIZ = Path(__file__).resolve().parent.parent
MODELO = "qwen3:8b"
VERSAO_OLLAMA = "0.40.19"  # a mesma testada com Docker neste projeto
URL_OLLAMA = "http://127.0.0.1:11434"
OCIOSO = 300  # segundos sem uso até desligar (e parar de cobrar)

app = modal.App("focuss")
dados = modal.Volume.from_name("focuss-dados", create_if_missing=True)
segredos = modal.Secret.from_name("focuss")  # FOCUSS_SECRET_KEY e, se quiser, FOCUSS_SMTP_*


def _com_codigo(imagem: modal.Image) -> modal.Image:
    return imagem.env({"PYTHONPATH": "/app/src"}).add_local_dir(
        RAIZ / "src", "/app/src", ignore=["**/__pycache__", "**/*.egg-info"]
    )


def _preparar_embeddings() -> str:
    modelo = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    return (
        'python -c "from sentence_transformers import SentenceTransformer; '
        f"SentenceTransformer('{modelo}')\""
    )


imagem_site = _com_codigo(
    modal.Image.debian_slim(python_version="3.13")
    .env({"HF_HOME": "/opt/hf", "TZ": "America/Sao_Paulo"})
    .apt_install("tzdata")
    .pip_install("torch", index_url="https://download.pytorch.org/whl/cpu")
    .pip_install_from_requirements(str(RAIZ / "requirements.txt"))
    .run_commands(_preparar_embeddings())
)

imagem_ia = _com_codigo(
    modal.Image.debian_slim(python_version="3.13")
    .apt_install("curl", "ca-certificates", "zstd")
    .env(
        {
            "OLLAMA_MODELS": "/opt/ollama",
            "OLLAMA_KEEP_ALIVE": "-1",
            "OLLAMA_CONTEXT_LENGTH": "8192",
        }
    )
    .run_commands(
        f"curl -fsSL https://ollama.com/install.sh | OLLAMA_VERSION={VERSAO_OLLAMA} sh",
        # O modelo vai dentro da imagem: ligar o container não baixa 5 GB de novo.
        "ollama serve & until ollama list; do sleep 1; done; "
        f"ollama pull {MODELO}",
    )
    .pip_install("httpx==0.28.1")
)


@app.cls(
    image=imagem_ia,
    gpu="T4",
    max_containers=1,  # teto de gasto: nunca mais de uma placa ligada
    scaledown_window=OCIOSO,
    timeout=300,
    startup_timeout=600,
)
class IA:
    @modal.enter()
    def ligar(self) -> None:
        import subprocess
        import time

        import httpx

        from focuss.rag.geracao import ClienteOpenAICompativel
        from focuss.rag.geracao_itens import SISTEMA

        self.ollama = subprocess.Popen(["ollama", "serve"])
        for _ in range(120):
            try:
                httpx.get(f"{URL_OLLAMA}/api/version", timeout=2).raise_for_status()
                break
            except httpx.HTTPError:
                time.sleep(0.5)
        else:
            raise RuntimeError("O Ollama não ligou.")
        # O primeiro cálculo depois de carregar o modelo chega a levar 1 minuto. Fazemos ele
        # aqui, com o prompt real da trilha, para o aluno não pagar essa espera.
        aquecimento = ClienteOpenAICompativel(
            f"{URL_OLLAMA}/v1", MODELO, tempo_limite=500, raciocinio="none"
        )
        aquecimento.completar(SISTEMA, 'Responda só {"itens": []}')
        self.cliente = ClienteOpenAICompativel(
            f"{URL_OLLAMA}/v1", MODELO, tempo_limite=120, raciocinio="none"
        )

    @modal.method()
    def completar(self, sistema: str, usuario: str) -> str:
        return self.cliente.completar(sistema, usuario)

    @modal.exit()
    def desligar(self) -> None:
        self.ollama.terminate()


class ClienteModal:
    """ClienteLLM que chama o container da IA em vez de um endereço http."""

    def completar(self, sistema: str, usuario: str) -> str:
        from focuss.rag.geracao import ErroGeracao

        try:
            return IA().completar.remote(sistema, usuario)
        except modal.exception.Error as erro:
            raise ErroGeracao("Não foi possível falar com o gerador de cartões.") from erro


@app.function(
    image=imagem_site,
    cpu=1.0,
    memory=2048,
    env={
        "FOCUSS_HTTPS": "1",
        "FOCUSS_DB_URL": "sqlite:////dados/focuss.db",
        "FOCUSS_INDICES": "/dados/indices",
    },
    secrets=[segredos],
    volumes={"/dados": dados},
    max_containers=1,
    scaledown_window=OCIOSO,
    timeout=600,
)
@modal.concurrent(max_inputs=40)
@modal.asgi_app()
def site():
    import os

    from focuss.api.app import criar_app

    # Links de "recuperar senha" usam o endereço público, que o Modal já sabe.
    os.environ.setdefault("FOCUSS_URL_BASE", site.get_web_url() or "")
    return criar_app(cliente_llm=ClienteModal())
