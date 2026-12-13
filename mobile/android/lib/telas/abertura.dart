import 'dart:async';
import 'dart:math';

import 'package:material_ui/material_ui.dart';

import '../miolo.dart';

const _barulho = Color(0xFFFFC23D);
const _foco = Color(0xFF5B3DF5);
const _tinta = Color(0xFF17173A);

/// Tela de carregamento, com a mesma ideia da página inicial do site: o barulho cai, o
/// amarelo encolhe até virar um círculo e sobra uma coisa só, o Miolo.
///
/// Dura 2,2 s enquanto o app confere o login. Um toque pula. Com o modo foco ligado, ou com
/// animações desligadas no celular, mostra direto o quadro final.
class Abertura extends StatefulWidget {
  const Abertura({super.key, required this.pronto, required this.proxima});

  /// O app já sabe se há alguém logado.
  final bool pronto;
  final Widget proxima;

  @override
  State<Abertura> createState() => _AberturaState();
}

class _AberturaState extends State<Abertura> with SingleTickerProviderStateMixin {
  late final AnimationController _tempo =
      AnimationController(vsync: this, duration: const Duration(milliseconds: 2200))
        ..addStatusListener((s) {
          if (s == AnimationStatus.completed) setState(() => _terminou = true);
        });
  Timer? _espera;
  bool _comecou = false;
  bool _terminou = false;
  bool _saiu = false;
  bool _sumiu = false;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    if (_comecou) return;
    _comecou = true;
    if (MediaQuery.disableAnimationsOf(context)) {
      _parar();
    } else {
      _tempo.forward();
    }
  }

  @override
  void didUpdateWidget(Abertura antigo) {
    super.didUpdateWidget(antigo);
    if (widget.pronto && !antigo.pronto && estadoModoFoco()) _parar();
  }

  /// Quadro final, sem animação, por um instante.
  void _parar() {
    _tempo
      ..stop()
      ..value = 0.999;
    _espera ??= Timer(const Duration(milliseconds: 600), _pular);
  }

  void _pular() {
    if (mounted) setState(() => _terminou = true);
  }

  @override
  void dispose() {
    _espera?.cancel();
    _tempo.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    // Depois de sair da abertura, ela não volta (ex.: ao fazer logout).
    _saiu = _saiu || (_terminou && widget.pronto);
    // A próxima tela já está inteira por baixo quando a abertura começa a sumir.
    return Stack(
      fit: StackFit.expand,
      children: [
        if (_saiu) KeyedSubtree(key: const ValueKey('proxima'), child: widget.proxima),
        if (!_sumiu)
          IgnorePointer(
            key: const ValueKey('abertura'),
            ignoring: _saiu,
            child: AnimatedOpacity(
              opacity: _saiu ? 0 : 1,
              duration: const Duration(milliseconds: 350),
              onEnd: () => setState(() => _sumiu = true),
              child: _cena(),
            ),
          ),
      ],
    );
  }

  Widget _cena() => Semantics(
        label: 'Focuss, abrindo',
        child: GestureDetector(
          behavior: HitTestBehavior.opaque,
          onTap: _pular,
          child: Material(
            color: _foco,
            child: AnimatedBuilder(
              animation: _tempo,
              builder: (context, miolo) {
                final t = _tempo.value;
                final chega = Curves.easeOutBack.transform(_entre(t, .48, .72));
                final texto = Curves.easeOut.transform(_entre(t, .62, .8));
                return CustomPaint(
                  painter: _Barulho(t),
                  child: SizedBox.expand(
                    child: Column(
                      children: [
                        const Spacer(flex: 5),
                        SizedBox.square(
                          dimension: 176,
                          child: Center(child: Transform.scale(scale: chega, child: miolo)),
                        ),
                        const SizedBox(height: 34),
                        Opacity(
                          opacity: texto,
                          child: const Text(
                            'Uma coisa\nde cada vez.',
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              fontFamily: 'Gabarito',
                              fontVariations: [FontVariation('wght', 800)],
                              fontSize: 42,
                              height: 1.05,
                              letterSpacing: -0.8,
                              color: Colors.white,
                            ),
                          ),
                        ),
                        Expanded(
                          flex: 4,
                          child: _terminou && !widget.pronto
                              ? const Align(
                                  alignment: Alignment(0, .3),
                                  child: Text(
                                    'Conectando ao servidor…',
                                    style: TextStyle(color: Colors.white, fontSize: 16),
                                  ),
                                )
                              : const SizedBox(),
                        ),
                      ],
                    ),
                  ),
                );
              },
              child: const Miolo(tamanho: 118),
            ),
          ),
        ),
      );
}

