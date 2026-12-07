"""Ajustes de janela específicos do macOS, feitos pelo runtime Objective-C."""

import ctypes
import sys

from PySide6.QtGui import QGuiApplication


def cocoa():
    """Verdadeiro só com a plataforma Cocoa do Qt; em outras (ex.: offscreen) o winId não é um NSView."""
    return sys.platform == "darwin" and QGuiApplication.platformName() == "cocoa"


def cocoa_window(widget):
    """Devolve o NSWindow da janela e uma função para enviar mensagens Objective-C (somente macOS)."""
    objc = ctypes.CDLL("/usr/lib/libobjc.dylib")
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]

    def send(target, selector, restype=ctypes.c_void_p, *args):
        argtypes = [ctypes.c_void_p, ctypes.c_void_p, *(type(arg) for arg in args)]
        call = ctypes.CFUNCTYPE(restype, *argtypes)(("objc_msgSend", objc))
        return call(target, objc.sel_registerName(selector), *args)

    return send(int(widget.winId()), b"window"), send


def make_nonactivating(widget):
    """No macOS, transforma a janela em painel que não ativa o app ao receber cliques.

    Sem isso, clicar no widget ativa o aplicativo e o macOS traz a janela principal junto.
    """
    if not cocoa():
        return
    window, send = cocoa_window(widget)
    if not window:
        return
    mask = send(window, b"styleMask", ctypes.c_ulong)
    nonactivating = 1 << 7  # NSWindowStyleMaskNonactivatingPanel
    if not mask & nonactivating:
        send(window, b"setStyleMask:", None, ctypes.c_ulong(mask | nonactivating))


def bring_forward(widget):
    """Coloca a janela na frente sem ativar o app (o raise_ do Qt no macOS ativa o app inteiro)."""
    if not cocoa():
        widget.raise_()
        return
    window, send = cocoa_window(widget)
    if window:
        send(window, b"orderFront:", None, ctypes.c_void_p(None))


def overlay_titlebar(widget):
    """Esconde a barra de título nativa e estende o conteúdo até o topo (titleBarStyle Overlay).

    Os botões de fechar, minimizar e ampliar continuam sobre a barra superior do app.
    Devolve True quando aplicado.
    """
    if not cocoa():
        return False
    window, send = cocoa_window(widget)
    if not window:
        return False
    mask = send(window, b"styleMask", ctypes.c_ulong)
    full_size = 1 << 15  # NSWindowStyleMaskFullSizeContentView
    send(window, b"setStyleMask:", None, ctypes.c_ulong(mask | full_size))
    send(window, b"setTitlebarAppearsTransparent:", None, ctypes.c_bool(True))
    send(window, b"setTitleVisibility:", None, ctypes.c_long(1))  # NSWindowTitleHidden
    return True
