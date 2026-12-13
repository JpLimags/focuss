import SwiftUI

/// Nível, sequência, atividade dos últimos 28 dias e conquistas (W05).
struct ProgressoView: View {
    @Environment(Estado.self) private var estado
    @State private var progresso: Progresso?
    @State private var erro: String?

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 16) {
                    if let erro { Faixa(texto: erro) }
                    if let p = progresso {
                        nivel(p)
                        numeros(p)
                        atividade(p)
                        conquistas(p)
                    } else if erro == nil {
                        ProgressView().frame(maxWidth: .infinity).padding(.top, 60)
                    }
                }
                .padding(16)
            }
            .background(Tema.fundo)
            .navigationTitle("Progresso")
            .refreshable { await carregar() }
            .task { await carregar() }
        }
    }

    private func nivel(_ p: Progresso) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack {
                Text("Nível \(p.nivel)").font(.title2.bold())
                Spacer()
                Label(plural(p.sequencia, "dia", "dias"), systemImage: "flame.fill")
                    .foregroundStyle(Color(hex: 0xC2560C))
                    .font(.headline)
            }
            ProgressView(value: p.fracaoDoNivel)
            Text("\(p.xpNoNivel) / \(p.xpParaProximoNivel) XP · faltam \(p.xpParaProximoNivel - p.xpNoNivel) para o nível \(p.nivel + 1)")
                .font(.caption)
                .foregroundStyle(Tema.suave)
            Text("Seu nível nunca diminui, mesmo se você faltar um dia.")
                .font(.caption)
                .foregroundStyle(Tema.suave)
        }
        .caixa()
    }

    private func numeros(_ p: Progresso) -> some View {
        LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible())], spacing: 10) {
            numero("\(p.xpTotal)", "XP total")
            numero("\(p.revisoes)", "revisões")
            numero("\(p.cartoesAprovados)", "cartões")
            numero("\(p.cartoesDominados)", "dominados")
        }
    }

    private func numero(_ valor: String, _ rotulo: String) -> some View {
        VStack(alignment: .leading) {
            Text(valor).font(.title2.bold()).monospacedDigit()
            Text(rotulo).font(.caption).foregroundStyle(Tema.suave)
        }
        .caixa()
    }

    /// 4 semanas, uma coluna por dia da semana, do mais antigo para hoje.
    private func atividade(_ p: Progresso) -> some View {
        let maximo = max(1, p.atividade.map(\.xp).max() ?? 1)
        return VStack(alignment: .leading, spacing: 10) {
            Text("Últimas 4 semanas").font(.headline)
            LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 6), count: 7), spacing: 6) {
                ForEach(p.atividade, id: \.data) { dia in
                    RoundedRectangle(cornerRadius: 6)
                        .fill(dia.xp == 0 ? Tema.linha : Tema.roxo.opacity(0.3 + 0.7 * Double(dia.xp) / Double(maximo)))
                        .aspectRatio(1, contentMode: .fit)
                        .accessibilityLabel("\(dia.data): \(dia.xp) XP")
                }
            }
        }
        .caixa()
    }

    private func conquistas(_ p: Progresso) -> some View {
        VStack(alignment: .leading, spacing: 12) {
            Text("Conquistas").font(.headline)
            ForEach(p.conquistas) { c in
                HStack(spacing: 12) {
                    Image(systemName: c.obtida ? "trophy.fill" : "trophy")
                        .foregroundStyle(c.obtida ? Color(hex: 0xD99A12) : Tema.suave)
                        .frame(width: 28)
                    VStack(alignment: .leading) {
                        Text(c.titulo).font(.subheadline.weight(.semibold))
                        Text(c.descricao).font(.caption).foregroundStyle(Tema.suave)
                    }
                }
                .opacity(c.obtida ? 1 : 0.55)
            }
        }
        .caixa()
    }

    private func carregar() async {
        do {
            progresso = try await estado.api.json("GET", "/api/progresso")
            erro = nil
        } catch {
            erro = estado.mensagem(error)
        }
    }
}
