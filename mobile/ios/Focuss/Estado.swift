import Foundation
import Observation

/// Estado global do app: quem está logado. As telas buscam o resto na API.
@Observable
@MainActor
final class Estado {
    var usuario: Usuario?
    var carregando = true
    let api: Cliente

    init(api: Cliente = .padrao) {
        self.api = api
    }

    func iniciar() async {
        do {
            let eu: Usuario = try await api.json("GET", "/api/eu")
            usuario = eu
        } catch {
            usuario = nil
        }
        carregando = false
    }

    func entrar(email: String, senha: String) async throws {
        let eu: Usuario = try await api.json("POST", "/api/login", ["email": email, "senha": senha])
        usuario = eu
    }

    func cadastrar(nome: String, email: String, senha: String) async throws {
        let eu: Usuario = try await api.json(
            "POST", "/api/cadastro", ["nome": nome, "email": email, "senha": senha]
        )
        usuario = eu
    }

    func pedirNovaSenha(email: String) async throws {
        try await api.semResposta("POST", "/api/senha/esqueci", ["email": email])
    }

    func atualizarUsuario() async {
        if let eu: Usuario = try? await api.json("GET", "/api/eu") {
            usuario = eu
        }
    }

    func definirModoFoco(_ ligado: Bool) async throws {
        let eu: Usuario = try await api.json("PATCH", "/api/eu", ["modo_foco": ligado])
        usuario = eu
    }

    func sair() async {
        try? await api.semResposta("POST", "/api/logout")
        api.esquecerSessao()
        usuario = nil
    }

    func contaExcluida() {
        api.esquecerSessao()
        usuario = nil
    }

    /// Mensagem para a tela. Se a sessão expirou (401), volta para o login.
    func mensagem(_ erro: Error) -> String {
        if let erroApi = erro as? ErroApi, erroApi.status == 401 {
            usuario = nil
        }
        return erro.localizedDescription
    }
}
