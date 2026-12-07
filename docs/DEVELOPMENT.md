# Desenvolvimento

Requisitos: Python 3.10 ou superior.

```sh
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt -r requirements-dev.txt
python desktop.py
```

## Verificação

```sh
python -m compileall -q kliqo desktop.py
python -m pytest
```

Os testes rodam sem tela (`QT_QPA_PLATFORM=offscreen`), com pastas temporárias no lugar de `~/.claude`, `~/.codex` e `~/.gemini` e com preferências isoladas. Eles não leem seus registros reais nem a sua sessionKey.

Ao mudar a interface, confira também no aplicativo:
- temas claro e escuro;
- janela larga e estreita (abaixo de 960 px a barra lateral recolhe);
- a prévia do widget em **Personalização** e o widget flutuante e na borda.

## Novos componentes e cores
Use os componentes de `kliqo/ui.py` e os tokens de `kliqo/theme.py`. Se precisar de um ícone, gere o SVG do Lucide para `kliqo/assets/icons`.

## Versão
A versão fica em `kliqo/__init__.py` (`__version__`). Ao lançar: atualize a versão, mova os itens de **Não lançado** no `CHANGELOG.md` para a nova versão e gere o pacote conforme o README.
