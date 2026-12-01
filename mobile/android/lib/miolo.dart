import 'dart:math';

import 'package:flutter_svg/flutter_svg.dart';
import 'package:material_ui/material_ui.dart';

import 'estado.dart';

/// Humores do Miolo, o mascote (um cerebrozinho). Mesmo desenho do site (web/app.js).
enum Humor { feliz, comemorando, confuso, dormindo }

/// Miolo animado. O desenho fica em camadas SVG de 120x120 empilhadas: corpo, olhos e
/// extras (brilhos, "?" ou "z"), para animar cada uma separado. Fica parado no modo foco
/// e quando o sistema pede menos movimento.
class Miolo extends StatefulWidget {
  const Miolo({super.key, this.humor = Humor.feliz, this.tamanho = 96});

  final Humor humor;
  final double tamanho;

  @override
  State<Miolo> createState() => _MioloState();
}

class _MioloState extends State<Miolo> with TickerProviderStateMixin {
  late final AnimationController _corpo = AnimationController(vsync: this);
  late final AnimationController _piscar =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 5000));
  bool _parado = false;

  static const _duracao = {
    Humor.feliz: Duration(milliseconds: 3000),
    Humor.comemorando: Duration(milliseconds: 800),
    Humor.confuso: Duration(milliseconds: 2200),
    Humor.dormindo: Duration(milliseconds: 4000),
  };

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    _parado = MediaQuery.disableAnimationsOf(context) || estadoModoFoco();
    _iniciar();
  }

  @override
  void didUpdateWidget(Miolo antigo) {
    super.didUpdateWidget(antigo);
    if (antigo.humor != widget.humor) _iniciar();
  }

  void _iniciar() {
    _corpo.stop();
    _piscar.stop();
    if (_parado) return;
    _corpo
      ..duration = _duracao[widget.humor]
      ..reset();
    if (widget.humor == Humor.comemorando) {
      _corpo.repeat(count: 2); // dois pulinhos e para
    } else {
      _corpo.repeat();
    }
    if (widget.humor != Humor.dormindo) _piscar.repeat();
  }

  @override
  void dispose() {
    _corpo.dispose();
    _piscar.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final t = widget.tamanho;
    final escala = t / 120;
    return Semantics(
      label: 'Miolo, o mascote, ${_descricao[widget.humor]}',
      child: SizedBox.square(
        dimension: t,
        child: AnimatedBuilder(
          animation: Listenable.merge([_corpo, _piscar]),
          builder: (context, _) {
            final v = _parado ? 0.0 : _corpo.value;
            return Stack(
              clipBehavior: Clip.none,
              children: [
                Transform(
                  alignment: Alignment.bottomCenter,
                  transform: _movimento(v, escala),
                  child: Stack(children: [
                    _camada(_svgCorpo(widget.humor)),
                    if (widget.humor != Humor.dormindo)
                      Transform(
                        // piscar: achata os olhos rapidinho em volta de y = 64/120
                        alignment: const Alignment(0, 64 / 60 - 1),
                        transform: Matrix4.diagonal3Values(1, _olhos(_piscar.value), 1),
                        child: _camada(_svgOlhos(widget.humor)),
                      ),
                  ]),
                ),
                if (_svgExtras(widget.humor) case final extras?)
                  Opacity(opacity: _parado ? 1 : _brilho(v), child: _camada(extras)),
              ],
            );
          },
        ),
      ),
    );
  }

  Widget _camada(String svg) =>
      SvgPicture.string(svg, width: widget.tamanho, height: widget.tamanho);

  Matrix4 _movimento(double v, double escala) {
    switch (widget.humor) {
      case Humor.feliz:
        return Matrix4.translationValues(0, -4 * escala * sin(pi * v), 0);
      case Humor.comemorando:
        // sobe e desce; achatado no chão (v = 0 e 1) e esticado no alto (v = 0,5)
        final achata = 1 - 0.07 * cos(2 * pi * v);
        return Matrix4.translationValues(0, -16 * escala * sin(pi * v), 0)
          ..multiply(Matrix4.diagonal3Values(2 - achata, achata, 1));
      case Humor.confuso:
        final inclina = v < 0.3 ? v / 0.3 : (v < 0.6 ? 1.0 : (1 - v) / 0.4);
        return Matrix4.rotationZ(-7 * pi / 180 * inclina);
      case Humor.dormindo:
        final r = 0.03 * sin(pi * v);
        return Matrix4.diagonal3Values(1 + r, 1 - r, 1);
    }
  }

  static double _olhos(double v) => v > 0.92 && v < 0.98 ? 0.1 : 1;

  double _brilho(double v) => widget.humor == Humor.comemorando ? 0.4 + 0.6 * sin(pi * v) : 1;

  static const _descricao = {
    Humor.feliz: 'feliz',
    Humor.comemorando: 'comemorando',
    Humor.confuso: 'pensando',
    Humor.dormindo: 'dormindo',
  };
}

