import XCTest
@testable import Focuss

/// Confere que o app entende o JSON da API (mesmos nomes de src/focuss/api/esquemas.py).
final class ModelosTests: XCTestCase {
    private let decoder: JSONDecoder = {
        let d = JSONDecoder()
        d.keyDecodingStrategy = .convertFromSnakeCase
        return d
    }()

    func testUsuario() throws {
        let json = #"{"id":1,"nome":"Ana Souza","email":"a@ex.com","modo_foco":false,"nivel":2,"xp_total":130,"sequencia":3}"#
        let u = try decoder.decode(Usuario.self, from: Data(json.utf8))
        XCTAssertEqual(u.xpTotal, 130)
        XCTAssertEqual(u.primeiroNome, "Ana")
    }

    func testTrilhaEProximaEtapa() throws {
        let json = """
        [{"documento_id":7,"nome_arquivo":"bio.pdf","etapas":[
          {"id":1,"ordem":0,"titulo":"Etapa 1 · página 1","liberada":true,"concluida":true,
           "itens_aprovados":6,"rascunhos":0,"melhor_acertos":5,"melhor_total":6},
          {"id":2,"ordem":1,"titulo":"Etapa 2 · páginas 2 a 3","liberada":true,"concluida":false,
           "itens_aprovados":0,"rascunhos":2,"melhor_acertos":null,"melhor_total":null}
        ]}]
        """
        let trilhas = try decoder.decode([Trilha].self, from: Data(json.utf8))
        XCTAssertEqual(trilhas[0].proxima?.id, 2)
        XCTAssertEqual(trilhas[0].concluidas, 1)
    }

    func testInicioEtapaComOsTresTipos() throws {
        let json = """
        {"tentativa_id":3,"etapa_id":2,"titulo":"Etapa 2","acertos_para_passar":3,"itens":[
          {"id":1,"tipo":"multipla","enunciado":"O que é?","alternativas":["a","b","c","d"]},
          {"id":2,"tipo":"vf","enunciado":"A célula tem núcleo.","alternativas":null},
          {"id":3,"tipo":"lacuna","enunciado":"A ___ produz energia.","alternativas":null}
        ]}
        """
        let inicio = try decoder.decode(InicioEtapa.self, from: Data(json.utf8))
        XCTAssertEqual(inicio.itens.map(\.tipo), [.multipla, .vf, .lacuna])
    }

    func testMensagemDeErroDaApi() {
        let simples = Data(#"{"detail":"E-mail ou senha incorretos."}"#.utf8)
        XCTAssertEqual(Cliente.mensagem(de: simples, status: 400), "E-mail ou senha incorretos.")
        let validacao = Data(#"{"detail":[{"msg":"Field required"}]}"#.utf8)
        XCTAssertEqual(Cliente.mensagem(de: validacao, status: 422), "Field required")
        XCTAssertEqual(Cliente.mensagem(de: Data(), status: 500), "Algo deu errado (erro 500).")
    }
}
