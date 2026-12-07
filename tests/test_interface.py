"""Teste de fumaça da interface: monta a janela sem tela, com preferências e registros isolados."""

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication


@pytest.fixture
def window(isolated_homes, tmp_path):
    app = QApplication.instance() or QApplication([])
    from kliqo import app as main, theme

    theme.load_fonts()
    # Arquivo próprio: o construtor QSettings(organização, app) usaria as preferências reais do usuário.
    settings = QSettings(str(tmp_path / "settings.ini"), QSettings.Format.IniFormat)
    win = main.Window(settings)
    win.show()
    yield win, app
    win.close()
    assert settings.fileName().startswith(str(tmp_path))


def test_every_page_renders_in_both_themes(window):
    win, app = window
    for mode in (1, 2):
        win.theme.setCurrentIndex(mode)
        for index in range(win.pages.count()):
            win.select(index, animate=False)
            app.processEvents()
            assert not win.grab().isNull()
    assert win.sidebar.buttons[5].isChecked()


def test_quota_without_data_shows_unavailable_not_zero(window):
    win, _ = window
    _, _, quotas, _, _ = win.summary["Codex"]
    assert all(value.text() == "Indisponível" for _, value, _, _ in quotas)


def test_narrow_window_collapses_sidebar_and_manual_refresh_works(window):
    win, app = window
    win.local_refresh_interval.setCurrentIndex(0)  # coleta automática desativada
    win.resize(700, 600)
    app.processEvents()
    assert win.sidebar.collapsed
    win.refresh_all()
    assert win.pending is not None
