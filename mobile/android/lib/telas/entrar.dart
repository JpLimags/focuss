import 'package:material_ui/material_ui.dart';

import '../estado.dart';
import '../miolo.dart';
import '../tema.dart';

enum _Modo { entrar, cadastro, esqueci }

/// Entrar, criar conta e pedir link de nova senha (W01).
class EntrarTela extends StatefulWidget {
  const EntrarTela({super.key});

  @override
  State<EntrarTela> createState() => _EntrarTelaState();
}

class _EntrarTelaState extends State<EntrarTela> {
  var _modo = _Modo.entrar;
  final _nome = TextEditingController();
  final _email = TextEditingController();
  final _senha = TextEditingController();
  String? _erro;
  String? _aviso;
  bool _enviando = false;

  @override
  void dispose() {
    _nome.dispose();
    _email.dispose();
    _senha.dispose();
    super.dispose();
  }

  String get _subtitulo => switch (_modo) {
        _Modo.entrar => 'Estude um pouco por dia, no seu ritmo.',
        _Modo.cadastro => 'Crie sua conta para guardar seus materiais e seu progresso.',
        _Modo.esqueci => 'Digite o e-mail da sua conta. Enviamos um link para criar uma senha nova.',
      };

  String get _textoBotao => switch (_modo) {
        _Modo.entrar => 'Entrar',
        _Modo.cadastro => 'Criar conta',
        _Modo.esqueci => 'Enviar link',
      };

  void _trocar(_Modo modo) => setState(() {
        _modo = modo;
        _erro = null;
        _aviso = null;
      });

  Future<void> _confirmar() async {
    setState(() {
      _erro = null;
      _aviso = null;
      _enviando = true;
    });
    final email = _email.text.trim();
    try {
      switch (_modo) {
        case _Modo.entrar:
          await estado.entrar(email, _senha.text);
        case _Modo.cadastro:
          await estado.cadastrar(_nome.text.trim(), email, _senha.text);
        case _Modo.esqueci:
          await estado.pedirNovaSenha(email);
          _aviso = 'Se houver uma conta com esse e-mail, enviamos um link para criar uma '
              'senha nova. Confira também a caixa de spam.';
          _modo = _Modo.entrar;
      }
    } catch (erro) {
      _erro = estado.mensagem(erro);
    }
    if (mounted) setState(() => _enviando = false);
  }

  @override
  Widget build(BuildContext context) {
    final cores = Theme.of(context).colorScheme;
    return Scaffold(
      body: SafeArea(
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            const SizedBox(height: 32),
            Row(children: [
              Miolo(humor: _modo == _Modo.esqueci ? Humor.confuso : Humor.feliz, tamanho: 72),
              const SizedBox(width: 12),
              Text('Focuss',
                  style: TextStyle(fontSize: 34, fontWeight: FontWeight.w800, color: cores.primary)),
            ]),
            const SizedBox(height: 6),
            Suave(_subtitulo, tamanho: 16),
            const SizedBox(height: 20),
            if (_modo != _Modo.esqueci) ...[
              SegmentedButton<_Modo>(
                segments: const [
                  ButtonSegment(value: _Modo.entrar, label: Text('Entrar')),
                  ButtonSegment(value: _Modo.cadastro, label: Text('Criar conta')),
                ],
                selected: {_modo},
                onSelectionChanged: (s) => _trocar(s.first),
              ),
              const SizedBox(height: 16),
            ],
            if (_erro != null) Faixa(_erro!),
            if (_aviso != null) Faixa(_aviso!, erro: false),
            if (_modo == _Modo.cadastro) ...[
              TextField(
                controller: _nome,
                decoration: const InputDecoration(labelText: 'Seu nome'),
                textCapitalization: TextCapitalization.words,
                autofillHints: const [AutofillHints.name],
              ),
              const SizedBox(height: 12),
            ],
            TextField(
              controller: _email,
              decoration: const InputDecoration(labelText: 'E-mail'),
              keyboardType: TextInputType.emailAddress,
              autocorrect: false,
              autofillHints: const [AutofillHints.email],
            ),
            if (_modo != _Modo.esqueci) ...[
              const SizedBox(height: 12),
              TextField(
                controller: _senha,
                decoration: const InputDecoration(labelText: 'Senha'),
                obscureText: true,
                autofillHints: [
                  _modo == _Modo.cadastro ? AutofillHints.newPassword : AutofillHints.password,
                ],
                onSubmitted: (_) => _confirmar(),
              ),
            ],
            const SizedBox(height: 20),
            FilledButton(
              onPressed: _enviando ? null : _confirmar,
              child: _enviando ? girando : Text(_textoBotao),
            ),
            const SizedBox(height: 8),
            if (_modo == _Modo.entrar)
              TextButton(
                onPressed: () => _trocar(_Modo.esqueci),
                child: const Text('Esqueci minha senha'),
              ),
            if (_modo == _Modo.esqueci)
              TextButton(
                onPressed: () => _trocar(_Modo.entrar),
                child: const Text('Voltar para o login'),
              ),
          ],
        ),
      ),
    );
  }
}
