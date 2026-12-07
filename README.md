# kliqo-ia-monitor

> Suas cotas de IA, sem surpresas.

Aplicativo desktop multiplataforma (macOS, Windows e Linux) que monitora o consumo de tokens e as cotas de **Claude Code**, **Codex** e **Gemini CLI**, com processamento **100% local**: sem servidor, sem cadastro, sem telemetria.

Construído com **Python 3.10+ e PySide6 (Qt 6)**, com a mesma identidade visual do Kliqo Downloader: paleta neutra com destaque índigo, fonte Inter, ícones Lucide, barra lateral retrátil (⌘B / Ctrl+B) e temas claro, escuro e automático.

## Estado atual: v0.1.0

- Visão geral com indicadores da semana, cotas de 5 horas e semanal e gráfico diário
- Insights por período, ferramenta e modelo, e ranking de conversas por consumo
- Widget flutuante ou preso à borda da tela
- Cotas do Claude pela sessionKey, guardada no Chaves do macOS
- Página Sobre com fontes de dados, privacidade e informações do sistema

Veja o [CHANGELOG](CHANGELOG.md) e o [roteiro](docs/ROADMAP.md).

## Executar

Use Python 3.10 ou mais recente.

```sh
python -m venv .venv
# macOS e Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python desktop.py
```

Para desenvolver e rodar os testes (`python -m pytest`), veja [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) e [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

A semana começa na segunda-feira no horário local. O painel lê os registros de cada
ferramenta a cada dois minutos por padrão. Ele contabiliza tokens das últimas cinco horas
independentemente da janela de cota. No Codex, exibe cotas quando há uma amostra nos
registros com renovação futura. Planos, mensalidades e preferências são cadastrados
localmente. O monitor não copia conversas nem envia dados a um servidor.

## Atualizar métricas automaticamente

Em **Personalização → Atualização automática**, escolha separadamente o
intervalo de leitura dos registros locais e o de consulta às cotas do Claude.
**Desativada** deixa a fonte em modo manual, inclusive ao abrir o aplicativo.
O botão **Atualizar** do painel e do widget consulta ambas as fontes.

## Insights de consumo

A aba **Insights** mostra tokens de entrada e saída, dias de atividade e o dia
de maior uso no período. Use os filtros de período e fonte, escolha datas
personalizadas e alterne entre calendário e evolução em barras. O agrupamento
por modelo usa os nomes presentes nos registros locais. Quando o registro não
identifica o modelo, os tokens aparecem como **Modelo não registrado**.

## Consumo por conversa

A aba **Conversas** ordena as sessões pelo total de tokens consumidos nas
datas selecionadas. Use os filtros de período e ferramenta para ver o total,
a entrada e a saída por conversa. A lista usa títulos do histórico local e
mostra um identificador quando a conversa não tem título registrado. Cada
linha identifica a ferramenta de origem e mostra o projeto quando os registros
incluem um repositório, nome de projeto ou diretório de trabalho.

## Usar o widget

Na **Visão geral**, clique em **Fixar widget** para abrir a janela compacta
e colocá-la acima das outras janelas. O botão **Fixar** no cabeçalho permite
alternar essa opção na própria janela. Use **Personalização** para
escolher as cotas do widget e as ferramentas exibidas separadamente em cada tela.

Em **Personalização → Widget → Posição**, escolha **Flutuante** ou uma das
bordas laterais. Na borda, defina a altura e o monitor. A faixa mostra uma
cota por ferramenta, priorizando a de 5 horas quando disponível e selecionada.
Clique no indicador de uma ferramenta para ver as cotas dela ao lado da faixa.
Clique em outro indicador para trocar de ferramenta ou no mesmo para recolher
os detalhes.

Em **Ferramentas**, cada integração mostra as pastas de origem dos registros.
A contagem de entrada do Claude Code inclui os tokens de leitura e criação
de cache, quando presentes no registro.

## Configurar as cotas do Claude

Em **Personalização → Cotas do Claude**, cole a `sessionKey` da sua conta e
clique em **Salvar e consultar**. A chave fica no Chaves do macOS. Em outros
sistemas, ela fica em memória até fechar o aplicativo. **Remover chave**
encerra as consultas. O intervalo padrão de consulta do Claude é de cinco
minutos. Se o Claude expirar a sessão, substitua a chave.

A chave autentica sua sessão. Cole-a somente no campo do Kliqo.
O ID da organização é opcional para contas cuja
organização pode ser identificada sem ambiguidade.

## Gerar o pacote local

Os comandos resumidos também estão como comentários no `.env`.
Execute na raiz do projeto, com Python 3.10 ou superior, no próprio sistema
de destino. Gere a saída sempre em `dist`, sem subpastas por versão.
[Manual do PyInstaller](https://pyinstaller.org/en/stable/)

### macOS

```sh
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pyinstaller
.venv/bin/python -m PyInstaller --noconfirm --onedir --windowed --distpath dist --name kliqo-ia-monitor --icon kliqo/assets/kliqo-app.icns --add-data "kliqo/assets:kliqo/assets" desktop.py
codesign --verify --deep --strict dist/kliqo-ia-monitor.app
```

Abra `dist/kliqo-ia-monitor.app`. Use Python `x86_64` para Intel ou `arm64` para Apple
Silicon. Se houver também uma pasta `dist/kliqo-ia-monitor`, você pode removê-la depois
de verificar e testar o `.app`. O comando gera um pacote local `.app`.

### Windows

No PowerShell:

```powershell
py -3 --version
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt pyinstaller
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm --onedir --windowed --distpath dist --name kliqo-ia-monitor --add-data "kliqo/assets:kliqo/assets" desktop.py
.\dist\kliqo-ia-monitor\kliqo-ia-monitor.exe
```

### Linux

```sh
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt pyinstaller
.venv/bin/python -m PyInstaller --noconfirm --onedir --distpath dist --name kliqo-ia-monitor --add-data "kliqo/assets:kliqo/assets" desktop.py
./dist/kliqo-ia-monitor/kliqo-ia-monitor
```

No Windows e no Linux, distribua a pasta `dist/kliqo-ia-monitor` inteira, pois ela inclui
as bibliotecas usadas pelo executável. Os comandos geram pacotes executáveis.
A versão validada neste projeto é a do macOS Intel.

## Licença

[MIT](LICENSE). Ícones [Lucide](https://lucide.dev) (ISC), fonte [Inter](https://rsms.me/inter/) (SIL OFL 1.1) e marcas das ferramentas de [Lobe Icons](https://github.com/lobehub/lobe-icons) (MIT); as licenças acompanham `kliqo/assets`.
