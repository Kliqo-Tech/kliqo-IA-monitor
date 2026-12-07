"""Read Claude plan metrics with a session key supplied by the user."""

import ctypes as ct
import json
import re
import sys
from datetime import datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener


KEY_PATTERN = re.compile(r"sk-ant-sid[A-Za-z0-9._~-]{8,2048}")
UUID_PATTERN = re.compile(r"[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}")
BASE = "https://claude.ai/api"
BROWSER_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)
SERVICE = b"Kliqo Claude session"
ACCOUNT = b"claude.ai"


class NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def get_json(path, key):
    request = Request(BASE + path, headers={
        "Accept": "application/json",
        "User-Agent": BROWSER_USER_AGENT,
        "Cookie": f"sessionKey={key}",
        "Referer": "https://claude.ai/settings/usage",
    })
    with build_opener(NoRedirects()).open(request, timeout=20) as response:
        return json.loads(response.read(256 * 1024))


def read_quotas(key, organization=""):
    if not isinstance(key, str) or not KEY_PATTERN.fullmatch(key):
        return {}, "Informe uma sessionKey válida do Claude."
    if organization and not UUID_PATTERN.fullmatch(organization):
        return {}, "O ID da organização deve ser um UUID."
    stage = "Organizações" if not organization else "Cotas"
    try:
        if not organization:
            accounts = get_json("/organizations", key)
            if not isinstance(accounts, list):
                return {}, "O Claude retornou uma lista de organizações inválida."
            valid = [
                item for item in accounts if isinstance(item, dict)
                and UUID_PATTERN.fullmatch(str(item.get("uuid", "")))
            ]
            preferred = [item for item in valid if "chat" in (item.get("capabilities") or [])] or valid
            if not preferred:
                return {}, "Nenhuma organização encontrada nesta sessão."
            organization = preferred[0]["uuid"]
        stage = "Cotas"
        data = get_json(f"/organizations/{organization}/usage", key)
    except HTTPError as error:
        prefix = f"{stage} · HTTP {error.code}."
        if error.headers.get("cf-mitigated") == "challenge":
            return {}, f"{prefix} O Claude exigiu uma verificação no navegador. A validade da chave não pôde ser confirmada."
        if error.code == 401:
            return {}, f"{prefix} Sessão recusada pelo Claude. Confira se a sessionKey está ativa."
        if error.code == 403:
            return {}, f"{prefix} Acesso negado pelo Claude. Isso não confirma que a chave expirou."
        if error.code == 429:
            return {}, f"{prefix} O Claude limitou as consultas. Tente novamente mais tarde."
        return {}, f"{prefix} A consulta ao Claude falhou."
    except (URLError, TimeoutError, OSError):
        return {}, f"{stage} · Não foi possível conectar ao Claude."
    except (ValueError, TypeError):
        return {}, f"{stage} · O Claude não retornou uma resposta JSON válida."
    if not isinstance(data, dict):
        return {}, "Não foi possível ler as cotas do Claude."
    now = datetime.now(timezone.utc)
    readings = {}
    for minutes, name in ((300, "five_hour"), (10080, "seven_day")):
        window = data.get(name)
        if not isinstance(window, dict):
            continue
        used, raw_reset = window.get("utilization"), window.get("resets_at")
        if type(used) not in (float, int) or not 0 <= used <= 100:
            continue
        try:
            reset = datetime.fromisoformat(raw_reset.replace("Z", "+00:00"))
            if reset.tzinfo is None or reset <= now:
                continue
            readings[minutes] = (now, used, reset.timestamp())
        except (ValueError, AttributeError, TypeError, OverflowError):
            continue
    return readings, "Cotas atualizadas pela conta Claude." if readings else "O Claude não retornou cotas ativas para esta conta."


class MacKeychain:
    NOT_FOUND = -25300

    def __init__(self):
        security = ct.CDLL("/System/Library/Frameworks/Security.framework/Security")
        foundation = ct.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
        ptr, uint, char = ct.c_void_p, ct.c_uint32, ct.c_char_p

        def bind(library, name, result, *args):
            function = getattr(library, name)
            function.argtypes, function.restype = args, result
            return function

        self.find = bind(security, "SecKeychainFindGenericPassword", ct.c_int32,
                         ptr, uint, char, uint, char, ct.POINTER(uint), ct.POINTER(ptr), ct.POINTER(ptr))
        self.add = bind(security, "SecKeychainAddGenericPassword", ct.c_int32,
                        ptr, uint, char, uint, char, uint, char, ct.POINTER(ptr))
        self.modify = bind(security, "SecKeychainItemModifyAttributesAndData", ct.c_int32, ptr, ptr, uint, char)
        self.delete = bind(security, "SecKeychainItemDelete", ct.c_int32, ptr)
        self.free_password = bind(security, "SecKeychainItemFreeContent", ct.c_int32, ptr, ptr)
        self.release = bind(foundation, "CFRelease", None, ptr)
        self.address = (None, len(SERVICE), SERVICE, len(ACCOUNT), ACCOUNT)

    @staticmethod
    def check(status):
        if status:
            raise OSError(f"Chaves do macOS: erro {status}")

    def load(self):
        size, data = ct.c_uint32(), ct.c_void_p()
        status = self.find(*self.address, ct.byref(size), ct.byref(data), None)
        if status == self.NOT_FOUND:
            return ""
        self.check(status)
        try:
            return ct.string_at(data, size.value).decode()
        finally:
            self.free_password(None, data)

    def save(self, value):
        data = value.encode()
        item = ct.c_void_p()
        status = self.find(*self.address, None, None, ct.byref(item))
        if status == self.NOT_FOUND:
            self.check(self.add(*self.address, len(data), data, None))
        else:
            self.check(status)
            try:
                self.check(self.modify(item, None, len(data), data))
            finally:
                self.release(item)

    def remove(self):
        item = ct.c_void_p()
        status = self.find(*self.address, None, None, ct.byref(item))
        if status != self.NOT_FOUND:
            self.check(status)
            try:
                self.check(self.delete(item))
            finally:
                self.release(item)


def platform_keychain():
    return MacKeychain() if sys.platform == "darwin" else None
