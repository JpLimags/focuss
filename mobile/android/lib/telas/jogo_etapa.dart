import 'package:material_ui/material_ui.dart';

import '../api/modelos.dart';
import '../estado.dart';
import '../miolo.dart';
import '../tema.dart';

/// Responder os itens de uma etapa, um por vez, com correção na hora.
class JogoEtapaTela extends StatefulWidget {
  const JogoEtapaTela({super.key, required this.etapaId});

  final int etapaId;

  @override
  State<JogoEtapaTela> createState() => _JogoEtapaTelaState();
}

class _JogoEtapaTelaState extends State<JogoEtapaTela> {
  InicioEtapa? _inicio;
  int _posicao = 0;
  String? _escolha;
  Correcao? _correcao;
  bool _enviando = false;
  String? _erro;
  ResultadoEtapa? _resultado;
  final _lacuna = TextEditingController();
  final _focoLacuna = FocusNode();

  @override
  void initState() {
    super.initState();
    _iniciar();
  }

  @override
  void dispose() {
    _lacuna.dispose();
    _focoLacuna.dispose();
    super.dispose();
  }

  Future<void> _iniciar() async {
    try {
      final inicio = InicioEtapa.fromJson(
          await estado.api.json('POST', '/api/etapas/${widget.etapaId}/iniciar'));
      if (mounted) setState(() => _inicio = inicio);
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _responder(ItemJogo item, String resposta) async {
    final inicio = _inicio;
    resposta = resposta.trim();
    if (inicio == null || _correcao != null || _enviando || resposta.isEmpty) return;
    setState(() {
      _enviando = true;
      _escolha = resposta;
    });
    try {
      final c = Correcao.fromJson(await estado.api.json(
        'POST',
        '/api/tentativas/${inicio.tentativaId}/responder',
        {'item_id': item.id, 'resposta': resposta},
      ));
      if (mounted) setState(() => _correcao = c);
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
    if (mounted) setState(() => _enviando = false);
  }

  Future<void> _avancar() async {
    final inicio = _inicio!;
    if (_posicao + 1 >= inicio.itens.length) return _finalizar();
    setState(() {
      _correcao = null;
      _escolha = null;
      _lacuna.clear();
      _posicao++;
    });
    if (inicio.itens[_posicao].tipo == TipoItem.lacuna) _focoLacuna.requestFocus();
  }

  Future<void> _finalizar() async {
    final inicio = _inicio;
    if (inicio == null) return Navigator.of(context).pop();
    try {
      final r = ResultadoEtapa.fromJson(
          await estado.api.json('POST', '/api/tentativas/${inicio.tentativaId}/finalizar'));
      estado.atualizarUsuario();
      if (mounted) setState(() => _resultado = r);
    } catch (_) {
      if (mounted) Navigator.of(context).pop();
    }
  }

  @override
  Widget build(BuildContext context) {
    final inicio = _inicio;
    final resultado = _resultado;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Text(inicio?.titulo ?? ''),
        actions: [
          if (resultado == null) TextButton(onPressed: _finalizar, child: const Text('Sair')),
        ],
      ),
      body: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              if (_erro != null) Faixa(_erro!),
              if (resultado != null)
                Expanded(child: ResultadoEtapaVista(resultado: resultado))
              else if (inicio == null || _posicao >= inicio.itens.length)
                const Expanded(child: Center(child: CircularProgressIndicator()))
              else ...[
                LinearProgressIndicator(
                  value: _posicao / inicio.itens.length,
                  borderRadius: BorderRadius.circular(4),
                ),
                const SizedBox(height: 6),
                Suave(
                  'Acerte ${inicio.acertosParaPassar} de ${inicio.itens.length} '
                  'para liberar a próxima etapa',
                  tamanho: 12,
                ),
                const SizedBox(height: 12),
                Expanded(child: SingleChildScrollView(child: _item(inicio.itens[_posicao]))),
                const SizedBox(height: 12),
                ?_rodape(inicio, inicio.itens[_posicao]),
              ],
            ],
          ),
        ),
      ),
    );
  }

  Widget _item(ItemJogo item) => Caixa(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Rotulo(item.tipo.rotulo),
            const SizedBox(height: 8),
            _enunciado(item),
            const SizedBox(height: 16),
            ...switch (item.tipo) {
              TipoItem.multipla => [
                  for (final (i, alt) in (item.alternativas ?? const <String>[]).indexed)
                    _alternativa(item, alt, '$i'),
                ],
              TipoItem.vf => [
                  _alternativa(item, 'Verdadeiro', 'V'),
                  _alternativa(item, 'Falso', 'F'),
                ],
              TipoItem.lacuna => [_campoLacuna(item)],
            },
            if (_correcao != null) ...[const SizedBox(height: 12), _painelCorrecao(_correcao!)],
          ],
        ),
      );

  /// Mostra o "___" da lacuna como um espaço destacado (ou a resposta, depois de corrigir).
  Widget _enunciado(ItemJogo item) {
    const estilo = TextStyle(fontSize: 20, fontWeight: FontWeight.w600);
    final partes = item.enunciado.split(marcaLacuna);
    if (item.tipo != TipoItem.lacuna || partes.length != 2) {
      return Text(item.enunciado, style: estilo);
    }
    final cor = Theme.of(context).colorScheme.primary;
    return Text.rich(TextSpan(style: estilo.copyWith(color: Theme.of(context).colorScheme.onSurface), children: [
      TextSpan(text: partes[0]),
      TextSpan(
        text: _correcao?.gabaritoTexto ?? '______',
        style: TextStyle(color: cor, decoration: TextDecoration.underline),
      ),
      TextSpan(text: partes[1]),
    ]));
  }

  Widget _alternativa(ItemJogo item, String texto, String valor) {
    final cores = Theme.of(context).colorScheme;
    var fundo = cores.surface;
    var borda = cores.outlineVariant;
    final c = _correcao;
    if (c != null) {
      if (valor == c.gabarito) {
        fundo = Cores.verde.withValues(alpha: 0.15);
        borda = Cores.verde;
      } else if (valor == _escolha) {
        fundo = Cores.vermelho.withValues(alpha: 0.15);
        borda = Cores.vermelho;
      }
    }
    return Padding(
      padding: const EdgeInsets.only(bottom: 10),
      child: Material(
        color: fundo,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: BorderSide(color: borda, width: 2),
        ),
        child: InkWell(
          borderRadius: BorderRadius.circular(14),
          onTap: c != null || _enviando ? null : () => _responder(item, valor),
          child: Padding(
            padding: const EdgeInsets.all(14),
            child: Text(texto, style: const TextStyle(fontSize: 16)),
          ),
        ),
      ),
    );
  }

  Widget _campoLacuna(ItemJogo item) {
    final c = _correcao;
    final cor = c == null ? null : (c.correta ? Cores.verde : Cores.vermelho);
    return TextField(
      controller: _lacuna,
      focusNode: _focoLacuna,
      autofocus: true,
      enabled: c == null,
      autocorrect: false,
      textInputAction: TextInputAction.done,
      onChanged: (_) => setState(() {}),
      onSubmitted: (texto) => _responder(item, texto),
      decoration: InputDecoration(
        hintText: 'Sua resposta',
        disabledBorder: cor == null
            ? null
            : OutlineInputBorder(
                borderRadius: BorderRadius.circular(14),
                borderSide: BorderSide(color: cor, width: 2),
              ),
      ),
    );
  }

  Widget _painelCorrecao(Correcao c) {
    final cor = c.correta ? Cores.verde : Cores.vermelho;
    return Container(
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: cor.withValues(alpha: 0.15),
        borderRadius: BorderRadius.circular(14),
      ),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(children: [
            Miolo(humor: c.correta ? Humor.comemorando : Humor.confuso, tamanho: 52),
            const SizedBox(width: 10),
            Expanded(
              child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(c.correta ? 'Acertou!' : 'Não foi dessa vez',
                    style: TextStyle(color: cor, fontWeight: FontWeight.w800, fontSize: 16)),
                if (!c.correta)
                  Text('Resposta certa: ${c.gabaritoTexto}',
                      style: const TextStyle(fontWeight: FontWeight.w600)),
              ]),
            ),
          ]),
          TrechoOrigem(c.trecho),
        ],
      ),
    );
  }

  Widget? _rodape(InicioEtapa inicio, ItemJogo item) {
    if (_correcao != null) {
      final ultimo = _posicao + 1 >= inicio.itens.length;
      return FilledButton(
          onPressed: _avancar, child: Text(ultimo ? 'Ver resultado' : 'Próximo'));
    }
    if (item.tipo == TipoItem.lacuna) {
      return FilledButton(
        onPressed: _lacuna.text.trim().isEmpty || _enviando
            ? null
            : () => _responder(item, _lacuna.text),
        child: const Text('Responder'),
      );
    }
    return null;
  }
}

