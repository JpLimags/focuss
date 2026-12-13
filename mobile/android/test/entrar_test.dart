import 'package:flutter_test/flutter_test.dart';
import 'package:focuss/api/cliente.dart';
import 'package:focuss/estado.dart';
import 'package:focuss/telas/entrar.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  final pedidos = <String>[];

  setUpAll(() {
    estado = Estado(Cliente(
      base: Uri.parse('http://teste'),
      http: MockClient((pedido) async {
        pedidos.add('${pedido.method} ${pedido.url.path} ${pedido.body}');
        return http.Response('{"mensagem":"ok"}', 202);
      }),
    ));
  });

  testWidgets('esqueci minha senha pede o link e volta para o login com aviso', (t) async {
    await t.pumpWidget(const MaterialApp(home: EntrarTela()));

    await t.tap(find.text('Esqueci minha senha'));
    await t.pump();
    expect(find.text('Enviar link'), findsOneWidget);
    expect(find.text('Senha'), findsNothing);

    await t.enterText(find.byType(TextField), ' ana@ex.com ');
    await t.tap(find.text('Enviar link'));
    // o Miolo anima sem parar, então pumpAndSettle nunca terminaria
    await t.pump();
    await t.pump(const Duration(milliseconds: 500));

    expect(pedidos.single, 'POST /api/senha/esqueci {"email":"ana@ex.com"}');
    expect(find.textContaining('Se houver uma conta com esse e-mail'), findsOneWidget);
    expect(find.text('Entrar'), findsWidgets);
  });
}
