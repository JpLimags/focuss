# Focuss para Android (Flutter)

App Android que conversa com a mesma API do site (`src/focuss/api`). Não tem lógica de
negócio própria: SM-2, XP, correção da trilha e geração com IA ficam no servidor.

## Rodar

1. Suba a API na raiz do repositório:
   ```bash
   uvicorn focuss.api.app:criar_app --factory --port 8000
   ```
2. Com um emulador aberto (ou celular conectado por USB):
   ```bash
   cd mobile/android
   flutter pub get
   flutter run
   ```

No emulador, `http://10.0.2.2:8000` já é o computador (é o padrão). Num celular de verdade,
na mesma rede Wi-Fi, suba a API com `--host 0.0.0.0` e passe o IP do computador:

```bash
flutter run --dart-define=FOCUSS_API_URL=http://192.168.0.10:8000
```

Gerar o APK: `flutter build apk --dart-define=FOCUSS_API_URL=...`

## Testes

```bash
flutter analyze
flutter test
```

Os testes cobrem o cookie da sessão (guardar, reenviar e esquecer no logout), as mensagens
de erro da API, a leitura do JSON e a tela de "Esqueci minha senha".

## Telas

| Aba | O que faz |
|---|---|
| Abertura | Carregamento de 2 s enquanto confere o login; um toque pula |
| Entrar | Login, criar conta, "Esqueci minha senha" (o link chega por e-mail e abre no site) |
| Hoje | Nível, XP, sequência, revisão do dia, próxima etapa da trilha, missões |
| Trilha | Etapas por material; gerar e aprovar itens; jogar a etapa com correção na hora |
| Materiais | Enviar PDF, gerar cartões (com tópico opcional), aprovar/editar/excluir rascunhos |
| Progresso | Barra do nível, números, atividade de 4 semanas, conquistas |
| Ajustes | Modo foco, sair, excluir conta |

## Organização

```
lib/
  main.dart          entrada, abas e troca login/app
  estado.dart        usuário logado (ChangeNotifier)
  tema.dart          cores do site, tema claro/escuro e peças comuns
  api/cliente.dart   http + cookie da sessão + mensagens de erro da API
  api/modelos.dart   classes iguais aos esquemas de src/focuss/api/esquemas.py
  telas/             uma tela por arquivo
test/                cliente, modelos e tela de login
```

## Limitações conhecidas

- A versão final (`--release`) só aceita a API em `https`; a de desenvolvimento aceita `http`.
- O APK final é assinado com a chave apontada em `android/key.properties`, que fica fora do git.
  Sem esse arquivo, o build usa a chave de teste. Guarde uma cópia da chave: sem ela não dá
  para atualizar o app já instalado.
- Redefinir a senha acontece no site (o link do e-mail abre o navegador).
