import SwiftUI

/// Humores do Miolo, o mascote (um cerebrozinho). Mesmo desenho do site (web/app.js),
/// com as curvas do SVG convertidas para coordenadas absolutas num quadro de 120x120.
enum Humor {
    case feliz, comemorando, confuso, dormindo

    var descricao: String {
        switch self {
        case .feliz: "feliz"
        case .comemorando: "comemorando"
        case .confuso: "pensando"
        case .dormindo: "dormindo"
        }
    }
}

/// Miolo animado: flutua e pisca, pula no acerto, inclina no erro, respira dormindo.
/// Fica parado no modo foco e com "Reduzir movimento" ligado no iPhone.
struct MioloView: View {
    var humor: Humor = .feliz
    var tamanho: CGFloat = 96

    @Environment(Estado.self) private var estado
    @Environment(\.accessibilityReduceMotion) private var reduzirMovimento
    @State private var inicio = Date()

    var body: some View {
        let parado = reduzirMovimento || estado.usuario?.modoFoco == true
        TimelineView(.animation(minimumInterval: nil, paused: parado)) { linha in
            let tempo = parado ? nil : linha.date.timeIntervalSince(inicio)
            Canvas { ctx, area in
                MioloDesenho(humor: humor, tempo: tempo).desenhar(em: ctx, escala: area.width / 120)
            }
        }
        .frame(width: tamanho, height: tamanho)
        .onChange(of: humor) { inicio = Date() }
        .accessibilityElement()
        .accessibilityLabel("Miolo, o mascote, \(humor.descricao)")
    }
}

/// Miolo com um balão de fala ao lado.
struct MioloFala: View {
    let humor: Humor
    let texto: String
    var tamanho: CGFloat = 76

    var body: some View {
        HStack(spacing: 10) {
            MioloView(humor: humor, tamanho: tamanho)
            Text(texto)
                .font(.subheadline.weight(.semibold))
                .padding(.horizontal, 14)
                .padding(.vertical, 12)
                .frame(maxWidth: .infinity, alignment: .leading)
                .background(Tema.cartao, in: RoundedRectangle(cornerRadius: 18))
                .overlay(RoundedRectangle(cornerRadius: 18).stroke(Tema.linha))
        }
    }
}

// MARK: - Desenho

private struct MioloDesenho {
    let humor: Humor
    let tempo: TimeInterval?  // nil = parado

    private let escuro = Color(hex: 0x1B1A3A)
    private let pe = CGPoint(x: 60, y: 106)  // ponto de apoio das animações (entre os pés)

    func desenhar(em contexto: GraphicsContext, escala: CGFloat) {
        var ctx = contexto
        ctx.scaleBy(x: escala, y: escala)

        var corpo = ctx
        movimentar(&corpo)
        desenharCorpo(corpo)
        extras(ctx)
    }

    /// Fração (0 a 1) do ciclo atual de uma animação com o período dado.
    private func fase(_ periodo: Double) -> Double {
        guard let tempo else { return 0 }
        return tempo.truncatingRemainder(dividingBy: periodo) / periodo
    }

    private func movimentar(_ ctx: inout GraphicsContext) {
        guard let tempo else { return }
        switch humor {
        case .feliz:
            ctx.translateBy(x: 0, y: -4 * sin(.pi * fase(3)))
        case .comemorando:
            guard tempo < 1.6 else { return }  // dois pulinhos e para
            let v = fase(0.8)
            let achata = 1 - 0.07 * cos(2 * .pi * v)  // achatado no chão, esticado no alto
            ctx.translateBy(x: pe.x, y: pe.y - 16 * sin(.pi * v))
            ctx.scaleBy(x: 2 - achata, y: achata)
            ctx.translateBy(x: -pe.x, y: -pe.y)
        case .confuso:
            let v = fase(2.2)
            let inclina = v < 0.3 ? v / 0.3 : (v < 0.6 ? 1 : (1 - v) / 0.4)
            ctx.translateBy(x: pe.x, y: pe.y)
            ctx.rotate(by: .degrees(-7 * inclina))
            ctx.translateBy(x: -pe.x, y: -pe.y)
        case .dormindo:
            let r = 0.03 * sin(.pi * fase(4))
            ctx.translateBy(x: pe.x, y: pe.y)
            ctx.scaleBy(x: 1 + r, y: 1 - r)
            ctx.translateBy(x: -pe.x, y: -pe.y)
        }
    }

