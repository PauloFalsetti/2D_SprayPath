"""Configuração do usuário: última sessão, presets recentes, perfis de máquina e idioma."""
import json
import os
import sys


def config_dir():
    """Pasta de configuração (SPRAYPATH_HOME, se definida; senão a pasta padrão do sistema)."""
    env = os.environ.get("SPRAYPATH_HOME")
    if env:
        base = env
    elif sys.platform == "win32":
        base = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "SprayPath")
    elif sys.platform == "darwin":
        base = os.path.join(os.path.expanduser("~/Library/Application Support"), "SprayPath")
    else:
        base = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "spraypath")
    os.makedirs(base, exist_ok=True)
    return base


def _path(name):
    return os.path.join(config_dir(), name)


def load_json(name, default=None):
    try:
        with open(_path(name), "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def save_json(name, data):
    try:
        tmp = _path(name) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        os.replace(tmp, _path(name))
        return True
    except OSError:
        return False


# ---- última sessão ----
def load_last():
    return load_json("last_session.json", None)


def save_last(data):
    return save_json("last_session.json", data)


# ---- presets recentes ----
def recent_presets(limit=8):
    return [p for p in load_json("recent.json", []) if os.path.exists(p)][:limit]


def add_recent(path, limit=8):
    items = [p for p in load_json("recent.json", []) if p != path]
    items.insert(0, os.path.abspath(path))
    save_json("recent.json", items[:limit])


# ---- perfis de máquina ----
def _machines_dir():
    d = os.path.join(config_dir(), "machines")
    os.makedirs(d, exist_ok=True)
    return d


def _safe(name):
    return "".join(c if c.isalnum() or c in "-_ ." else "_" for c in name).strip() or "profile"


def list_machines():
    return sorted(os.path.splitext(f)[0] for f in os.listdir(_machines_dir()) if f.endswith(".json"))


def load_machine(name):
    with open(os.path.join(_machines_dir(), _safe(name) + ".json"), "r", encoding="utf-8") as f:
        return json.load(f)


def save_machine(name, data):
    with open(os.path.join(_machines_dir(), _safe(name) + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def delete_machine(name):
    try:
        os.remove(os.path.join(_machines_dir(), _safe(name) + ".json"))
    except OSError:
        pass


# ---- idioma ----
def get_language():
    lang = (load_json("settings.json", {}) or {}).get("language")
    if lang in ("en", "pt"):
        return lang
    import locale
    try:
        loc = (locale.getlocale()[0] or os.environ.get("LANG", "")).lower()
    except ValueError:
        loc = ""
    return "pt" if loc.startswith("pt") else "en"


def set_language(lang):
    d = load_json("settings.json", {}) or {}
    d["language"] = lang
    save_json("settings.json", d)
