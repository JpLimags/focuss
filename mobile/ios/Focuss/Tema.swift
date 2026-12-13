import SwiftUI
import UIKit

/// Cores do site (src/focuss/web/estilo.css), com versão para o modo escuro.
enum Tema {
    static let fundo = Color.dinamica(0xF3F2FB, 0x0F0E22)
    static let cartao = Color.dinamica(0xFFFFFF, 0x1C1B3A)
    static let texto = Color.dinamica(0x1B1A3A, 0xF1F0FF)
    static let suave = Color.dinamica(0x6B6A86, 0xA9A7C9)
    static let linha = Color.dinamica(0xE7E5F5, 0x2B2A55)
    static let roxo = Color(hex: 0x5B3DF5)
    static let roxoClaro = Color.dinamica(0xEBE8FF, 0x2B2A55)
    static let amarelo = Color(hex: 0xFFC23D)
    static let laranja = Color(hex: 0xFF9A3C)
    static let verde = Color(hex: 0x2FB56B)
    static let verdeClaro = Color.dinamica(0xE3F6EA, 0x15392A)
    static let vermelho = Color(hex: 0xF06A5B)
    static let vermelhoClaro = Color.dinamica(0xFDE5E2, 0x3F1D1D)
    static let raio: CGFloat = 22
}

extension UIColor {
    convenience init(hex: UInt32) {
        self.init(
            red: CGFloat((hex >> 16) & 0xFF) / 255,
            green: CGFloat((hex >> 8) & 0xFF) / 255,
            blue: CGFloat(hex & 0xFF) / 255,
            alpha: 1
        )
    }
}

extension Color {
    init(hex: UInt32) {
        self.init(uiColor: UIColor(hex: hex))
    }

    static func dinamica(_ claro: UInt32, _ escuro: UInt32) -> Color {
        Color(uiColor: UIColor { traco in
            UIColor(hex: traco.userInterfaceStyle == .dark ? escuro : claro)
        })
    }
}

// MARK: - Peças reutilizadas

/// Caixa branca arredondada, como os .cartao do site.
struct CaixaCartao: ViewModifier {
    func body(content: Content) -> some View {
        content
            .padding(18)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Tema.cartao, in: RoundedRectangle(cornerRadius: Tema.raio))
            .overlay(RoundedRectangle(cornerRadius: Tema.raio).stroke(Tema.linha))
    }
}

extension View {
    func caixa() -> some View { modifier(CaixaCartao()) }
}

struct BotaoPrincipal: ButtonStyle {
    var cor: Color = Tema.roxo

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.headline)
            .foregroundStyle(.white)
            .frame(maxWidth: .infinity, minHeight: 50)
            .background(cor.opacity(configuration.isPressed ? 0.8 : 1), in: Capsule())
    }
}

struct BotaoClaro: ButtonStyle {
    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.headline)
            .foregroundStyle(Tema.roxo)
            .frame(maxWidth: .infinity, minHeight: 50)
            .background(Tema.roxoClaro.opacity(configuration.isPressed ? 0.7 : 1), in: Capsule())
    }
}

/// Faixa de aviso (erro ou sucesso) no topo das telas.
struct Faixa: View {
    let texto: String
    var erro = true

    var body: some View {
        Text(texto)
            .font(.subheadline)
            .foregroundStyle(erro ? Color(hex: 0xB3261E) : Color(hex: 0x1D7A47))
            .padding(12)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(erro ? Tema.vermelhoClaro : Tema.verdeClaro, in: RoundedRectangle(cornerRadius: 14))
    }
}

/// Trecho do PDF de onde veio o cartão ou o item (sempre visível, RF08).
struct TrechoOrigem: View {
    let trecho: Trecho
    @State private var aberto = false

    var body: some View {
        DisclosureGroup(isExpanded: $aberto) {
            Text(trecho.texto)
                .font(.footnote)
                .foregroundStyle(Tema.suave)
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(.top, 6)
        } label: {
            Label("Ver no material · página \(trecho.pagina)", systemImage: "doc.text.magnifyingglass")
                .font(.footnote.weight(.semibold))
                .foregroundStyle(Tema.roxo)
        }
    }
}

func plural(_ n: Int, _ um: String, _ varios: String) -> String {
    "\(n) \(n == 1 ? um : varios)"
}