    private func desenharCorpo(_ ctx: GraphicsContext) {
        let traco = StrokeStyle(lineWidth: 3, lineCap: .round)

        // pés
        for x in [45.0, 75.0] {
            ctx.fill(Path(ellipseIn: CGRect(x: x - 11, y: 100.5, width: 22, height: 11)),
                     with: .color(Color(hex: 0x5B3DF5)))
        }

        // cabeça (o cérebro)
        var cabeca = Path()
        cabeca.move(to: CGPoint(x: 60, y: 12))
        cabeca.addCurve(to: CGPoint(x: 85, y: 23), control1: CGPoint(x: 73, y: 12), control2: CGPoint(x: 81, y: 17))
        cabeca.addCurve(to: CGPoint(x: 106, y: 43), control1: CGPoint(x: 96, y: 23), control2: CGPoint(x: 106, y: 31))
        cabeca.addCurve(to: CGPoint(x: 112, y: 66), control1: CGPoint(x: 112, y: 49), control2: CGPoint(x: 115, y: 57))
        cabeca.addCurve(to: CGPoint(x: 60, y: 102), control1: CGPoint(x: 110, y: 82), control2: CGPoint(x: 96, y: 102))
        cabeca.addCurve(to: CGPoint(x: 8, y: 66), control1: CGPoint(x: 24, y: 102), control2: CGPoint(x: 10, y: 82))
        cabeca.addCurve(to: CGPoint(x: 14, y: 43), control1: CGPoint(x: 5, y: 57), control2: CGPoint(x: 8, y: 49))
        cabeca.addCurve(to: CGPoint(x: 35, y: 23), control1: CGPoint(x: 14, y: 31), control2: CGPoint(x: 24, y: 23))
        cabeca.addCurve(to: CGPoint(x: 60, y: 12), control1: CGPoint(x: 39, y: 17), control2: CGPoint(x: 47, y: 12))
        cabeca.closeSubpath()
        ctx.fill(cabeca, with: .color(Color(hex: 0x9B7BFF)))
        ctx.stroke(cabeca, with: .color(Color(hex: 0x7A55F0)), lineWidth: 2.5)

        // dobras do cérebro
        let dobras: [(CGPoint, CGPoint, CGPoint, CGPoint)] = [
            (CGPoint(x: 60, y: 16), CGPoint(x: 56, y: 24), CGPoint(x: 64, y: 30), CGPoint(x: 60, y: 40)),
            (CGPoint(x: 33, y: 29), CGPoint(x: 40, y: 30), CGPoint(x: 42, y: 37), CGPoint(x: 37, y: 41)),
            (CGPoint(x: 87, y: 29), CGPoint(x: 80, y: 30), CGPoint(x: 78, y: 37), CGPoint(x: 83, y: 41)),
            (CGPoint(x: 18, y: 50), CGPoint(x: 25, y: 47), CGPoint(x: 31, y: 51), CGPoint(x: 31, y: 58)),
            (CGPoint(x: 102, y: 50), CGPoint(x: 95, y: 47), CGPoint(x: 89, y: 51), CGPoint(x: 89, y: 58)),
        ]
        for (inicio, c1, c2, fim) in dobras {
            var p = Path()
            p.move(to: inicio)
            p.addCurve(to: fim, control1: c1, control2: c2)
            ctx.stroke(p, with: .color(Color(hex: 0xD9CCFF)), style: traco)
        }

        desenharOlhos(ctx, traco: traco)

        // bochechas
        for x in [33.0, 87.0] {
            ctx.fill(Path(ellipseIn: CGRect(x: x - 5.5, y: 73.5, width: 11, height: 11)),
                     with: .color(Color(hex: 0xFF8FB1).opacity(0.55)))
        }

        desenharBoca(ctx, traco: traco)
    }

