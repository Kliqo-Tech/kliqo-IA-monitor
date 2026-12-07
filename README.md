# kliqo-ia-monitor

> Suas cotas de IA, sem surpresas.

Aplicativo desktop que mostra, num só lugar, quanto você já consumiu e quanto ainda tem disponível em **Claude Code**, **Codex** e **Gemini CLI**. Tudo roda **localmente**: sem servidor, sem cadastro, sem telemetria.

Feito em **Python 3.10+ e PySide6 (Qt 6)**, com a identidade visual do Kliqo Downloader: paleta neutra com destaque índigo, fonte Inter, ícones Lucide e temas claro, escuro e automático. A interface é em português do Brasil.

| | |
|---|---|
| **Versão** | 0.1.0 ([CHANGELOG](CHANGELOG.md), [roteiro](docs/ROADMAP.md)) |
| **Sistemas** | macOS, Windows e Linux (validado em macOS Intel) |
| **Ferramentas** | Claude Code, Codex, Gemini CLI |
| **Dados** | Registros locais das ferramentas; cotas do Claude via sessionKey (opcional) |
| **Licença** | [MIT](LICENSE) |

## O que ele faz

- **Visão geral**: tokens da semana, cotas de 5 horas e semanal, horários de renovação e gráfico diário.
- **Insights**: consumo por período, ferramenta e modelo, com calendário e barras.
- **Conversas**: ranking das sessões por tokens no período escolhido, com projeto e título quando disponíveis.
- **Widget**: janela compacta flutuante ou presa à borda da tela, com as cotas de cada ferramenta.
- **Personalização**: temas, ferramentas exibidas no painel e no widget, intervalos de atualização.
- **Ferramentas e Sobre**: pastas de origem dos registros, privacidade e informações do sistema.

Atalho: ⌘B / Ctrl+B recolhe a barra lateral.

### Tokens e cotas são coisas diferentes

- **Tokens** vêm dos registros locais que cada ferramenta já grava no seu computador.
- **Cotas** (percentuais da assinatura) vêm da própria fonte: no Codex, de amostras nos registros; no Claude, da consulta com a sua `sessionKey`.
- Uma cota indisponível aparece como indisponível, nunca como zero.
- A semana começa na segunda-feira, no horário local.

## Instalação

Escolha entre **executar a partir do código** (mais simples) ou **gerar um aplicativo** para o seu sistema.

Requisito comum: **Python 3.10 ou superior** e Git.

```sh
git clone <url-do-repositório> kliqo-ia-monitor
cd kliqo-ia-monitor
```

### Executar a partir do código

#### macOS

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python desktop.py
```

#### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python desktop.py
```

Se o PowerShell bloquear o script de ativação, rode antes
`Set-ExecutionPolicy -Scope Process RemoteSigned`.

#### Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python desktop.py
```

Em algumas distribuições o Qt precisa de bibliotecas do sistema (por exemplo `libxcb-cursor0` no Debian/Ubuntu) caso a janela não abra.

### Gerar o aplicativo (PyInstaller)

Execute na raiz do projeto, **no próprio sistema de destino** e com o Python da arquitetura desejada. A saída vai sempre para `dist`, sem subpastas por versão. Os mesmos comandos estão como comentários no `.env`. [Manual do PyInstaller](https://pyinstaller.org/en/stable/)

#### macOS

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pyinstaller
.venv/bin/python -m PyInstaller --noconfirm --onedir --windowed --distpath dist --name kliqo-ia-monitor --icon kliqo/assets/kliqo-app.icns --add-data "kliqo/assets:kliqo/assets" desktop.py
codesign --verify --deep --strict dist/kliqo-ia-monitor.app
```

Resultado: `dist/kliqo-ia-monitor.app`. Use Python `x86_64` para Intel ou `arm64` para Apple Silicon. Se existir também a pasta `dist/kliqo-ia-monitor`, pode removê-la depois de testar o `.app`.

#### Windows (PowerShell)

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --onedir --windowed --distpath dist --name kliqo-ia-monitor --add-data "kliqo/assets:kliqo/assets" desktop.py
.\dist\kliqo-ia-monitor\kliqo-ia-monitor.exe
```

#### Linux

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pyinstaller
.venv/bin/python -m PyInstaller --noconfirm --onedir --distpath dist --name kliqo-ia-monitor --add-data "kliqo/assets:kliqo/assets" desktop.py
./dist/kliqo-ia-monitor/kliqo-ia-monitor
```

No Windows e no Linux, distribua a pasta `dist/kliqo-ia-monitor` inteira: ela inclui as bibliotecas usadas pelo executável.

## Primeiro uso

1. Abra o aplicativo. Ele lê os registros que Claude Code, Codex e Gemini CLI já gravam em `~/.claude`, `~/.codex` e `~/.gemini` (o Codex respeita `CODEX_HOME`).
2. Confira em **Ferramentas** quais pastas foram encontradas.
3. Opcional, para as cotas do Claude: em **Personalização → Cotas do Claude**, cole a `sessionKey` e clique em **Salvar e consultar**.
4. Na **Visão geral**, clique em **Fixar widget** para abrir a janela compacta.

## Configuração

### Atualização automática

Em **Personalização → Atualização automática**, escolha separadamente o intervalo dos registros locais (padrão: 2 minutos) e o das cotas do Claude (padrão: 5 minutos). **Desativada** deixa a fonte em modo manual. O botão **Atualizar** consulta ambas as fontes, mesmo com a coleta automática desativada.

### Widget

Em **Personalização → Widget → Posição**, escolha **Flutuante** ou uma borda lateral. Na borda, defina altura e monitor. A faixa mostra uma cota por ferramenta, priorizando a de 5 horas; clique no indicador para ver as demais cotas. Painel e widget têm seleção de ferramentas independente.

### Cotas do Claude (sessionKey)

A `sessionKey` autentica a sua sessão: cole-a somente no campo do Kliqo. Ela é usada apenas na consulta de uso do Claude.

- **macOS**: guardada no Chaves do macOS.
- **Windows e Linux**: mantida em memória até fechar o aplicativo.
- **Remover chave** encerra as consultas. Se a sessão expirar, substitua a chave.
- O ID da organização é opcional quando a conta não tem ambiguidade.

## Privacidade

O monitor lê apenas metadados e contagens necessários ao monitoramento. Não copia o conteúdo das conversas nem envia dados a um servidor. A única consulta de rede é a de cotas do Claude, e só se você informar a `sessionKey`.

## Desenvolvimento

```sh
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q kliqo desktop.py
python -m pytest
```

Os testes usam pastas e preferências temporárias e não leem seus registros reais nem a sessionKey. Mais detalhes em [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) e [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Licença

[MIT](LICENSE). Ícones [Lucide](https://lucide.dev) (ISC), fonte [Inter](https://rsms.me/inter/) (SIL OFL 1.1) e marcas das ferramentas de [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT); as licenças acompanham `kliqo/assets`.
