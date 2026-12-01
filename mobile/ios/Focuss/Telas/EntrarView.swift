import SwiftUI

/// Entrar, criar conta e pedir link de nova senha (W01).
struct EntrarView: View {
    enum Modo { case entrar, cadastro, esqueci }

    @Environment(Estado.self) private var estado
    @State private var modo = Modo.entrar
    @State private var nome = ""
    @State private var email = ""
    @State private var senha = ""
    @State private var erro: String?
    @State private var aviso: String?
    @State private var enviando = false

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 18) {
                VStack(alignment: .leading, spacing: 6) {
                    HStack(spacing: 12) {
                        MioloView(humor: modo == .esqueci ? .confuso : .feliz, tamanho: 72)
                        Text("Focuss")
                            .font(.largeTitle.bold())
                            .foregroundStyle(Tema.roxo)
                    }
                    Text(subtitulo)
                        .foregroundStyle(Tema.suave)
                }
                .padding(.top, 40)

                if modo != .esqueci {
                    Picker("Modo", selection: $modo) {
                        Text("Entrar").tag(Modo.entrar)
                        Text("Criar conta").tag(Modo.cadastro)
                    }
                    .pickerStyle(.segmented)
                }

                if let erro { Faixa(texto: erro) }
                if let aviso { Faixa(texto: aviso, erro: false) }

                VStack(spacing: 12) {
                    if modo == .cadastro {
                        campo("Seu nome", texto: $nome)
                            .textContentType(.name)
                    }
                    campo("E-mail", texto: $email)
                        .textContentType(.emailAddress)
                        .keyboardType(.emailAddress)
                        .textInputAutocapitalization(.never)
                        .autocorrectionDisabled()
                    if modo != .esqueci {
                        SecureField("Senha", text: $senha)
                            .textContentType(modo == .cadastro ? .newPassword : .password)
                            .padding(14)
                            .background(Tema.cartao, in: RoundedRectangle(cornerRadius: 14))
                            .overlay(RoundedRectangle(cornerRadius: 14).stroke(Tema.linha))
                    }
                }

                Button(action: { Task { await confirmar() } }) {
                    if enviando { ProgressView().tint(.white) } else { Text(textoBotao) }
                }
                .buttonStyle(BotaoPrincipal())
                .disabled(enviando)

                HStack {
                    if modo == .entrar {
                        Button("Esqueci minha senha") { trocar(.esqueci) }
                    } else if modo == .esqueci {
                        Button("Voltar para o login") { trocar(.entrar) }
                    }
                }
                .font(.subheadline.weight(.semibold))
                .frame(maxWidth: .infinity)
            }
            .padding(20)
        }
        .background(Tema.fundo)
        .onChange(of: modo) { erro = nil }
    }

    private var subtitulo: String {
        switch modo {
        case .entrar: "Estude um pouco por dia, no seu ritmo."
        case .cadastro: "Crie sua conta para guardar seus materiais e seu progresso."
        case .esqueci: "Digite o e-mail da sua conta. Enviamos um link para criar uma senha nova."
        }
    }

    private var textoBotao: String {
        switch modo {
        case .entrar: "Entrar"
        case .cadastro: "Criar conta"
        case .esqueci: "Enviar link"
        }
    }

    private func campo(_ titulo: String, texto: Binding<String>) -> some View {
        TextField(titulo, text: texto)
            .padding(14)
            .background(Tema.cartao, in: RoundedRectangle(cornerRadius: 14))
            .overlay(RoundedRectangle(cornerRadius: 14).stroke(Tema.linha))
    }

    private func trocar(_ novo: Modo) {
        aviso = nil
        modo = novo
    }

    private func confirmar() async {
        erro = nil
        aviso = nil
        enviando = true
        defer { enviando = false }
        let email = email.trimmingCharacters(in: .whitespaces)
        do {
            switch modo {
            case .entrar:
                try await estado.entrar(email: email, senha: senha)
            case .cadastro:
                try await estado.cadastrar(nome: nome, email: email, senha: senha)
            case .esqueci:
                try await estado.pedirNovaSenha(email: email)
                aviso = "Se houver uma conta com esse e-mail, enviamos um link para criar uma "
                    + "senha nova. Confira também a caixa de spam."
                modo = .entrar
            }
        } catch {
            self.erro = estado.mensagem(error)
        }
    }
}
