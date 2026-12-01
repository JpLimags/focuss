import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:focuss/api/cliente.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  final base = Uri.parse('http://10.0.2.2:8000');

  test('guarda o cookie da sessão e manda de volta nos próximos pedidos', () async {
    final cookiesRecebidos = <String?>[];
    final servidor = MockClient((pedido) async {
      cookiesRecebidos.add(pedido.headers['Cookie']);
      if (pedido.url.path == '/api/login') {
        return http.Response('{"ok":true}', 200, headers: {
          'set-cookie': 'session=abc.123; path=/; Max-Age=1209600; httponly; samesite=lax',
        });
      }
      return http.Response('{}', 200);
    });
    final armazem = ArmazemMemoria();
    final cliente = Cliente(base: base, http: servidor, armazem: armazem);

    await cliente.json('POST', '/api/login', {'email': 'a@ex.com', 'senha': 'x'});
    await cliente.json('GET', '/api/eu');

    expect(cookiesRecebidos, [null, 'session=abc.123']);
    expect(armazem.cookie, 'session=abc.123');
  });

  test('esquece o cookie quando o servidor limpa a sessão', () async {
    final servidor = MockClient((_) async => http.Response('', 204, headers: {
          'set-cookie': 'session=null; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT; httponly',
        }));
    final armazem = ArmazemMemoria()..cookie = 'session=antigo';
    final cliente = Cliente(base: base, http: servidor, armazem: armazem);
    await cliente.carregarSessao();
    expect(cliente.temSessao, isTrue);

    expect(await cliente.json('POST', '/api/logout'), isNull);

    expect(cliente.temSessao, isFalse);
    expect(armazem.cookie, isNull);
  });

  test('transforma o erro da API numa mensagem para a tela', () async {
    final servidor = MockClient((_) async => http.Response(
          jsonEncode({'detail': 'E-mail ou senha incorretos.'}),
          401,
          headers: {'content-type': 'application/json; charset=utf-8'},
        ));
    final cliente = Cliente(base: base, http: servidor);

    expect(
      () => cliente.json('POST', '/api/login', {}),
      throwsA(isA<ErroApi>()
          .having((e) => e.status, 'status', 401)
          .having((e) => e.mensagem, 'mensagem', 'E-mail ou senha incorretos.')),
    );
  });

  test('mensagens de erro: texto, validação e corpo vazio', () {
    List<int> b(String s) => utf8.encode(s);
    expect(Cliente.mensagemDeErro(b('{"detail":"Não encontrado."}'), 404), 'Não encontrado.');
    expect(Cliente.mensagemDeErro(b('{"detail":[{"msg":"Field required"}]}'), 422), 'Field required');
    expect(Cliente.mensagemDeErro(const [], 500), 'Algo deu errado (erro 500).');
  });

  test('sem conexão vira ErroApi com status 0', () async {
    final servidor = MockClient((_) async => throw http.ClientException('recusado'));
    final cliente = Cliente(base: base, http: servidor);
    expect(
      () => cliente.json('GET', '/api/eu'),
      throwsA(isA<ErroApi>().having((e) => e.status, 'status', 0)),
    );
  });
}
