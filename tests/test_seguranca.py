"""Uma prova para cada falha achada na varredura de segurança de 13/12/2026."""

import time
import zlib
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from focuss.api import protecao
from focuss.api.app import criar_app
from focuss.rag.extracao_pdf import MAXIMO_PAGINAS, PdfGrandeDemais, PdfInvalido
from focuss.rag.leitor_pdf import extrair_isolado
from focuss.servicos.limites import Limite, Ocupado, Vagas

SENHA = "senha-forte"
TEXTO = "Fotossintese converte luz em energia quimica nas plantas verdes."


class LLMVazio:
    def completar(self, sistema, usuario):
        return '{"itens": [], "cartoes": []}'


class CarteiroFalso:
    def enviar(self, para, assunto, texto):
        self.token = texto.split("#/redefinir/")[1].split()[0]


class Relogio:
    momento = datetime(2026, 12, 13, 15, 0, tzinfo=UTC)

    def __call__(self):
        return self.momento


@pytest.fixture
def relogio():
    return Relogio()


@pytest.fixture
def carteiro():
    return CarteiroFalso()


@pytest.fixture
def app(motor, relogio, carteiro):
    return criar_app(
        "sqlite://",
        chave_secreta="t",
        motor_busca=motor,
        relogio=relogio,
        carteiro=carteiro,
        cliente_llm=LLMVazio(),
    )


def _conta(app, email="ana@ex.com", nome="Ana"):
    c = TestClient(app)
    r = c.post("/api/cadastro", json={"nome": nome, "email": email, "senha": SENHA})
    assert r.status_code == 201, r.text
    return c


def _com_cookie(app, cookie):
    c = TestClient(app)
    c.cookies.set("session", cookie)
    return c


# ---------- sessões ----------


def test_cookie_de_conta_excluida_nao_abre_a_conta_seguinte(app):
    ana = _conta(app)
    antigo = ana.cookies["session"]
    assert ana.post("/api/eu/excluir", json={"senha": SENHA}).status_code == 204
    _conta(app, "bia@ex.com", "Bia")  # o SQLite reaproveita o id da Ana
    assert _com_cookie(app, antigo).get("/api/eu").status_code == 401


def test_trocar_a_senha_derruba_todos_os_logins(app, carteiro):
    ana = _conta(app)
    copia = _com_cookie(app, ana.cookies["session"])
    assert copia.get("/api/eu").status_code == 200
    ana.post("/api/senha/esqueci", json={"email": "ana@ex.com"})
    nova = {"token": carteiro.token, "senha": "outra-senha-9"}
    assert TestClient(app).post("/api/senha/redefinir", json=nova).status_code == 204
    assert copia.get("/api/eu").status_code == 401
    assert ana.get("/api/eu").status_code == 401


def test_sair_invalida_a_copia_do_cookie_mas_nao_o_outro_aparelho(app):
    ana = _conta(app)
    copia = _com_cookie(app, ana.cookies["session"])
    celular = TestClient(app)
    celular.post("/api/login", json={"email": "ana@ex.com", "senha": SENHA})
    ana.post("/api/logout")
    assert copia.get("/api/eu").status_code == 401
    assert celular.get("/api/eu").status_code == 200


def test_login_vence_no_servidor(app, relogio):
    ana = _conta(app)
    relogio.momento += timedelta(days=14)
    assert ana.get("/api/eu").status_code == 401


# ---------- PDFs hostis ----------


