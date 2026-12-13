import Foundation

/// Erro devolvido pela API (ou falta de conexão, com status 0).
struct ErroApi: LocalizedError {
    let status: Int
    let mensagem: String
    var errorDescription: String? { mensagem }
}

/// Fala com a API do Focuss. A sessão é um cookie: o HTTPCookieStorage guarda e
/// reenvia sozinho, inclusive depois de fechar o app.
final class Cliente: @unchecked Sendable {
    let base: URL
    private let sessao: URLSession
    private let decoder: JSONDecoder

    init(base: URL, sessao: URLSession? = nil) {
        self.base = base
        if let sessao {
            self.sessao = sessao
        } else {
            let config = URLSessionConfiguration.default
            config.httpCookieStorage = .shared
            config.httpShouldSetCookies = true
            config.httpCookieAcceptPolicy = .always
            config.timeoutIntervalForRequest = 240  // gerar itens com LLM local pode demorar
            self.sessao = URLSession(configuration: config)
        }
        decoder = JSONDecoder()
        decoder.keyDecodingStrategy = .convertFromSnakeCase
    }

    static let padrao: Cliente = {
        let texto = Bundle.main.object(forInfoDictionaryKey: "FOCUSS_API_URL") as? String
        let url = URL(string: texto ?? "") ?? URL(string: "http://127.0.0.1:8000")!
        return Cliente(base: url)
    }()

    // MARK: - Pedidos

    func json<T: Decodable>(
        _ metodo: String, _ caminho: String, _ corpo: [String: Any]? = nil
    ) async throws -> T {
        let dados = try await pedir(metodo, caminho, corpo)
        return try decodificar(dados)
    }

    func semResposta(_ metodo: String, _ caminho: String, _ corpo: [String: Any]? = nil) async throws {
        _ = try await pedir(metodo, caminho, corpo)
    }

    func enviarPdf(nome: String, conteudo: Data) async throws -> Documento {
        let limite = "focuss-\(UUID().uuidString)"
        var pedido = URLRequest(url: endereco("/api/documentos"))
        pedido.httpMethod = "POST"
        pedido.setValue("multipart/form-data; boundary=\(limite)", forHTTPHeaderField: "Content-Type")
        let nomeSeguro = nome.replacingOccurrences(of: "\"", with: "")
        var corpo = Data()
        corpo.append(Data("--\(limite)\r\n".utf8))
        corpo.append(Data("Content-Disposition: form-data; name=\"arquivo\"; filename=\"\(nomeSeguro)\"\r\n".utf8))
        corpo.append(Data("Content-Type: application/pdf\r\n\r\n".utf8))
        corpo.append(conteudo)
        corpo.append(Data("\r\n--\(limite)--\r\n".utf8))
        pedido.httpBody = corpo
        return try decodificar(try await executar(pedido))
    }

    /// Apaga o cookie local (o servidor já limpa a sessão no /logout).
    func esquecerSessao() {
        let jarra = HTTPCookieStorage.shared
        for cookie in jarra.cookies(for: base) ?? [] {
            jarra.deleteCookie(cookie)
        }
    }

    // MARK: - Interno

    private func endereco(_ caminho: String) -> URL {
        URL(string: caminho, relativeTo: base)!.absoluteURL
    }

    private func pedir(_ metodo: String, _ caminho: String, _ corpo: [String: Any]?) async throws -> Data {
        var pedido = URLRequest(url: endereco(caminho))
        pedido.httpMethod = metodo
        if let corpo {
            pedido.httpBody = try JSONSerialization.data(withJSONObject: corpo)
            pedido.setValue("application/json", forHTTPHeaderField: "Content-Type")
        }
        return try await executar(pedido)
    }

    private func executar(_ pedido: URLRequest) async throws -> Data {
        let dados: Data
        let resposta: URLResponse
        do {
            (dados, resposta) = try await sessao.data(for: pedido)
        } catch {
            throw ErroApi(status: 0, mensagem: "Não consegui falar com o servidor. Confira se ele está ligado.")
        }
        let status = (resposta as? HTTPURLResponse)?.statusCode ?? 0
        guard (200..<300).contains(status) else {
            throw ErroApi(status: status, mensagem: Cliente.mensagem(de: dados, status: status))
        }
        return dados
    }

    private func decodificar<T: Decodable>(_ dados: Data) throws -> T {
        do {
            return try decoder.decode(T.self, from: dados)
        } catch {
            throw ErroApi(status: 0, mensagem: "O servidor respondeu num formato inesperado.")
        }
    }

    /// FastAPI responde {"detail": "texto"} ou, na validação, {"detail": [{"msg": ...}]}.
    static func mensagem(de dados: Data, status: Int) -> String {
        if let objeto = try? JSONSerialization.jsonObject(with: dados) as? [String: Any] {
            if let texto = objeto["detail"] as? String { return texto }
            if let lista = objeto["detail"] as? [[String: Any]],
               let texto = lista.first?["msg"] as? String {
                return texto
            }
        }
        return "Algo deu errado (erro \(status))."
    }
}
