"""Regras de qualidade dos cartões. Os casos ruins vieram de cartões reais gerados."""

import pytest

from focuss.rag.geracao import filtrar
from focuss.rag.qualidade import limpar_resposta, pergunta_valida, resposta_valida, trecho_util

SUMARIO = (
    "Eletrônica Digital Circuitos combinacionais: material de estudo Sumário "
    "1 Circuitos combinacionais 2 1.1 Definição . . . . . . . . . . . 2 1.2 Roteiro de "
    "projeto . . . . . . . . . 2 1.3 Soma de produtos . . . . . . . 2 2.1 Ideia . . . . . 3"
)
CONTEUDO = (
    "Um circuito combinacional é aquele em que as saídas dependem exclusivamente das "
    "combinações atuais das entradas. Não há memória."
)


def test_sumario_nao_serve_para_gerar_cartoes():
    assert not trecho_util(SUMARIO)
    sem_pontilhado = "Sumário 1 Introdução 1.1 Definição 1.2 Roteiro 1.3 Soma 2.1 Ideia 2.2 Mapa"
    assert not trecho_util(sem_pontilhado)
    assert trecho_util(CONTEUDO)
    assert not trecho_util("   Página 3   ")


def test_gabarito_e_lista_de_exercicios_nao_servem():
    gabarito = "Gabarito 1. S = A ⊕ B ⊕ C. 2. S = B. 3. S = C. 4. 1110. 5. 10. 6. b, c, f e g."
    exercicios = (
        "Exercícios 4. Converta o binário 1011 para Gray. 5. Em um codificador com "
        "prioridade 4 para 2, qual é A1A0 com I2 e I1 ativas? 6. Quais segmentos acendem?"
    )
    assert not trecho_util(gabarito)
    assert not trecho_util(exercicios)
    # Texto comum com passos numerados continua valendo.
    roteiro = "Roteiro de projeto 1. Interpretar o problema. 2. Montar a tabela-verdade."
    assert trecho_util(roteiro)


@pytest.mark.parametrize(
    "pergunta",
    [
        "A saída depende do estado anterior?",
        "Agrupando zeros obtém-se S?",
        "Cada célula do mapa corresponde a uma linha da tabela-verdade?",
        "O que é um MUX? Para que serve?",
    ],
)
def test_recusa_pergunta_de_sim_nao_ou_dupla(pergunta):
    assert not pergunta_valida(pergunta)


@pytest.mark.parametrize(
    "pergunta",
    [
        "O que caracteriza um circuito combinacional?",
        "Como agrupar os 1s no mapa de Karnaugh?",
        "Por que o código Gray evita erros?",
        "Explique a soma de produtos.",
        "Dê um exemplo de circuito combinacional.",
    ],
)
def test_aceita_pergunta_aberta(pergunta):
    assert pergunta_valida(pergunta)


def test_limpa_referencia_ao_trecho_e_recusa_sim_nao():
    assert limpar_resposta("Agrupar 1s vizinhos em retângulos. Trecho: 10") == (
        "Agrupar 1s vizinhos em retângulos."
    )
    assert limpar_resposta("Bi = Bi+1 ⊕ Gi [T7]") == "Bi = Bi+1 ⊕ Gi"
    assert limpar_resposta("I3 = 0") == "I3 = 0"  # número legítimo no fim fica
    assert not resposta_valida("Sim, depende.")
    assert resposta_valida("Depende também do estado anterior.")


def test_filtro_descarta_cartoes_ruins_e_limpa_os_bons():
    trechos = {7: CONTEUDO}
    brutos = [
        {"trecho": 7, "pergunta": "O que caracteriza um circuito combinacional?",
         "resposta": "As saídas dependem exclusivamente das combinações atuais. Trecho: 7"},
        {"trecho": 7, "pergunta": "Há memória no circuito?", "resposta": "Não há memória."},
    ]
    r = filtrar(brutos, trechos, quantidade=5)
    assert [c.resposta for c in r.cartoes] == [
        "As saídas dependem exclusivamente das combinações atuais."
    ]
    assert r.descartados == 1


def test_barra_de_negacao_perdida_deixa_cartao_ambiguo():
    from focuss.rag.qualidade import sem_barra_perdida

    assert not sem_barra_perdida("ABC + ABC = AB(C + C) = AB")
    assert not sem_barra_perdida("a soma dos mintermos ABC, ABC, ABC e ABC")
    assert sem_barra_perdida("S = AB + AC + BC")
    assert sem_barra_perdida("Um MUX 4 para 1 e um MUX 8 para 1.")


class LLMSequencia:
    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.chamadas = 0

    def completar(self, sistema, usuario):
        self.chamadas += 1
        return self.respostas.pop(0)


def test_tenta_de_novo_uma_vez_quando_o_formato_vem_invalido():
    from focuss.rag.geracao import TrechoParaGerar, gerar_cartoes

    bom = (
        '{"cartoes": [{"trecho": 7, "pergunta": "O que caracteriza um circuito '
        'combinacional?", "resposta": "As saídas dependem das combinações atuais das entradas."}]}'
    )
    llm = LLMSequencia("Desculpe, não consegui.", bom)
    r = gerar_cartoes(llm, [TrechoParaGerar(7, CONTEUDO)], quantidade=3)
    assert (llm.chamadas, len(r.cartoes)) == (2, 1)
