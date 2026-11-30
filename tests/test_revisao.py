from datetime import date, datetime, timedelta, timezone

import pytest

from focuss.core.sm2 import Botao
from focuss.servicos import cartoes, revisao
from focuss.servicos.cartoes import ErroCartao
from focuss.servicos.contas import cadastrar
from focuss.servicos.documentos import enviar_documento

HOJE = date(2026, 11, 9)
INICIO = datetime(2026, 11, 9, 14, 0, tzinfo=timezone.utc)


@pytest.fixture
def ana(sessao):
    return cadastrar(sessao, "Ana", "ana@ex.com", "senha-forte")


def _cartoes(sessao, ana, pdf, n, aprovar=True, hoje=HOJE):
    doc, _ = enviar_documento(sessao, ana, "bio.pdf", pdf("A mitocondria produz ATP na celula."))
    criados = [
        cartoes.criar_rascunho(sessao, doc.trechos[0], f"Pergunta {i}?", "Resposta.")
        for i in range(n)
    ]
    if aprovar:
        for c in criados:
            cartoes.aprovar(sessao, ana, c.id, hoje)
    return criados


def test_hoje_so_mostra_aprovados_vencidos(sessao, ana, pdf):
    _cartoes(sessao, ana, pdf, 2)
    _cartoes(sessao, ana, pdf, 1, aprovar=False)
    _cartoes(sessao, ana, pdf, 1, hoje=HOJE + timedelta(days=3))
    assert revisao.contar_para_hoje(sessao, ana, HOJE) == 2
    assert len(revisao.cartoes_para_hoje(sessao, ana, HOJE)) == 2


def test_limite_da_sessao_e_mais_atrasados_primeiro(sessao, ana, pdf):
    novos = _cartoes(sessao, ana, pdf, 3)
    antigo = _cartoes(sessao, ana, pdf, 1, hoje=HOJE - timedelta(days=5))[0]
    lista = revisao.cartoes_para_hoje(sessao, ana, HOJE, limite=2)
    assert [c.id for c in lista] == [antigo.id, novos[0].id]


def test_responder_aplica_sm2_xp_e_sequencia(sessao, ana, pdf):
    c = _cartoes(sessao, ana, pdf, 1)[0]
    r = revisao.responder(sessao, ana, c.id, Botao.BOM, HOJE)
    assert r.contou
    assert r.xp_ganho == 8
    assert r.proxima_revisao == HOJE + timedelta(days=1)
    assert (ana.perfil.xp_total, ana.perfil.sequencia) == (8, 1)
    assert revisao.contar_para_hoje(sessao, ana, HOJE) == 0
    assert c.respostas[0].botao is Botao.BOM


def test_responder_de_novo_no_mesmo_dia_nao_da_xp_nem_muda_agenda(sessao, ana, pdf):
    c = _cartoes(sessao, ana, pdf, 1)[0]
    revisao.responder(sessao, ana, c.id, Botao.FACIL, HOJE)
    agenda = c.agendamento.para_dominio()
    r = revisao.responder(sessao, ana, c.id, Botao.FACIL, HOJE)
    assert (r.contou, r.xp_ganho) == (False, 0)
    assert c.agendamento.para_dominio() == agenda
    assert ana.perfil.xp_total == 10
    assert len(c.respostas) == 2


def test_rascunho_nao_pode_ser_revisado(sessao, ana, pdf):
    c = _cartoes(sessao, ana, pdf, 1, aprovar=False)[0]
    with pytest.raises(ErroCartao, match="Aprove"):
        revisao.responder(sessao, ana, c.id, Botao.BOM, HOJE)


def test_sequencia_em_dias_seguidos(sessao, ana, pdf):
    a, b = _cartoes(sessao, ana, pdf, 2)
    revisao.responder(sessao, ana, a.id, Botao.ERREI, HOJE)
    amanha = HOJE + timedelta(days=1)
    r = revisao.responder(sessao, ana, a.id, Botao.BOM, amanha)
    assert r.sequencia == 2


def test_sobe_de_nivel(sessao, ana, pdf):
    ana.perfil.xp_total = 95
    c = _cartoes(sessao, ana, pdf, 1)[0]
    r = revisao.responder(sessao, ana, c.id, Botao.FACIL, HOJE)
    assert (r.nivel, r.subiu_de_nivel) == (2, True)


def test_resumo_e_sugestao_de_pausa(sessao, ana, pdf):
    lista = _cartoes(sessao, ana, pdf, 16)
    ultimo = None
    for i, c in enumerate(lista[:15]):
        botao = Botao.ERREI if i == 0 else Botao.BOM
        agora = INICIO + timedelta(minutes=i * 0.5)
        ultimo = revisao.responder(sessao, ana, c.id, botao, HOJE, INICIO, agora)
    assert ultimo.sugerir_pausa  # 15 cartões

    resumo = revisao.resumo_da_sessao(sessao, ana, INICIO, INICIO + timedelta(minutes=8), HOJE)
    assert (resumo.respondidos, resumo.acertos, resumo.restantes) == (15, 14, 1)
    assert resumo.xp_ganho == 2 + 14 * 8
    assert resumo.minutos == 8


def test_resumo_ignora_respostas_antes_da_sessao(sessao, ana, pdf):
    a, b = _cartoes(sessao, ana, pdf, 2)
    revisao.responder(sessao, ana, a.id, Botao.BOM, HOJE, agora=INICIO - timedelta(hours=1))
    revisao.responder(sessao, ana, b.id, Botao.BOM, HOJE, INICIO, INICIO + timedelta(minutes=1))
    resumo = revisao.resumo_da_sessao(sessao, ana, INICIO, INICIO + timedelta(minutes=2), HOJE)
    assert resumo.respondidos == 1
