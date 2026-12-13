import SwiftUI
import UniformTypeIdentifiers

/// Enviar PDFs e gerar cartões a partir deles (W04).
struct MateriaisView: View {
    @Environment(Estado.self) private var estado
    @State private var documentos: [Documento]?
    @State private var erro: String?
    @State private var aviso: String?
    @State private var escolhendo = false
    @State private var enviando = false

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if let erro { Faixa(texto: erro) }
                    if let aviso { Faixa(texto: aviso, erro: false) }

                    Button {
                        escolhendo = true
                    } label: {
                        if enviando {
                            HStack { ProgressView().tint(.white); Text("Lendo o PDF…") }
                        } else {
                            Label("Enviar PDF", systemImage: "arrow.up.doc.fill")
                        }
                    }
                    .buttonStyle(BotaoPrincipal())
                    .disabled(enviando)

                    if let documentos {
                        if documentos.isEmpty {
                            Text("Nenhum material ainda. Envie o PDF de uma aula ou apostila.")
                                .foregroundStyle(Tema.suave)
                                .caixa()
                        }
                        ForEach(documentos) { doc in
                            NavigationLink {
                                DocumentoView(documento: doc)
                            } label: {
                                linha(doc)
                            }
                        }
                    } else if erro == nil {
                        ProgressView().frame(maxWidth: .infinity).padding(.top, 40)
                    }
                }
                .padding(16)
            }
            .background(Tema.fundo)
            .navigationTitle("Materiais")
            .toolbar {
                NavigationLink {
                    RascunhosView()
                } label: {
                    Label("Rascunhos", systemImage: "tray.full")
                }
            }
            .refreshable { await carregar() }
            .task { await carregar() }
            .fileImporter(isPresented: $escolhendo, allowedContentTypes: [.pdf]) { resultado in
                if case .success(let url) = resultado {
                    Task { await enviar(url) }
                }
            }
        }
    }

    private func linha(_ doc: Documento) -> some View {
        HStack(spacing: 12) {
            Image(systemName: "doc.text.fill")
                .font(.title2)
                .foregroundStyle(Tema.roxo)
            VStack(alignment: .leading, spacing: 2) {
                Text(doc.nomeArquivo).font(.subheadline.weight(.semibold)).foregroundStyle(Tema.texto)
                Text("\(plural(doc.numPaginas, "página", "páginas")) · \(plural(doc.numTrechos, "trecho", "trechos"))")
                    .font(.caption)
                    .foregroundStyle(Tema.suave)
            }
            Spacer()
            Image(systemName: "chevron.right").foregroundStyle(Tema.suave)
        }
        .caixa()
    }

    private func carregar() async {
        do {
            documentos = try await estado.api.json("GET", "/api/documentos")
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func enviar(_ url: URL) async {
        erro = nil
        aviso = nil
        enviando = true
        defer { enviando = false }
        let acesso = url.startAccessingSecurityScopedResource()
        defer { if acesso { url.stopAccessingSecurityScopedResource() } }
        do {
            let conteudo = try Data(contentsOf: url)
            let doc = try await estado.api.enviarPdf(nome: url.lastPathComponent, conteudo: conteudo)
            var texto = "Material pronto: \(doc.nomeArquivo)."
            if !doc.paginasSemTexto.isEmpty {
                let paginas = doc.paginasSemTexto.map(String.init).joined(separator: ", ")
                texto += " Algumas páginas não têm texto (imagem escaneada?): \(paginas)."
            }
            aviso = texto
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }
}

/// Um material: gerar cartões (com tópico opcional) e ir para a trilha.
struct DocumentoView: View {
    let documento: Documento

    @Environment(Estado.self) private var estado
    @State private var topico = ""
    @State private var gerando = false
    @State private var erro: String?
    @State private var aviso: String?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if let erro { Faixa(texto: erro) }
                if let aviso { Faixa(texto: aviso, erro: false) }

                VStack(alignment: .leading, spacing: 12) {
                    Text("Gerar cartões").font(.headline)
                    Text("A IA cria perguntas usando só o texto deste PDF. Você confere antes de estudar.")
                        .font(.subheadline)
                        .foregroundStyle(Tema.suave)
                    TextField("Tópico (opcional), ex.: mapa de Karnaugh", text: $topico)
                        .padding(14)
                        .background(Tema.fundo, in: RoundedRectangle(cornerRadius: 14))
                    Button {
                        Task { await gerar() }
                    } label: {
                        if gerando {
                            HStack { ProgressView().tint(.white); Text("Gerando… pode levar um minuto") }
                        } else {
                            Text("Gerar 5 cartões")
                        }
                    }
                    .buttonStyle(BotaoPrincipal())
                    .disabled(gerando)
                    NavigationLink("Ver rascunhos para aprovar") { RascunhosView() }
                        .font(.subheadline.weight(.semibold))
                }
                .caixa()

                VStack(alignment: .leading, spacing: 8) {
                    Text("Trilha de conhecimento").font(.headline)
                    Text("Responda itens de múltipla escolha, verdadeiro ou falso e lacuna, etapa por etapa. "
                        + "Abra a aba Trilha para montar e jogar.")
                        .font(.subheadline)
                        .foregroundStyle(Tema.suave)
                }
                .caixa()
            }
            .padding(16)
        }
        .background(Tema.fundo)
        .navigationTitle(documento.nomeArquivo)
        .navigationBarTitleDisplayMode(.inline)
    }

    private func gerar() async {
        gerando = true
        erro = nil
        aviso = nil
        defer { gerando = false }
        var corpo: [String: Any] = ["quantidade": 5]
        let t = topico.trimmingCharacters(in: .whitespaces)
        if !t.isEmpty { corpo["topico"] = t }
        do {
            let r: GeracaoCartoes = try await estado.api.json(
                "POST", "/api/documentos/\(documento.id)/gerar", corpo
            )
            var texto = "\(plural(r.rascunhos.count, "rascunho novo", "rascunhos novos")). Aprove em Rascunhos."
            if r.descartados > 0 {
                texto += " \(plural(r.descartados, "cartão foi descartado", "cartões foram descartados")) por não seguir o material."
            }
            aviso = texto
        } catch {
            erro = estado.mensagem(error)
        }
    }
}

