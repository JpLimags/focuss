from datetime import date

import pytest

from focuss.dados.modelos import StatusCartao, Usuario
from focuss.servicos import cartoes
from focuss.servicos.cartoes import ErroCartao, NaoEncontrado
from focuss.servicos.documentos import enviar_documento

HOJE = date(2026, 11, 9)


@pytest.fixture
def ana_e_trecho(sessao, pdf):
    ana = Usuario(nome="Ana", email="ana@ex.com", senha_hash="x")
    sessao.add(ana)
    doc, _ = enviar_documento(sessao, ana, "bio.pdf", pdf("A mitocondria produz ATP na celula."))
    return ana, doc.trechos[0]


def _outro(sessao):
    bia = Usuario(nome="Bia", email="bia@ex.com", senha_hash="x")
    sessao.add(bia)
    sessao.flush()
    return bia


def test_rascunho_aprovar_editar_excluir(sessao, ana_e_trecho):
    ana, trecho = ana_e_trecho
    c = cartoes.criar_rascunho(sessao, trecho, " O que produz ATP? ", "A mitocondria.")
    assert c.pergunta == "O que produz ATP?"
    assert cartoes.listar(sessao, ana, StatusCartao.RASCUNHO) == [c]

    cartoes.editar(sessao, ana, c.id, "Qual organela produz ATP?", "Mitocondria.")
    cartoes.aprovar(sessao, ana, c.id, HOJE)
    assert c.agendamento.proxima_revisao == HOJE
    assert cartoes.listar(sessao, ana, StatusCartao.RASCUNHO) == []

    cartoes.excluir(sessao, ana, c.id)
    assert cartoes.listar(sessao, ana) == []


def test_campos_vazios_ou_longos(sessao, ana_e_trecho):
    _, trecho = ana_e_trecho
    with pytest.raises(ErroCartao):
        cartoes.criar_rascunho(sessao, trecho, "  ", "R")
    with pytest.raises(ErroCartao):
        cartoes.criar_rascunho(sessao, trecho, "P?", "x" * 1001)


def test_outro_usuario_nao_mexe_no_cartao(sessao, ana_e_trecho):
    _, trecho = ana_e_trecho
    c = cartoes.criar_rascunho(sessao, trecho, "P?", "R")
    bia = _outro(sessao)
    for acao in (
        lambda: cartoes.aprovar(sessao, bia, c.id, HOJE),
        lambda: cartoes.editar(sessao, bia, c.id, "X?", "Y"),
        lambda: cartoes.excluir(sessao, bia, c.id),
        lambda: cartoes.trecho_do_usuario(sessao, bia, trecho.id),
    ):
        with pytest.raises(NaoEncontrado):
            acao()
    assert cartoes.listar(sessao, bia) == []