    private func desenharOlhos(_ ctx: GraphicsContext, traco: StrokeStyle) {
        if humor == .dormindo {
            for x in [38.0, 66.0] {
                var p = Path()
                p.move(to: CGPoint(x: x, y: 66))
                p.addQuadCurve(to: CGPoint(x: x + 16, y: 66), control: CGPoint(x: x + 8, y: 72))
                ctx.stroke(p, with: .color(escuro), style: traco)
            }
            return
        }
        var olhos = ctx
        let v = fase(5)
        if tempo != nil, v > 0.92, v < 0.98 {  // piscada
            olhos.translateBy(x: 0, y: 64)
            olhos.scaleBy(x: 1, y: 0.1)
            olhos.translateBy(x: 0, y: -64)
        }
        // pensando: olha para cima e para o lado
        let (dx, dy): (CGFloat, CGFloat) = humor == .confuso ? (-2, -4) : (0, 0)
        for x in [46.0, 74.0] {
            olhos.fill(Path(ellipseIn: CGRect(x: x - 9.5, y: 53, width: 19, height: 22)), with: .color(.white))
            olhos.fill(Path(ellipseIn: CGRect(x: x + 1.5 + dx - 5.5, y: 66 + dy - 5.5, width: 11, height: 11)),
                       with: .color(escuro))
            olhos.fill(Path(ellipseIn: CGRect(x: x + 4 - 2, y: 62.5 - 2, width: 4, height: 4)), with: .color(.white))
        }
    }

    private func desenharBoca(_ ctx: GraphicsContext, traco: StrokeStyle) {
        var p = Path()
        switch humor {
        case .feliz:
            p.move(to: CGPoint(x: 52, y: 81))
            p.addQuadCurve(to: CGPoint(x: 68, y: 81), control: CGPoint(x: 60, y: 89))
            ctx.stroke(p, with: .color(escuro), style: traco)
        case .comemorando:
            p.move(to: CGPoint(x: 49, y: 79))
            p.addQuadCurve(to: CGPoint(x: 71, y: 79), control: CGPoint(x: 60, y: 95))
            p.closeSubpath()
            ctx.fill(p, with: .color(escuro))
        case .confuso:
            p.move(to: CGPoint(x: 50, y: 85))
            p.addQuadCurve(to: CGPoint(x: 60, y: 85), control: CGPoint(x: 55, y: 81))
            p.addQuadCurve(to: CGPoint(x: 70, y: 85), control: CGPoint(x: 65, y: 89))
            ctx.stroke(p, with: .color(escuro), style: traco)
        case .dormindo:
            ctx.fill(Path(ellipseIn: CGRect(x: 56.5, y: 81, width: 7, height: 6)), with: .color(escuro))
        }
    }

    /// Brilhos (comemorando), "?" (pensando) e "z" (dormindo). Ficam fora do movimento do corpo.
    private func extras(_ contexto: GraphicsContext) {
        var ctx = contexto
        switch humor {
        case .comemorando:
            let brilho = tempo == nil ? 1 : 0.4 + 0.6 * sin(.pi * fase(0.8))
            ctx.opacity = brilho
            for (cx, cy, r, i) in [(14.0, 32.0, 10.0, 3.0), (104.0, 22.0, 8.0, 2.5), (108.0, 76.0, 6.0, 2.0)] {
                ctx.fill(estrela(cx: cx, cy: cy, r: r, interno: i), with: .color(Tema.amarelo))
            }
        case .confuso:
            let sobe = tempo == nil ? 0 : -4 * sin(.pi * fase(1.8))
            ctx.draw(Text("?").font(.system(size: 26, weight: .heavy)).foregroundColor(Color(hex: 0x8B5CF6)),
                     at: CGPoint(x: 105, y: 21 + sobe))
        case .dormindo:
            for (x, y, tamanho, atraso) in [(93.0, 29.0, 13.0, 0.0), (104.0, 14.0, 18.0, 1.2)] {
                var z = ctx
                if tempo != nil {
                    let v = ((tempo ?? 0) + atraso).truncatingRemainder(dividingBy: 3) / 3
                    z.opacity = v < 0.4 ? v / 0.4 : (1 - v) / 0.6
                    z.translateBy(x: 6 * v, y: 6 - 14 * v)
                }
                z.draw(Text("z").font(.system(size: tamanho, weight: .heavy)).foregroundColor(Color(hex: 0x8B8AA8)),
                       at: CGPoint(x: x, y: y))
            }
        case .feliz:
            break
        }
    }

    private func estrela(cx: Double, cy: Double, r: Double, interno i: Double) -> Path {
        var p = Path()
        p.addLines([
            CGPoint(x: cx, y: cy - r), CGPoint(x: cx + i, y: cy - i),
            CGPoint(x: cx + r, y: cy), CGPoint(x: cx + i, y: cy + i),
            CGPoint(x: cx, y: cy + r), CGPoint(x: cx - i, y: cy + i),
            CGPoint(x: cx - r, y: cy), CGPoint(x: cx - i, y: cy - i),
        ])
        p.closeSubpath()
        return p
    }
}
