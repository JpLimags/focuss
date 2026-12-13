import SwiftUI

/// Tela de carregamento, com a mesma ideia da página inicial do site: as palavras caem, o
/// amarelo encolhe até virar um círculo e sobra uma coisa só, o Miolo.
/// Dura uns 2 segundos enquanto o app confere o login. Um toque pula.
struct AberturaView: View {
    let conectando: Bool
    let terminar: () -> Void

    @Environment(\.accessibilityReduceMotion) private var reduzirMovimento
    @State private var caiu = false
    @State private var fechou = false
    @State private var chegou = false
    @State private var demorou = false

    private struct Palavra: Identifiable {
        let id: Int
        let texto: String
        let x: CGFloat
        let y: CGFloat
        let giro: Double
        let tamanho: CGFloat
    }

    /// Posições fixas (não sorteadas), para a tela abrir sempre igual.
    private static let palavras: [Palavra] = {
        let textos = ["célula", "energia", "que fome", "núcleo", "membrana", "a porta?", "genético",
                      "ribossomo", "só um vídeo", "proteínas", "quinta ou sexta?", "mitocôndria",
                      "alimentos", "função", "três vezes", "organelas", "luz", "açúcar"]
        return (0..<36).map { i in
            let a = abs(sin(Double(i) * 127.1) * 43758.5453).truncatingRemainder(dividingBy: 1)
            let b = abs(sin(Double(i) * 311.7) * 24634.6345).truncatingRemainder(dividingBy: 1)
            let coluna = Double(i % 3)
            let linha = Double(i / 3)
            return Palavra(
                id: i,
                texto: textos[i % textos.count],
                x: CGFloat((coluna + 0.2 + a * 0.6) / 3),
                y: CGFloat((linha + 0.2 + b * 0.6) / 12),
                giro: (a - 0.5) * 22,
                tamanho: CGFloat(19 + b * 14)
            )
        }
    }()

    var body: some View {
        GeometryReader { area in
            ZStack {
                Tema.roxo
                Circle()
                    .fill(Tema.amarelo)
                    .frame(width: 176, height: 176)
                    .scaleEffect(fechou ? 1 : 14)
                ForEach(Self.palavras) { p in
                    Text(p.texto)
                        .font(.system(size: p.tamanho, weight: .bold, design: .rounded))
                        .foregroundStyle(Color(hex: 0x17173A))
                        .fixedSize()
                        .rotationEffect(.degrees(caiu ? p.giro * 5 : p.giro))
                        .position(
                            x: p.x * area.size.width,
                            y: p.y * area.size.height + (caiu ? area.size.height * 1.1 : 0)
                        )
                        .animation(.easeIn(duration: 0.55).delay(Double(p.id % 7) * 0.05), value: caiu)
                }
                MioloView(humor: .feliz, tamanho: 118)
                    .scaleEffect(chegou ? 1 : 0.01)
                Text("Uma coisa\nde cada vez.")
                    .font(.system(size: 38, weight: .heavy, design: .rounded))
                    .multilineTextAlignment(.center)
                    .foregroundStyle(.white)
                    .opacity(chegou ? 1 : 0)
                    .offset(y: 160)
                if demorou && conectando {
                    Text("Conectando ao servidor…")
                        .foregroundStyle(.white)
                        .offset(y: 260)
                }
            }
        }
        .ignoresSafeArea()
        .contentShape(Rectangle())
        .onTapGesture { terminar() }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel("Focuss, abrindo")
        .task { await animar() }
    }

    private func animar() async {
        if reduzirMovimento {
            caiu = true
            fechou = true
            chegou = true
            try? await Task.sleep(for: .milliseconds(600))
        } else {
            try? await Task.sleep(for: .milliseconds(600))
            caiu = true
            withAnimation(.easeInOut(duration: 0.6).delay(0.15)) { fechou = true }
            withAnimation(.spring(duration: 0.5, bounce: 0.35).delay(0.5)) { chegou = true }
            try? await Task.sleep(for: .milliseconds(1600))
        }
        demorou = true
        terminar()
    }
}
