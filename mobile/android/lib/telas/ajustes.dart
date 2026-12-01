import 'package:material_ui/material_ui.dart';

import '../api/modelos.dart';
import '../estado.dart';
import '../tema.dart';

/// Modo foco, sair e excluir a conta.
class AjustesTela extends StatefulWidget {
  const AjustesTela({super.key});

  @override
  State<AjustesTela> createState() => _AjustesTelaState();
}

class _AjustesTelaState extends State<AjustesTela> {
  String? _erro;

  Future<void> _mudarFoco(bool ligado) async {
    try {
      await estado.definirModoFoco(ligado);
      if (mounted) setState(() => _erro = null);
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Ajustes')),
        body: ListenableBuilder(
          listenable: estado,
          builder: (context, _) {
            final eu = estado.usuario;
            return ListView(
              padding: const EdgeInsets.all(16),
              children: [
                if (_erro != null) Faixa(_erro!),
                if (eu != null)
                  Caixa(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(eu.nome, style: titulo),
                        Suave(eu.email),
                      ],
                    ),
                  ),
                const SizedBox(height: 14),
                if (eu != null)
                  Caixa(
                    child: SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Modo foco', style: titulo),
                      subtitle: const Text('Desliga animações e efeitos durante o estudo. '
                          'Seu XP e sua agenda continuam iguais.'),
                      value: eu.modoFoco,
                      onChanged: _mudarFoco,
                    ),
                  ),
                const SizedBox(height: 14),
                Caixa(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      const Text('Aparência', style: titulo),
                      const SizedBox(height: 10),
                      SegmentedButton<ThemeMode>(
                        segments: const [
                          ButtonSegment(value: ThemeMode.system, label: Text('Automático')),
                          ButtonSegment(value: ThemeMode.light, label: Text('Claro')),
                          ButtonSegment(value: ThemeMode.dark, label: Text('Escuro')),
                        ],
                        selected: {estado.tema},
                        showSelectedIcon: false,
                        onSelectionChanged: (s) => estado.definirTema(s.first),
                      ),
                      const SizedBox(height: 8),
                      const Suave('Automático segue o tema do celular.', tamanho: 12),
                    ],
                  ),
                ),
                const SizedBox(height: 14),
                FilledButton.tonal(onPressed: estado.sair, child: const Text('Sair')),
                const SizedBox(height: 10),
                TextButton(
                  style: TextButton.styleFrom(foregroundColor: Cores.vermelho),
                  onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(
                    builder: (_) => const ExcluirContaTela(),
                    fullscreenDialog: true,
                  )),
                  child: const Text('Excluir minha conta'),
                ),
                const SizedBox(height: 20),
                Suave('Servidor: ${estado.api.base}', tamanho: 12, centro: true),
              ],
            );
          },
        ),
      );
}

/// Mostra o que será apagado e pede a senha (RF03).
class ExcluirContaTela extends StatefulWidget {
  const ExcluirContaTela({super.key});

  @override
  State<ExcluirContaTela> createState() => _ExcluirContaTelaState();
}

class _ExcluirContaTelaState extends State<ExcluirContaTela> {
  ResumoExclusao? _resumo;
  final _senha = TextEditingController();
  String? _erro;
  bool _enviando = false;

  @override
  void initState() {
    super.initState();
    _carregar();
  }

  @override
  void dispose() {
    _senha.dispose();
    super.dispose();
  }

  Future<void> _carregar() async {
    try {
      final r = ResumoExclusao.fromJson(await estado.api.json('GET', '/api/eu/exclusao'));
      if (mounted) setState(() => _resumo = r);
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
  }

  Future<void> _excluir() async {
    setState(() => _enviando = true);
    try {
      await estado.api.json('POST', '/api/eu/excluir', {'senha': _senha.text});
      if (!mounted) return;
      Navigator.of(context).pop();
      await estado.contaExcluida();
      return;
    } catch (erro) {
      if (mounted) setState(() => _erro = estado.mensagem(erro));
    }
    if (mounted) setState(() => _enviando = false);
  }

  @override
  Widget build(BuildContext context) {
    final r = _resumo;
    return Scaffold(
      appBar: AppBar(title: const Text('Excluir conta')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (_erro != null) Faixa(_erro!),
          if (r != null)
            Caixa(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('Isto será apagado para sempre', style: titulo),
                  const SizedBox(height: 8),
                  Text('${plural(r.documentos, 'material', 'materiais')}, '
                      '${plural(r.cartoes, 'cartão', 'cartões')}, '
                      '${plural(r.revisoes, 'revisão', 'revisões')}, '
                      '${r.xpTotal} XP e ${plural(r.conquistas, 'conquista', 'conquistas')}.'),
                ],
              ),
            ),
          const SizedBox(height: 14),
          TextField(
            controller: _senha,
            obscureText: true,
            decoration: const InputDecoration(labelText: 'Confirme com sua senha'),
            onChanged: (_) => setState(() {}),
          ),
          const SizedBox(height: 14),
          FilledButton(
            style: FilledButton.styleFrom(backgroundColor: Cores.vermelho),
            onPressed: _senha.text.isEmpty || _enviando ? null : _excluir,
            child: _enviando ? girando : const Text('Excluir conta'),
          ),
        ],
      ),
    );
  }
}
