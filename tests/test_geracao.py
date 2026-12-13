import json

import httpx
import pytest

from focuss.rag.geracao import (
    ClienteOpenAICompativel,
    ErroGeracao,
    TrechoParaGerar,
    gerar_cartoes,
    interpretar,
    montar_pedido,
)

TRECHOS = [
    TrechoParaGerar(10, "A mitocondria produz energia na forma de ATP."),
    TrechoParaGerar(11, "O cloroplasto realiza a fotossintese usando luz solar."),
]


class LLMFalso:
    def __init__(self, resposta):
        self.resposta = resposta
        self.pedidos = []

    def completar(self, sistema, usuario):
        self.pedidos.append((sistema, usuario))
        return self.resposta


def _json(*cartoes):
    return json.dumps({"cartoes": list(cartoes)})


def test_pedido_leva_so_os_trechos_com_rotulo():
    pedido = montar_pedido(TRECHOS, 3)
    assert "[T10]\nA mitocondria" in pedido
    assert "até 3 flashcards" in pedido


def test_aceita_cartoes_fieis_e_descarta_o_resto():
    llm = LLMFalso(
        _json(
            {"trecho": 10, "pergunta": "O que a mitocondria produz?", "resposta": "Energia, ATP."},
            {"trecho": "T11", "pergunta": "O que faz o cloroplasto?", "resposta": "Fotossintese."},
            {"trecho": 10, "pergunta": "Quem descobriu?", "resposta": "Altmann em 1890."},
            {"trecho": 99, "pergunta": "Trecho inexistente?", "resposta": "ATP."},
            {"trecho": 10, "pergunta": "o que a mitocondria produz?", "resposta": "ATP."},
            {"trecho": 11, "pergunta": "", "resposta": "luz solar"},
        )
    )
    r = gerar_cartoes(llm, TRECHOS, quantidade=5)
    assert [(c.trecho_id, c.resposta) for c in r.cartoes] == [
        (10, "Energia, ATP."),
        (11, "Fotossintese."),
    ]
    assert r.descartados == 4


def test_respeita_quantidade():
    item = {"trecho": 10, "pergunta": "Qual é o item?", "resposta": "ATP"}
    llm = LLMFalso(_json(*[{**item, "pergunta": f"Qual é o item {i}?"} for i in range(8)]))
    assert len(gerar_cartoes(llm, TRECHOS, quantidade=3).cartoes) == 3


@pytest.mark.parametrize(
    "bruto",
    [
        '```json\n{"cartoes": [{"trecho": 10, "pergunta": "Qual?", "resposta": "ATP"}]}\n```',
        'Aqui estão: {"cartoes": [{"trecho": 10, "pergunta": "Qual?", "resposta": "ATP"}]} Fim!',
        '[{"trecho": 10, "pergunta": "Qual?", "resposta": "ATP"}]',
    ],
)
def test_interpreta_formatos_comuns(bruto):
    assert interpretar(bruto)[0]["resposta"] == "ATP"


def test_formato_invalido():
    with pytest.raises(ErroGeracao, match="formato"):
        interpretar("desculpe, não consigo")


def test_sem_trechos_nao_chama_o_llm():
    llm = LLMFalso("")
    assert gerar_cartoes(llm, [], 5).cartoes == []
    assert llm.pedidos == []


def _cliente(responder):
    return ClienteOpenAICompativel(
        "https://llm.exemplo/v1", "modelo-x", "chave-x", transporte=httpx.MockTransport(responder)
    )


def test_cliente_monta_chamada_no_formato_openai():
    vistos = {}

    def responder(request):
        vistos["url"] = str(request.url)
        vistos["auth"] = request.headers["authorization"]
        vistos["corpo"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "oi"}}]})

    assert _cliente(responder).completar("sis", "usu") == "oi"
    assert vistos["url"] == "https://llm.exemplo/v1/chat/completions"
    assert vistos["auth"] == "Bearer chave-x"
    assert vistos["corpo"]["model"] == "modelo-x"
    assert [m["role"] for m in vistos["corpo"]["messages"]] == ["system", "user"]
    assert "reasoning_effort" not in vistos["corpo"]  # só vai quando configurado


def test_cliente_desliga_raciocinio_quando_configurado():
    corpos = []

    def responder(request):
        corpos.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": "oi"}}]})

    cliente = ClienteOpenAICompativel(
        "https://llm.exemplo/v1", "qwen3", transporte=httpx.MockTransport(responder),
        raciocinio="none",
    )
    cliente.completar("s", "u")
    assert corpos[0]["reasoning_effort"] == "none"


@pytest.mark.parametrize(
    ("resposta", "mensagem"),
    [
        (httpx.Response(429), "Limite"),
        (httpx.Response(401), "erro 401"),
        (httpx.Response(200, json={"nada": 1}), "inesperada"),
    ],
)
def test_cliente_erros_viram_mensagem(resposta, mensagem):
    with pytest.raises(ErroGeracao, match=mensagem):
        _cliente(lambda request: resposta).completar("s", "u")


def test_cliente_sem_conexao():
    def falhar(request):
        raise httpx.ConnectError("sem rede")

    with pytest.raises(ErroGeracao, match="Não foi possível"):
        _cliente(falhar).completar("s", "u")


def test_cliente_do_ambiente(monkeypatch):
    from focuss.rag.geracao import cliente_do_ambiente

    monkeypatch.delenv("FOCUSS_LLM_URL", raising=False)
    monkeypatch.delenv("FOCUSS_LLM_MODELO", raising=False)
    assert cliente_do_ambiente() is None
    monkeypatch.setenv("FOCUSS_LLM_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("FOCUSS_LLM_MODELO", "qwen")
    monkeypatch.delenv("FOCUSS_LLM_RACIOCINIO", raising=False)
    assert cliente_do_ambiente().modelo == "qwen"
    assert cliente_do_ambiente().raciocinio is None
    monkeypatch.setenv("FOCUSS_LLM_RACIOCINIO", "none")
    assert cliente_do_ambiente().raciocinio == "none"
