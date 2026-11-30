from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, status

from focuss.api.dependencias import CHAVE_USUARIO, Agora, Banco, Logado, Motor
from focuss.api.esquemas import (
    DadosCadastro,
    DadosEsqueci,
    DadosExclusao,
    DadosLogin,
    DadosPreferencias,
    DadosRedefinir,
    ResumoExclusao,
    UsuarioSaida,
)
from focuss.servicos.contas import (
    ErroCadastro,
    autenticar,
    cadastrar,
    definir_modo_foco,
    excluir_conta,
)
from focuss.servicos.email import texto_redefinicao
from focuss.servicos.progresso import resumo_para_exclusao
from focuss.servicos.senha import pedir_redefinicao, redefinir_senha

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


@router.post("/senha/esqueci", status_code=status.HTTP_202_ACCEPTED)
def rota_esqueci_senha(
    dados: DadosEsqueci, request: Request, tarefas: BackgroundTasks, sessao: Banco, agora: Agora
) -> dict[str, str]:
    """Envia o link de redefinição (RF02). A resposta é igual com ou sem conta no e-mail."""
    pedido = pedir_redefinicao(sessao, dados.email, agora)
    if pedido is not None:
        sessao.commit()  # o token precisa estar gravado antes de o e-mail sair
        usuario, token = pedido
        link = f"{request.app.state.url_base}/#/redefinir/{token}"
        tarefas.add_task(
            request.app.state.carteiro.enviar,
            usuario.email,
            "Focuss: redefinir sua senha",
            texto_redefinicao(usuario.nome, link),
        )
    return {
        "mensagem": "Se houver uma conta com esse e-mail, enviamos um link para criar uma "
        "senha nova. Confira também a caixa de spam."
    }


@router.post("/senha/redefinir", status_code=status.HTTP_204_NO_CONTENT)
def rota_redefinir_senha(dados: DadosRedefinir, request: Request, sessao: Banco, agora: Agora):
    try:
        redefinir_senha(sessao, dados.token, dados.senha, agora)
    except ErroCadastro as erro:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(erro)) from erro
    request.session.clear()


@router.get("/eu")
def rota_eu(usuario: Logado) -> UsuarioSaida:
    return UsuarioSaida.de(usuario)


@router.patch("/eu")
def rota_preferencias(dados: DadosPreferencias, usuario: Logado) -> UsuarioSaida:
    """Liga ou desliga o modo foco (RF34)."""
    return UsuarioSaida.de(definir_modo_foco(usuario, dados.modo_foco))


@router.get("/eu/exclusao")
def rota_resumo_exclusao(usuario: Logado, sessao: Banco) -> ResumoExclusao:
    """O que será apagado, para a tela de confirmação (RF03)."""
    return ResumoExclusao(**resumo_para_exclusao(sessao, usuario))


@router.post("/eu/excluir", status_code=status.HTTP_204_NO_CONTENT)
def rota_excluir_conta(
    dados: DadosExclusao, request: Request, usuario: Logado, sessao: Banco, motor: Motor
) -> None:
    """Apaga a conta, os dados no banco e os índices FAISS de cada documento (RF03)."""
    try:
        documentos = excluir_conta(sessao, usuario, dados.senha)
    except ErroCadastro as erro:
        raise HTTPException(status.HTTP_403_FORBIDDEN, str(erro)) from erro
    sessao.commit()  # só apaga os índices depois que o banco confirmou a exclusão
    for documento_id in documentos:
        motor.remover(documento_id)
    request.session.clear()