/// Quanto do trecho [de, ate] já passou, de 0 a 1.
double _entre(double t, double de, double ate) => ((t - de) / (ate - de)).clamp(0.0, 1.0);

class _Palavra {
  _Palavra(String texto, double tamanho, this.x, this.y, this.giro, this.atraso)
      : desenho = TextPainter(
          text: TextSpan(
            text: texto,
            style: TextStyle(
              fontFamily: 'Gabarito',
              fontVariations: const [FontVariation('wght', 600)],
              fontSize: tamanho,
              color: _tinta,
            ),
          ),
          textDirection: TextDirection.ltr,
        )..layout();

  final TextPainter desenho;
  final double x, y, giro, atraso; // x e y de 0 a 1 na tela
}

class _Barulho extends CustomPainter {
  _Barulho(this.t);

  final double t;

  static const _texto = 'a célula é a menor unidade dos seres vivos será que tranquei a porta o '
      'núcleo guarda o material genético que fome a mitocôndria libera a energia dos alimentos só '
      'um vídeo rápido o ribossomo produz proteínas a prova é quinta ou sexta a membrana controla '
      'o que entra e o que sai li essa linha três vezes';

  static final List<_Palavra> _palavras = () {
    final acaso = Random(4);
    final textos = _texto.split(' ').where((p) => p.length > 2).toList();
    const colunas = 4;
    final linhas = (textos.length * 1.6 / colunas).ceil();
    return [
      for (var i = 0; i < linhas * colunas; i++)
        _Palavra(
          textos[i % textos.length],
          19 + acaso.nextDouble() * 17,
          (i % colunas + .2 + acaso.nextDouble() * .6) / colunas,
          (i ~/ colunas + .2 + acaso.nextDouble() * .6) / linhas,
          (acaso.nextDouble() - .5) * .34,
          acaso.nextDouble() * .16,
        ),
    ];
  }();

  @override
  void paint(Canvas tela, Size area) {
    // Mesmas contas da coluna: o centro do Miolo, para o círculo fechar exatamente atrás dele.
    final livre = max(0.0, area.height - 176 - 34 - 88);
    final centro = Offset(area.width / 2, livre * 5 / 9 + 88);
    final fecha = Curves.easeInOutCubic.transform(_entre(t, .34, .62));
    final cheio = area.longestSide * 1.1;
    tela.drawCircle(centro, cheio + (88 - cheio) * fecha, Paint()..color = _barulho);
    if (t > .75) return;
    for (final p in _palavras) {
      final cai = Curves.easeIn.transform(_entre(t, .28 + p.atraso, .52 + p.atraso));
      if (cai == 1) continue;
      final treme = sin(t * 34 + p.x * 40) * 2.5 * (1 - cai);
      tela
        ..save()
        ..translate(p.x * area.width + treme, p.y * area.height + cai * area.height)
        ..rotate(p.giro * (1 + cai * 5));
      p.desenho.paint(tela, Offset(-p.desenho.width / 2, -p.desenho.height / 2));
      tela.restore();
    }
  }

  @override
  bool shouldRepaint(_Barulho antigo) => antigo.t != t;
}
