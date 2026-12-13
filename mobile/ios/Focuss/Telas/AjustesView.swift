import SwiftUI

/// Modo foco, sair e excluir a conta.
struct AjustesView: View {
    @Environment(Estado.self) private var estado
    @AppStorage("focuss_tema") private var tema = "auto"
    @State private var erro: String?
    @State private var excluindo = false

    var body: some View {
        NavigationStack {
            Form {
                if let erro { Faixa(texto: erro) }
                if let eu = estado.usuario {
                    Section("Conta") {
                        LabeledContent("Nome", value: eu.nome)
                        LabeledContent("E-mail", value: eu.email)
                    }
                    Section {
                        Toggle("Modo foco", isOn: Binding(
                            get: { eu.modoFoco },
                            set: { novo in Task { await mudarFoco(novo) } }
                        ))
                    } footer: {
                        Text("Desliga animações e efeitos durante o estudo. Seu XP e sua agenda continuam iguais.")
                    }
                }
                Section {
                    Picker("Tema", selection: $tema) {
                        Text("Automático").tag("auto")
                        Text("Claro").tag("claro")
                        Text("Escuro").tag("escuro")
                    }
                    .pickerStyle(.segmented)
                } header: {
                    Text("Aparência")
                } footer: {
                    Text("Automático segue o tema do iPhone.")
                }
                Section {
                    Button("Sair") { Task { await estado.sair() } }
                    Button("Excluir minha conta", role: .destructive) { excluindo = true }
                } footer: {
                    Text("Servidor: \(estado.api.base.absoluteString)")
                }
            }
            .navigationTitle("Ajustes")
            .sheet(isPresented: $excluindo) { ExcluirContaView() }
        }
    }

    private func mudarFoco(_ ligado: Bool) async {
        do {
            try await estado.definirModoFoco(ligado)
            erro = nil
        } catch {
            erro = estado.mensagem(error)
        }
    }
}

/// Mostra o que será apagado e pede a senha (RF03).
struct ExcluirContaView: View {
    @Environment(Estado.self) private var estado
    @Environment(\.dismiss) private var fechar
    @State private var resumo: ResumoExclusao?
    @State private var senha = ""
    @State private var erro: String?
    @State private var enviando = false

    var body: some View {
        NavigationStack {
            Form {
                if let erro { Faixa(texto: erro) }
                if let r = resumo {
                    Section("Isto será apagado para sempre") {
                        LabeledContent("Materiais", value: "\(r.documentos)")
                        LabeledContent("Cartões", value: "\(r.cartoes)")
                        LabeledContent("Revisões", value: "\(r.revisoes)")
                        LabeledContent("XP", value: "\(r.xpTotal)")
                        LabeledContent("Conquistas", value: "\(r.conquistas)")
                    }
                }
                Section("Confirme com sua senha") {
                    SecureField("Senha", text: $senha)
                }
                Section {
                    Button(role: .destructive) {
                        Task { await excluir() }
                    } label: {
                        if enviando { ProgressView() } else { Text("Excluir conta") }
                    }
                    .disabled(senha.isEmpty || enviando)
                }
            }
            .navigationTitle("Excluir conta")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar {
                ToolbarItem(placement: .cancellationAction) { Button("Cancelar") { fechar() } }
            }
            .task {
                do {
                    resumo = try await estado.api.json("GET", "/api/eu/exclusao")
                } catch {
                    erro = estado.mensagem(error)
                }
            }
        }
    }

    private func excluir() async {
        enviando = true
        defer { enviando = false }
        do {
            try await estado.api.semResposta("POST", "/api/eu/excluir", ["senha": senha])
            fechar()
            estado.contaExcluida()
        } catch {
            erro = estado.mensagem(error)
        }
    }
}
