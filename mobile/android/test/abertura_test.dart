import 'package:flutter_test/flutter_test.dart';
import 'package:focuss/telas/abertura.dart';
import 'package:material_ui/material_ui.dart';

Widget _app({required bool pronto, bool semAnimacao = false}) => MediaQuery(
      data: MediaQueryData(disableAnimations: semAnimacao, size: const Size(390, 844)),
      child: MaterialApp(
        home: Abertura(pronto: pronto, proxima: const Text('login')),
      ),
    );

void main() {
  testWidgets('mostra a abertura e depois o login', (t) async {
    await t.pumpWidget(_app(pronto: true));
    expect(find.text('login'), findsNothing);
    await t.pump(const Duration(milliseconds: 2300));
    await t.pump(const Duration(milliseconds: 400));
    await t.pump();
    expect(find.text('login'), findsOneWidget);
    expect(find.text('Uma coisa\nde cada vez.'), findsNothing); // a abertura saiu de cena
  });

  testWidgets('um toque pula', (t) async {
    await t.pumpWidget(_app(pronto: true));
    await t.pump(const Duration(milliseconds: 200));
    await t.tap(find.byType(Abertura));
    await t.pump();
    await t.pump(const Duration(milliseconds: 400));
    expect(find.text('login'), findsOneWidget);
  });

  testWidgets('servidor lento: avisa e espera', (t) async {
    await t.pumpWidget(_app(pronto: false));
    await t.pump(const Duration(milliseconds: 2300));
    await t.pump();
    expect(find.text('Conectando ao servidor…'), findsOneWidget);
    await t.pumpWidget(_app(pronto: true));
    await t.pump(const Duration(milliseconds: 400));
    expect(find.text('login'), findsOneWidget);
  });

  testWidgets('sem animações, passa rápido', (t) async {
    await t.pumpWidget(_app(pronto: true, semAnimacao: true));
    await t.pump(const Duration(milliseconds: 650));
    await t.pump(const Duration(milliseconds: 400));
    expect(find.text('login'), findsOneWidget);
  });
}
