import 'package:material_ui/material_ui.dart';

import '../api/modelos.dart';
import '../estado.dart';
import '../miolo.dart';
import '../tema.dart';

/// Sessão de revisão: um cartão por vez, quatro botões (W03).
class RevisaoTela extends StatefulWidget {
  const RevisaoTela({super.key});

  @override
  State<RevisaoTela> createState() => _RevisaoTelaState();
}

class _RevisaoTelaState extends State<RevisaoTela> {
  List<Cartao>? _fila;
  int _posicao = 0;
  bool _mostrandoResposta = false;
  bool _enviando = false;
  int? _xpPulo;
  String? _erro;
  Resumo? _resumo;
  final List<Conquista> _conquistas = [];

  static const _botoes = [
    ('ERREI', 'Errei', Cores.vermelho),
    ('DIFICIL', 'Difícil', Cores.laranja),
    ('BOM', 'Bom', Cores.roxo),
    ('FACIL', 'Fácil', Cores.verde),
  ];

  @override
  void initState() {
    super.initState();
    _iniciar();
  }

  Future<void> _iniciar() async {
    try {
      final lista = await estado.api.json('POST', '/api/sessao/iniciar') as List;
      if (!mounted) return;
      setState(() => _fila = lista.map((e) => Cartao.fromJson(e as Json)).toList());
      if (_fila!.isEmpty) Navigator.of(context).pop();
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _responder(Cartao cartao, String botao) async {
    setState(() => _enviando = true);
    try {
      final r = RespostaCartao.fromJson(
        await estado.api.json('POST', '/api/cartoes/${cartao.id}/responder', {'botao': botao}),
      );
      _conquistas.addAll(r.novasConquistas);
      if (r.xpGanho > 0 && estado.usuario?.modoFoco != true) {
        setState(() => _xpPulo = r.xpGanho);
        await Future<void>.delayed(const Duration(milliseconds: 600));
      }
      if (!mounted) return;
      setState(() {
        _xpPulo = null;
        _mostrandoResposta = false;
        _posicao++;
      });
      if (_posicao >= _fila!.length) {
        await _terminar('encerrar');
      } else if (r.sugerirPausa) {
        _perguntarPausa();
      }
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
    if (mounted) setState(() => _enviando = false);
  }

  Future<void> _perguntarPausa() async {
    final pausar = await showDialog<bool>(
      context: context,
      builder: (contexto) => AlertDialog(
        title: const Text('Que tal uma pausa?'),
        content: const Text(
            'Você já está estudando há um tempo. Uma pausa curta ajuda a lembrar melhor.'),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(contexto, false), child: const Text('Continuar')),
          FilledButton(
              onPressed: () => Navigator.pop(contexto, true), child: const Text('Pausar agora')),
        ],
      ),
    );
    if (pausar == true) await _terminar('pausar');
  }

  Future<void> _terminar(String acao) async {
    try {
      final r = Resumo.fromJson(await estado.api.json('POST', '/api/sessao/$acao'));
      if (mounted) setState(() => _resumo = r);
    } catch (_) {
      if (mounted) Navigator.of(context).pop(); // sem sessão aberta no servidor: só sai
    }
  }

  @override
  Widget build(BuildContext context) {
    final fila = _fila;
    final resumo = _resumo;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: fila == null || resumo != null
            ? null
            : Text('${(_posicao + 1).clamp(1, fila.length)} de ${fila.length}'),
        centerTitle: true,
        leading: resumo != null
            ? null
            : TextButton(onPressed: () => _terminar('pausar'), child: const Text('Pausar')),
        leadingWidth: 90,
        actions: [
          if (resumo == null)
            TextButton(onPressed: () => _terminar('encerrar'), child: const Text('Encerrar')),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            children: [
              if (_erro != null) Faixa(_erro!),
              if (resumo != null)
                Expanded(child: ResumoSessao(resumo: resumo, conquistas: _conquistas))
              else if (fila == null)
                const Expanded(child: Center(child: CircularProgressIndicator()))
              else if (_posicao < fila.length)
                ..._cartaoAtual(fila, fila[_posicao])
              else
                const Expanded(child: Center(child: CircularProgressIndicator())),
            ],
          ),
        ),
      ),
    );
  }

  List<Widget> _cartaoAtual(List<Cartao> fila, Cartao cartao) => [
        LinearProgressIndicator(value: _posicao / fila.length, borderRadius: BorderRadius.circular(4)),
        const SizedBox(height: 16),
        Expanded(
          child: SingleChildScrollView(
            child: Stack(
              children: [
                Caixa(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      const Rotulo('Pergunta'),
                      const SizedBox(height: 8),
                      Text(cartao.pergunta,
                          style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w600)),
                      if (_mostrandoResposta) ...[
                        const Divider(height: 32),
                        const Rotulo('Resposta'),
                        const SizedBox(height: 8),
                        Text(cartao.resposta, style: const TextStyle(fontSize: 16)),
                        const SizedBox(height: 8),
                        TrechoOrigem(cartao.trecho),
                      ],
                    ],
                  ),
                ),
                if (_xpPulo != null)
                  Positioned(
                    top: 10,
                    right: 14,
                    child: Text('+$_xpPulo XP',
                        style: const TextStyle(
                            color: Cores.ouro, fontWeight: FontWeight.w800, fontSize: 18)),
                  ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        if (_mostrandoResposta)
          GridView.count(
            crossAxisCount: 2,
            shrinkWrap: true,
            mainAxisSpacing: 10,
            crossAxisSpacing: 10,
            childAspectRatio: 3.4,
            physics: const NeverScrollableScrollPhysics(),
            children: [
              for (final (nome, rotulo, cor) in _botoes)
                FilledButton(
                  style: FilledButton.styleFrom(backgroundColor: cor),
                  onPressed: _enviando ? null : () => _responder(cartao, nome),
                  child: Text(rotulo),
                ),
            ],
          )
        else
          SizedBox(
            width: double.infinity,
            child: FilledButton(
              onPressed: () => setState(() => _mostrandoResposta = true),
              child: const Text('Mostrar resposta'),
            ),
          ),
      ];
}

class ResumoSessao extends StatelessWidget {
  const ResumoSessao({super.key, required this.resumo, required this.conquistas});

  final Resumo resumo;
  final List<Conquista> conquistas;

  @override
  Widget build(BuildContext context) => ListView(
        children: [
          const SizedBox(height: 24),
          const Center(child: Miolo(humor: Humor.comemorando, tamanho: 110)),
          const SizedBox(height: 12),
          Text(resumo.mensagem,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w700)),
          const SizedBox(height: 16),
          Row(
            children: [
              _numero(context, '${resumo.respondidos}', 'respondidos'),
              _numero(context, '${resumo.acertos}', 'acertos'),
              _numero(context, '+${resumo.xpGanho}', 'XP'),
              _numero(context, '${resumo.minutos}', 'min'),
            ],
          ),
          if (resumo.restantes > 0) ...[
            const SizedBox(height: 12),
            Suave(
                'Ainda ${plural(resumo.restantes, 'cartão fica', 'cartões ficam')} para hoje.',
                centro: true),
          ],
          for (final c in conquistas) ...[
            const SizedBox(height: 12),
            Caixa(
              child: Row(children: [
                const Icon(Icons.emoji_events, color: Cores.ouro),
                const SizedBox(width: 8),
                Expanded(child: Text('${c.titulo}: ${c.descricao}')),
              ]),
            ),
          ],
          const SizedBox(height: 20),
          FilledButton(onPressed: () => Navigator.of(context).pop(), child: const Text('Voltar')),
        ],
      );

  Widget _numero(BuildContext context, String valor, String rotulo) => Expanded(
        child: Card(
          elevation: 0,
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 12),
            child: Column(children: [
              Text(valor, style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
              Suave(rotulo, tamanho: 12),
            ]),
          ),
        ),
      );
}