/// Cartões gerados esperando aprovação (RF09).
struct RascunhosView: View {
    @Environment(Estado.self) private var estado
    @State private var cartoes: [Cartao]?
    @State private var erro: String?
    @State private var editando: Cartao?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 16) {
                if let erro { Faixa(texto: erro) }
                if let cartoes {
                    if cartoes.isEmpty {
                        Text("Nenhum rascunho. Gere cartões a partir de um material.")
                            .foregroundStyle(Tema.suave)
                            .caixa()
                    } else {
                        Button("Aprovar todos") { Task { await aprovarTodos() } }
                            .buttonStyle(BotaoClaro())
                    }
                    ForEach(cartoes) { cartao in
                        VStack(alignment: .leading, spacing: 10) {
                            Text(cartao.pergunta).font(.body.weight(.semibold))
                            Text(cartao.resposta).font(.subheadline)
                            TrechoOrigem(trecho: cartao.trecho)
                            HStack {
                                Button("Aprovar") { Task { await aprovar(cartao) } }
                                    .buttonStyle(BotaoPrincipal(cor: Tema.verde))
                                Button("Editar") { editando = cartao }
                                    .buttonStyle(BotaoClaro())
                                Button {
                                    Task { await excluir(cartao) }
                                } label: {
                                    Image(systemName: "trash")
                                }
                                .buttonStyle(BotaoClaro())
                                .frame(width: 64)
                            }
                        }
                        .caixa()
                    }
                } else if erro == nil {
                    ProgressView().frame(maxWidth: .infinity).padding(.top, 40)
                }
            }
            .padding(16)
        }
        .background(Tema.fundo)
        .navigationTitle("Rascunhos")
        .task { await carregar() }
        .sheet(item: $editando) { cartao in
            EditarCartaoView(cartao: cartao) { await carregar() }
        }
    }

    private func carregar() async {
        do {
            cartoes = try await estado.api.json("GET", "/api/cartoes?status=rascunho")
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func aprovar(_ cartao: Cartao) async {
        do {
            let _: Cartao = try await estado.api.json("POST", "/api/cartoes/\(cartao.id)/aprovar")
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }

    private func aprovarTodos() async {
        for cartao in cartoes ?? [] {
            do {
                let _: Cartao = try await estado.api.json("POST", "/api/cartoes/\(cartao.id)/aprovar")
            } catch {
                erro = estado.mensagem(error)
                break
            }
        }
        await carregar()
    }

    private func excluir(_ cartao: Cartao) async {
        do {
            try await estado.api.semResposta("DELETE", "/api/cartoes/\(cartao.id)")
            await carregar()
        } catch {
            erro = estado.mensagem(error)
        }
    }
}

struct EditarCartaoView: View {
    let cartao: Cartao
    let salvo: () async -> Void

    @Environment(Estado.self) private var estado
    @Environment(\.dismiss) private var fechar
    @State private var pergunta = ""
    @State private var resposta = ""
    @State private var erro: String?

    var body: some View {
        NavigationStack {
            Form {
                if let erro { Faixa(texto: erro) }
                Section("Pergunta") { TextField("Pergunta", text: $pergunta, axis: .vertical) }
                Section("Resposta") { TextField("Resposta", text: $resposta, axis: .vertical) }
                Section { TrechoOrigem(trecho: cartao.trecho) }
            }
            .navigationTitle("Editar cartão")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancelar") { fechar() } }
                ToolbarItem(placement: .confirmationAction) {
                    Button("Salvar") { Task { await salvar() } }
                }
            }
            .onAppear {
                pergunta = cartao.pergunta
                resposta = cartao.resposta
            }
        }
    }

    private func salvar() async {
        do {
            let _: Cartao = try await estado.api.json(
                "PATCH", "/api/cartoes/\(cartao.id)", ["pergunta": pergunta, "resposta": resposta]
            )
            await salvo()
            fechar()
        } catch {
            erro = estado.mensagem(error)
        }
    }
}
