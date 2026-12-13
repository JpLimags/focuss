# Colocar o Focuss no ar

Dois caminhos: **neste PC com túnel** (em uso) ou **na nuvem com o Modal** (alternativa pronta,
ainda não publicada).

# Neste PC, com túnel (Tailscale Funnel)

```
celular (4G ou Wi-Fi)  →  https://<nome>.<sua-rede>.ts.net  →  Docker deste PC (API + IA)
```

Gratuito e com endereço fixo. O PC precisa ficar ligado, na internet e sem suspender.

```powershell
powershell -ExecutionPolicy Bypass -File deploy\ligar.ps1      # uns 10 minutos antes
powershell -ExecutionPolicy Bypass -File deploy\desligar.ps1   # depois de usar
```

Só na primeira vez: instale o Tailscale, entre na conta, habilite o Funnel quando ele pedir e
coloque no `.env` `FOCUSS_SECRET_KEY` (texto aleatório longo, não troque depois) e
`FOCUSS_URL_BASE=https://<nome>.<sua-rede>.ts.net`.

APK do Android já apontando para o endereço:

```bash
flutter build apk --release --dart-define=FOCUSS_API_URL=https://<nome>.<sua-rede>.ts.net
```

O endereço é público e robôs o encontram em minutos; desligue quando não estiver usando. O
cadastro é aberto. Cópia de segurança do banco:
`docker compose cp api:/app/data/focuss.db copia.db`.

O túnel gratuito limita conexões vindas do mesmo lugar. Medido em 13/12/2026: 15 aparelhos no
mesmo Wi-Fi funcionaram sem falha; com 30 abrindo ao mesmo tempo, parte não conectou e precisou
tentar de novo.

Limites de uso (por conta ou endereço) ficam em `src/focuss/servicos/limites.py`.

# Na nuvem (Modal)

O site, a API e a IA rodam em containers no [Modal](https://modal.com), com endereço https
fixo que abre em qualquer celular. A placa de vídeo só liga quando alguém gera itens.

```
celular / navegador  →  site (API + banco)  →  IA (Ollama + qwen3:8b, GPU T4)
                        público, https          privado, só o site chama
```

## Custo

O plano Starter dá US$ 30 de crédito por mês, mas **pede um cartão cadastrado**. A T4 custa
cerca de US$ 0,54 por hora ligada (preços de 13/12/2026, confira em modal.com/pricing). Cada
container desliga 5 minutos depois do último uso, e nunca há mais de uma placa ligada.

Antes de publicar, defina um limite de gasto em *Usage & Billing*. O cadastro no Focuss é
aberto: qualquer pessoa com o endereço pode criar conta e gerar itens.

## Publicar

```bash
pip install -e ".[hospedagem]"
modal setup            # abre o navegador para entrar na sua conta

# Chave que assina o login. Crie uma vez só: trocar a chave desconecta todo mundo.
modal secret create focuss FOCUSS_SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")

modal deploy deploy/modal_app.py
```

No fim, o comando mostra o endereço (`https://<sua-conta>--focuss-site.modal.run`). Para
atualizar depois de mudar o código, rode só o último comando.

Para "Esqueci minha senha" mandar e-mail, o segredo `focuss` também precisa das variáveis
`FOCUSS_SMTP_*` (veja `.env.exemplo`). Sem elas, o link aparece em `modal app logs focuss`.

## No dia da apresentação

```bash
python deploy/aquecer.py ligar       # uns 10 minutos antes
python deploy/aquecer.py desligar    # logo depois
```

Não pule isto. Com a IA desligada, a primeira geração espera o modelo carregar e aquecer
(cerca de 3 minutos no teste local com uma RTX 4060; na T4 ainda não foi medido). O Modal
corta pedidos http em 150 segundos, então essa primeira geração pode aparecer como erro no
celular. Se acontecer, espere um pouco e abra a etapa de novo: os itens podem ter sido salvos.
Com a IA ligada, 6 itens levam de 10 a 15 segundos.

## Apps no celular

```bash
flutter build apk --dart-define=FOCUSS_API_URL=https://<sua-conta>--focuss-site.modal.run
```

No iPhone, troque `FOCUSS_API_URL` no `project.yml` e rode `xcodegen`.

## Dados

O banco e os índices ficam no volume `focuss-dados`. Para baixar uma cópia:
`modal volume get focuss-dados focuss.db`. O SQLite num volume serve para uma turma; para
muitos alunos ao mesmo tempo, troque por um PostgreSQL em `FOCUSS_DB_URL`.

Para tirar tudo do ar: `modal app stop focuss` (os dados continuam no volume).