def _pdf_bomba(megas):
    """Poucos KB que, descompactados, viram `megas` MB de comandos para interpretar."""
    fluxo = zlib.compress(b"BT /F1 12 Tf (texto) Tj ET\n" * (megas * 1024 * 1024 // 27), 9)
    objetos = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[4 0 R]/Count 1>>",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</Type/Page/Parent 2 0 R/Resources<</Font<</F1 3 0 R>>>>/Contents 5 0 R>>",
        b"<</Length %d/Filter/FlateDecode>>stream\n" % len(fluxo) + fluxo + b"\nendstream",
    ]
    saida, posicoes = bytearray(b"%PDF-1.4\n"), []
    for i, objeto in enumerate(objetos, 1):
        posicoes.append(len(saida))
        saida += b"%d 0 obj\n" % i + objeto + b"\nendobj\n"
    inicio = len(saida)
    saida += b"xref\n0 6\n0000000000 65535 f \n"
    saida += b"".join(b"%010d 00000 n \n" % p for p in posicoes)
    return bytes(saida + b"trailer\n<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % inicio)


def test_pdf_bomba_e_interrompido():
    bomba = _pdf_bomba(40)
    assert len(bomba) < 200_000
    inicio = time.monotonic()
    with pytest.raises(PdfInvalido, match="demora demais"):
        extrair_isolado(bomba, tempo_maximo=3)
    assert time.monotonic() - inicio < 15


def test_pdf_com_paginas_em_ciclo_da_mensagem_e_nao_erro_500(app, pdf):
    ciclo = pdf(TEXTO).replace(b"/Kids [4 0 R]", b"/Kids [2 0 R]")
    r = _conta(app).post("/api/documentos", files={"arquivo": ("c.pdf", ciclo, "application/pdf")})
    assert r.status_code == 422 and "corrompido" in r.json()["detail"]


def test_pdf_com_paginas_demais_e_recusado(pdf):
    with pytest.raises(PdfGrandeDemais, match=str(MAXIMO_PAGINAS)):
        extrair_isolado(pdf(*[TEXTO] * (MAXIMO_PAGINAS + 1)))


def test_leitura_isolada_preserva_acentos(pdf):
    texto = "Revisão espaçada ajuda na memorização de conteúdo."
    assert extrair_isolado(pdf(texto)).paginas[0].texto == texto


# ---------- limites de uso ----------


def test_limite_de_geracoes_por_conta(app, pdf):
    ana = _conta(app)
    arquivo = {"arquivo": ("a.pdf", pdf(*[TEXTO] * 4), "application/pdf")}
    doc = ana.post("/api/documentos", files=arquivo).json()["id"]
    codigos = [ana.post(f"/api/documentos/{doc}/gerar", json={}).status_code for _ in range(31)]
    assert codigos == [201] * 30 + [429]


def test_limite_de_cadastros_e_de_procura_de_emails(app):
    _conta(app)
    repetido = {"nome": "X", "email": "ana@ex.com", "senha": SENHA}
    c = TestClient(app)
    codigos = [c.post("/api/cadastro", json=repetido).status_code for _ in range(21)]
    assert codigos == [400] * 20 + [429]


def test_errar_a_senha_de_outro_endereco_nao_tranca_o_dono(app):
    _conta(app)
    atacante = TestClient(app, client=("10.0.0.9", 1))
    errada = {"email": "ana@ex.com", "senha": "errada!!"}
    assert [atacante.post("/api/login", json=errada).status_code for _ in range(11)][-1] == 429
    dono = TestClient(app, client=("10.0.0.1", 1))
    assert dono.post("/api/login", json={**errada, "senha": SENHA}).status_code == 200


def test_senha_errada_ao_excluir_a_conta_tambem_tem_limite(app):
    ana = _conta(app)
    codigos = [ana.post("/api/eu/excluir", json={"senha": "x"}).status_code for _ in range(11)]
    assert codigos == [403] * 10 + [429]


def test_vagas_uma_por_conta_e_liberadas_no_fim():
    vagas = Vagas(2)
    with vagas.ocupar(1):
        with pytest.raises(Ocupado), vagas.ocupar(1):
            pass
        with vagas.ocupar(2), pytest.raises(Ocupado), vagas.ocupar(3):
            pass
    with vagas.ocupar(3):
        pass


def test_limite_esquece_depois_da_janela():
    limite, agora = Limite(1, timedelta(minutes=5)), Relogio.momento
    assert limite.permitir("a", agora) and not limite.permitir("a", agora)
    assert limite.permitir("a", agora + timedelta(minutes=5))


@pytest.mark.parametrize("nome", ["N" * 81, "Ana\x00", "   "])
def test_nome_invalido_e_recusado(app, nome):
    r = TestClient(app).post(
        "/api/cadastro", json={"nome": nome, "email": "a@ex.com", "senha": SENHA}
    )
    assert r.status_code == 400


def test_pedido_gigante_e_recusado(app, monkeypatch):
    c = TestClient(app)
    grande = {"nome": "N" * 100_000, "email": "a@ex.com", "senha": SENHA}
    assert c.post("/api/cadastro", json=grande).status_code == 413

    def em_pedacos():  # sem Content-Length
        for _ in range(100):
            yield b" " * 1024

    tipo = {"Content-Type": "application/json"}
    r = c.post("/api/cadastro", content=em_pedacos(), headers=tipo)
    assert r.status_code in (400, 413)
    monkeypatch.setattr(protecao, "MAXIMO_ENVIO", 1000)
    r = _conta(app).post("/api/documentos", files={"arquivo": ("a.pdf", b"%PDF-" + b"x" * 2000)})
    assert r.status_code == 413


# ---------- navegador ----------


def test_cabecalhos_de_seguranca(app):
    r = TestClient(app).get("/")
    assert "script-src 'self';" in r.headers["content-security-policy"]
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "<script>" not in r.text  # script embutido seria bloqueado pela CSP
    assert TestClient(app).get("/api/eu").headers["cache-control"] == "no-store"


def test_documentacao_da_api_so_em_desenvolvimento(app, motor, monkeypatch):
    assert TestClient(app).get("/docs").status_code == 200
    monkeypatch.setenv("FOCUSS_HTTPS", "1")
    publico = TestClient(criar_app("sqlite://", chave_secreta="t", motor_busca=motor))
    assert [publico.get(p).status_code for p in ("/docs", "/redoc", "/openapi.json")] == [404] * 3
    assert "strict-transport-security" in publico.get("/").headers


def test_pagina_inicial_e_fontes_sao_servidas_pelo_proprio_site(app):
    c = TestClient(app)
    for arquivo in ("inicio.js", "inicio.css", "gabarito.woff2", "atkinson.woff2", "baixar.svg"):
        assert c.get(f"/{arquivo}").status_code == 200, arquivo
    assert "http" not in c.get("/inicio.css").text  # nada de fora: a CSP bloquearia
