from focuss.rag.aquecer import aquecer
from focuss.rag.geracao import ErroGeracao


class LLMInstavel:
    def __init__(self, *falhas):
        self.falhas = list(falhas)
        self.pedidos = 0

    def completar(self, sistema, usuario):
        self.pedidos += 1
        if self.falhas and self.falhas.pop(0):
            raise ErroGeracao("fora do ar")
        return "{}"


def test_aquece_com_duas_respostas_seguidas():
    llm = LLMInstavel()
    assert aquecer(llm, espera=0) and llm.pedidos == 2


def test_falha_no_meio_tenta_de_novo():
    llm = LLMInstavel(False, True)
    assert aquecer(llm, espera=0) and llm.pedidos == 4


def test_desiste_se_a_ia_nao_responde():
    assert not aquecer(LLMInstavel(True, True, True, True), espera=0)
