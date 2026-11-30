"""Rascunhos de flashcards: criar, listar, editar, aprovar, excluir (RF09-10)."""

from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, status

from focuss.api.dependencias import Banco, Hoje, Logado
from focuss.api.esquemas import CartaoSaida, DadosCartao
from focuss.dados.modelos import StatusCartao
from focuss.servicos import cartoes
from focuss.servicos.cartoes import ErroCartao, NaoEncontrado

router = APIRouter(prefix="/api", tags=["cartões"])


def _erro_http(erro: ErroCartao) -> HTTPException:
    codigo = status.HTTP_404_NOT_FOUND if isinstance(erro, NaoEncontrado) else 400
    return HTTPException(codigo, str(erro))


@router.post("/trechos/{trecho_id}/cartoes", status_code=status.HTTP_201_CREATED)
def rota_criar_manual(
    trecho_id: int, dados: DadosCartao, usuario: Logado, sessao: Banco
) -> CartaoSaida:
    """Cria um rascunho à mão a partir de um trecho (o gerador automático usa o mesmo caminho)."""
    try:
        trecho = cartoes.trecho_do_usuario(sessao, usuario, trecho_id)
        return CartaoSaida.de(
            cartoes.criar_rascunho(sessao, trecho, dados.pergunta, dados.resposta)
        )
    except ErroCartao as erro:
        raise _erro_http(erro) from erro


@router.get("/cartoes")
def rota_listar(
    usuario: Logado,
    sessao: Banco,
    status_cartao: Annotated[Literal["rascunho", "aprovado"] | None, Query(alias="status")] = None,
    documento_id: int | None = None,
) -> list[CartaoSaida]:
    filtro = StatusCartao(status_cartao) if status_cartao else None
    return [CartaoSaida.de(c) for c in cartoes.listar(sessao, usuario, filtro, documento_id)]


@router.patch("/cartoes/{cartao_id}")
def rota_editar(cartao_id: int, dados: DadosCartao, usuario: Logado, sessao: Banco) -> CartaoSaida:
    try:
        cartao = cartoes.editar(sessao, usuario, cartao_id, dados.pergunta, dados.resposta)
    except ErroCartao as erro:
        raise _erro_http(erro) from erro
    return CartaoSaida.de(cartao)


@router.post("/cartoes/{cartao_id}/aprovar")
def rota_aprovar(cartao_id: int, usuario: Logado, sessao: Banco, hoje: Hoje) -> CartaoSaida:
    try:
        return CartaoSaida.de(cartoes.aprovar(sessao, usuario, cartao_id, hoje))
    except ErroCartao as erro:
        raise _erro_http(erro) from erro


@router.delete("/cartoes/{cartao_id}", status_code=status.HTTP_204_NO_CONTENT)
def rota_excluir(cartao_id: int, usuario: Logado, sessao: Banco) -> None:
    try:
        cartoes.excluir(sessao, usuario, cartao_id)
    except ErroCartao as erro:
        raise _erro_http(erro) from erro