class ResultadoEtapaVista extends StatelessWidget {
  const ResultadoEtapaVista({super.key, required this.resultado});

  final ResultadoEtapa resultado;

  @override
  Widget build(BuildContext context) {
    final r = resultado;
    return ListView(
      children: [
        const SizedBox(height: 24),
        Center(child: Miolo(humor: r.passou ? Humor.comemorando : Humor.confuso, tamanho: 110)),
        const SizedBox(height: 12),
        Text(r.passou ? 'Etapa concluída!' : 'Quase lá!',
            textAlign: TextAlign.center,
            style: const TextStyle(fontSize: 26, fontWeight: FontWeight.w800)),
        const SizedBox(height: 8),
        Text('Você acertou ${r.acertos} de ${r.total}.',
            textAlign: TextAlign.center, style: const TextStyle(fontSize: 18)),
        if (!r.passou) ...[
          const SizedBox(height: 8),
          Suave(
            'Precisa de ${r.acertosParaPassar} acertos para liberar a próxima. '
            'Tente de novo quando quiser.',
            centro: true,
          ),
        ],
        if (r.xpGanho > 0) ...[
          const SizedBox(height: 12),
          Text('+${r.xpGanho} XP',
              textAlign: TextAlign.center,
              style: const TextStyle(color: Cores.ouro, fontSize: 24, fontWeight: FontWeight.w800)),
        ] else if (r.passou && !r.primeiraConclusao) ...[
          const SizedBox(height: 12),
          const Suave('Você já tinha concluído esta etapa: o treino não dá XP de novo.',
              centro: true),
        ],
        if (r.subiuDeNivel) ...[
          const SizedBox(height: 12),
          Text('Subiu para o nível ${r.nivel}!',
              textAlign: TextAlign.center,
              style: TextStyle(
                  color: Theme.of(context).colorScheme.primary,
                  fontWeight: FontWeight.w800,
                  fontSize: 18)),
        ],
        for (final c in r.novasConquistas) ...[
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
        FilledButton(
          onPressed: () => Navigator.of(context).pop(),
          child: const Text('Voltar para a trilha'),
        ),
      ],
    );
  }
}
