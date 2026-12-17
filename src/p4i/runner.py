"""Exécution de tableaux d'arguments. Jamais de shell=True."""

from __future__ import annotations

import subprocess
from dataclasses import dataclass, field
from pathlib import Path


class RebootInterrupt(RuntimeError):
    pass


class NetworkCut(RuntimeError):
    pass


@dataclass
class Result:
    code: int
    stdout: str = ""
    stderr: str = ""


@dataclass
class SubprocessRunner:
    def run(self, argv: list[str], timeout: int = 60, cwd: str | None = None, env: dict | None = None) -> Result:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=cwd,
            env=env,
            check=False,
        )
        return Result(proc.returncode, proc.stdout, proc.stderr)


@dataclass
class MapRunner:
    """Double de test : répond selon le texte de la commande."""

    handlers: list = field(default_factory=list)
    default: Result = field(default_factory=lambda: Result(0, "ok", ""))
    calls: list = field(default_factory=list)

    def on(self, needle: str, result: Result | Exception):
        self.handlers.append((needle, result))
        return self

    def run(self, argv: list[str], timeout: int = 60, cwd: str | None = None, env: dict | None = None) -> Result:
        self.calls.append(list(argv))
        text = " ".join(argv)
        for needle, out in self.handlers:
            if needle in text:
                if isinstance(out, Exception):
                    raise out
                if callable(out):
                    produced = out(argv)
                    if isinstance(produced, Exception):
                        raise produced
                    return produced
                return out
        return self.default


class FakeFS:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def resolve(self, path: str) -> Path:
        raw = Path(path)
        # Sous Windows, « /var/lib/p4i » a une racine mais pas de lecteur :
        # is_absolute() est faux. On retire donc toute ancre (racine, lecteur).
        if raw.anchor:
            rel = Path(*raw.parts[1:]) if len(raw.parts) > 1 else Path(".")
        else:
            rel = raw
        base = self.root.resolve()
        dest = (base / rel).resolve()
        # Comparaison par composants : « /fs-autre » n'est pas dans « /fs ».
        if dest != base and base not in dest.parents:
            raise PermissionError(path)
        return dest

    def write_bytes(self, path: str, content: bytes) -> None:
        dest = self.resolve(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)

    def read_bytes(self, path: str) -> bytes:
        return self.resolve(path).read_bytes()

    def write(self, path: str, content: str) -> None:
        dest = self.resolve(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")

    def read(self, path: str) -> str:
        return self.resolve(path).read_text(encoding="utf-8")

    def exists(self, path: str) -> bool:
        return self.resolve(path).exists()


class RealFS:
    """Écritures réelles des étapes fs.write_template (DEC-038).

    Seuls des chemins absolus sont acceptés : une recette ne doit jamais
    dépendre du dossier courant.
    """

    def resolve(self, path: str) -> Path:
        dest = Path(path)
        if not dest.is_absolute() and not (dest.anchor and len(dest.parts) > 1):
            raise PermissionError(f"chemin non absolu refusé : {path}")
        return dest

    def write_bytes(self, path: str, content: bytes) -> None:
        dest = self.resolve(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(content)

    def read_bytes(self, path: str) -> bytes:
        return self.resolve(path).read_bytes()

    def write(self, path: str, content: str) -> None:
        dest = self.resolve(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf-8")
        try:
            dest.chmod(0o600)  # un modèle peut contenir un secret
        except OSError:
            pass

    def read(self, path: str) -> str:
        return self.resolve(path).read_text(encoding="utf-8")

    def exists(self, path: str) -> bool:
        return self.resolve(path).exists()
