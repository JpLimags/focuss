from focuss.rag.fidelidade import cobertura, palavras_importantes, resposta_fiel

TRECHO = "As mitocôndrias produzem energia na forma de ATP pela respiração celular."


def test_ignora_acentos_plural_e_palavras_vazias():
    assert palavras_importantes("As Mitocôndrias para") == {"mitoc"}


def test_resposta_tirada_do_trecho_e_fiel():
    assert resposta_fiel("A mitocôndria produz ATP.", TRECHO)
    assert resposta_fiel("Pela respiração celular", TRECHO)


def test_resposta_inventada_nao_e_fiel():
    assert not resposta_fiel("O complexo de Golgi empacota proteínas.", TRECHO)
    assert cobertura("", TRECHO) == 0.0


def test_numeros_contam():
    assert resposta_fiel("Em 1890.", "O processo foi descrito em 1890 por Altmann.")
    assert not resposta_fiel("Em 1950.", "O processo foi descrito em 1890 por Altmann.")


def test_siglas_curtas_contam():
    assert resposta_fiel("ATP", TRECHO)
    assert not resposta_fiel("DNA", TRECHO)
