from fastapi import APIRouter, HTTPException, Request, status

from focuss.api.dependencias import CHAVE_USUARIO, Banco, Logado
from focuss.api.esquemas import DadosCadastro, DadosLogin, UsuarioSaida
from focuss.servicos.contas import ErroCadastro, autenticar, cadastrar

router = APIRouter(prefix="/api", tags=["contas"])


@router.post("/cadastro", status_code=status.HTTP_201_CREATED)
def rota_cadastro(dados: DadosCadastro, request: Request, sessao: Banco) -> UsuarioSaida:
    try:
        usuario = cadastrar(sessao, dados.nome, dados.email, dados.senha)
    except ErroCadastro as erro:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from erro
    request.session[CHAVE_USUARIO] = usuario.id
    return UsuarioSaida.de(usuario)


@router.post("/login")
def rota_login(dados: DadosLogin, request: Request, sessao: Banco) -> UsuarioSaida:
    usuario = autenticar(sessao, dados.email, dados.senha)
    if usuario is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou senha incorretos.")
    request.session.clear()
    request.session[CHAVE_USUARIO] = usuario.id
    return UsuarioSaida.de(usuario)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def rota_logout(request: Request) -> None:
    request.session.clear()


@router.get("/eu")
def rota_eu(usuario: Logado) -> UsuarioSaida:
    return UsuarioSaida.de(usuario)