/// Modo foco do aluno logado (sem animações). Separado para os testes trocarem.
bool Function() estadoModoFoco = () {
  try {
    return estado.usuario?.modoFoco ?? false;
  } catch (_) {
    return false; // estado ainda não criado (testes de widget)
  }
};

const _abre = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">';
const _escuro = '#1b1a3a';

String _svgCorpo(Humor humor) {
  final boca = switch (humor) {
    Humor.feliz => '<path d="M52 81q8 8 16 0" fill="none" stroke="$_escuro" stroke-width="3" '
        'stroke-linecap="round"/>',
    Humor.comemorando => '<path d="M49 79q11 16 22 0z" fill="$_escuro"/>',
    Humor.confuso => '<path d="M50 85q5-4 10 0t10 0" fill="none" stroke="$_escuro" '
        'stroke-width="3" stroke-linecap="round"/>',
    Humor.dormindo => '<ellipse cx="60" cy="84" rx="3.5" ry="3" fill="$_escuro"/>',
  };
  final olhosFechados = humor == Humor.dormindo
      ? '<g fill="none" stroke="$_escuro" stroke-width="3" stroke-linecap="round">'
          '<path d="M38 66q8 6 16 0"/><path d="M66 66q8 6 16 0"/></g>'
      : '';
  return '$_abre'
      '<ellipse cx="45" cy="106" rx="11" ry="5.5" fill="#5b3df5"/>'
      '<ellipse cx="75" cy="106" rx="11" ry="5.5" fill="#5b3df5"/>'
      '<path d="M60 12c13 0 21 5 25 11 11 0 21 8 21 20 6 6 9 14 6 23-2 16-16 36-52 36S10 82 8 66'
      'c-3-9 0-17 6-23 0-12 10-20 21-20 4-6 12-11 25-11z" fill="#9b7bff" stroke="#7a55f0" '
      'stroke-width="2.5"/>'
      '<g fill="none" stroke="#d9ccff" stroke-width="3" stroke-linecap="round">'
      '<path d="M60 16c-4 8 4 14 0 24"/><path d="M33 29c7 1 9 8 4 12"/>'
      '<path d="M87 29c-7 1-9 8-4 12"/><path d="M18 50c7-3 13 1 13 8"/>'
      '<path d="M102 50c-7-3-13 1-13 8"/></g>'
      '$olhosFechados'
      '<circle cx="33" cy="79" r="5.5" fill="#ff8fb1" opacity=".55"/>'
      '<circle cx="87" cy="79" r="5.5" fill="#ff8fb1" opacity=".55"/>'
      '$boca</svg>';
}

String _svgOlhos(Humor humor) {
  // pensando: olha para cima e para o lado
  final (dx, dy) = humor == Humor.confuso ? (-2.0, -4.0) : (0.0, 0.0);
  return '$_abre'
      '<ellipse cx="46" cy="64" rx="9.5" ry="11" fill="#fff"/>'
      '<ellipse cx="74" cy="64" rx="9.5" ry="11" fill="#fff"/>'
      '<circle cx="${47.5 + dx}" cy="${66 + dy}" r="5.5" fill="$_escuro"/>'
      '<circle cx="${75.5 + dx}" cy="${66 + dy}" r="5.5" fill="$_escuro"/>'
      '<circle cx="50" cy="62.5" r="2" fill="#fff"/><circle cx="78" cy="62.5" r="2" fill="#fff"/>'
      '</svg>';
}

String? _svgExtras(Humor humor) => switch (humor) {
      Humor.comemorando => '$_abre<g fill="#ffc23d">'
          '<path d="M14 22l3 7 7 3-7 3-3 7-3-7-7-3 7-3z"/>'
          '<path d="M104 14l2.5 5.5 5.5 2.5-5.5 2.5-2.5 5.5-2.5-5.5-5.5-2.5 5.5-2.5z"/>'
          '<path d="M108 70l2 4 4 2-4 2-2 4-2-4-4-2 4-2z"/></g></svg>',
      Humor.confuso => '$_abre<text x="98" y="30" font-size="26" font-weight="800" '
          'fill="#8b5cf6">?</text></svg>',
      Humor.dormindo => '$_abre<g font-weight="800" fill="#8b8aa8">'
          '<text x="90" y="34" font-size="13">z</text>'
          '<text x="100" y="20" font-size="18">z</text></g></svg>',
      Humor.feliz => null,
    };

/// Miolo com um balão de fala ao lado.
class MioloFala extends StatelessWidget {
  const MioloFala({super.key, required this.humor, required this.texto, this.tamanho = 76});

  final Humor humor;
  final String texto;
  final double tamanho;

  @override
  Widget build(BuildContext context) {
    final cores = Theme.of(context).colorScheme;
    return Row(
      children: [
        Miolo(humor: humor, tamanho: tamanho),
        const SizedBox(width: 10),
        Expanded(
          child: Container(
            padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
            decoration: BoxDecoration(
              color: cores.surface,
              borderRadius: BorderRadius.circular(18),
              border: Border.all(color: cores.outlineVariant),
            ),
            child: Text(texto, style: const TextStyle(fontWeight: FontWeight.w600)),
          ),
        ),
      ],
    );
  }
}
