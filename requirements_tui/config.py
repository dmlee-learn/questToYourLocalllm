from __future__ import annotations

import configparser
import hashlib
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from .models import Persona, WorkMode


@dataclass(slots=True)
class AppSettings:
    root_dir: Path
    config_path: Path
    personas_dir: Path
    modes_dir: Path
    active_mode: str
    active_persona_set: str
    enabled_persona_names: list[str]
    mode_persona_sets: dict[str, str]


def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


def load_env_file(root_dir: Path) -> None:
    env_path = root_dir / ".env"
    if not env_path.exists():
        return

    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_personas(personas_dir: Path) -> list[Persona]:
    personas: list[Persona] = []
    for path in sorted(personas_dir.glob("*.ini")):
        parser = configparser.ConfigParser()
        parser.read(path, encoding="utf-8")
        if not parser.has_section("persona"):
            continue
        if not parser.getboolean("persona", "enabled", fallback=True):
            continue
        personas.append(
            Persona(
                name=parser.get("persona", "name", fallback=path.stem).strip(),
                role=parser.get("persona", "role", fallback="").strip(),
                focus=parser.get("persona", "focus", fallback="").strip(),
            )
        )
    return personas


def load_modes(modes_dir: Path) -> list[WorkMode]:
    modes: list[WorkMode] = []
    for path in sorted(modes_dir.glob("*.ini")):
        parser = configparser.ConfigParser()
        parser.read(path, encoding="utf-8")
        if not parser.has_section("mode"):
            continue
        description = parser.get("mode", "description", fallback="").strip()
        modes.append(
            WorkMode(
                key=parser.get("mode", "key", fallback=path.stem).strip(),
                name=parser.get("mode", "name", fallback=path.stem).strip(),
                description=description,
                prompt=parser.get("mode", "prompt", fallback=description).strip(),
                output_label=parser.get("mode", "output_label", fallback="후보").strip(),
            )
        )
    return modes


def load_settings(root_dir: Path | None = None) -> AppSettings:
    root = root_dir or project_root()
    config_path = root / "config.ini"
    config = configparser.ConfigParser()
    config.read(config_path, encoding="utf-8")

    active_mode = config.get("app", "active_mode", fallback="requirements")
    mode_persona_sets = dict(config.items("mode_persona_sets")) if config.has_section("mode_persona_sets") else {}
    active_set = mode_persona_sets.get(
        active_mode,
        config.get("app", "active_persona_set", fallback="default"),
    )
    enabled_names = _read_persona_set(config, active_set)

    return AppSettings(
        root_dir=root,
        config_path=config_path,
        personas_dir=root / "personas",
        modes_dir=root / "modes",
        active_mode=active_mode,
        active_persona_set=active_set,
        enabled_persona_names=enabled_names,
        mode_persona_sets=mode_persona_sets,
    )


def save_active_mode(settings: AppSettings, mode: WorkMode) -> None:
    config = _read_config(settings.config_path)
    _ensure_section(config, "app")
    config.set("app", "active_mode", mode.key)

    set_id = settings.mode_persona_sets.get(mode.key)
    if set_id:
        config.set("app", "active_persona_set", set_id)
        settings.active_persona_set = set_id
        settings.enabled_persona_names = _read_persona_set(config, set_id)

    _write_config(settings.config_path, config)
    settings.active_mode = mode.key


def get_persona_names_for_mode(settings: AppSettings, mode: WorkMode) -> list[str]:
    config = _read_config(settings.config_path)
    set_id = settings.mode_persona_sets.get(
        mode.key,
        config.get("app", "active_persona_set", fallback=settings.active_persona_set),
    )
    return _read_persona_set(config, set_id)


def save_persona_set(settings: AppSettings, selected_personas: list[Persona], mode: WorkMode) -> str:
    config = _read_config(settings.config_path)
    _ensure_section(config, "app")
    _ensure_section(config, "mode_persona_sets")

    selected_names = sorted(persona.name for persona in selected_personas)
    set_id = _find_existing_persona_set(config, selected_names)
    if not set_id:
        digest = hashlib.sha1("\n".join(selected_names).encode("utf-8")).hexdigest()[:10]
        set_id = f"set_{digest}"

    section = f"persona_set:{set_id}"
    _ensure_section(config, section)
    config.set(section, "name", set_id)
    config.set(section, "enabled_personas", ",".join(selected_names))
    config.set(section, "updated_at", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    config.set("app", "active_mode", mode.key)
    config.set("app", "active_persona_set", set_id)
    config.set("mode_persona_sets", mode.key, set_id)

    _write_config(settings.config_path, config)

    settings.active_mode = mode.key
    settings.active_persona_set = set_id
    settings.enabled_persona_names = selected_names
    settings.mode_persona_sets[mode.key] = set_id
    return set_id


def _read_config(path: Path) -> configparser.ConfigParser:
    config = configparser.ConfigParser()
    config.read(path, encoding="utf-8")
    return config


def _write_config(path: Path, config: configparser.ConfigParser) -> None:
    with path.open("w", encoding="utf-8") as file:
        config.write(file)


def _ensure_section(config: configparser.ConfigParser, section: str) -> None:
    if not config.has_section(section):
        config.add_section(section)


def _read_persona_set(config: configparser.ConfigParser, set_id: str) -> list[str]:
    enabled = config.get(f"persona_set:{set_id}", "enabled_personas", fallback="")
    return [name.strip() for name in enabled.split(",") if name.strip()]


def _find_existing_persona_set(config: configparser.ConfigParser, selected_names: list[str]) -> str:
    normalized = ",".join(selected_names)
    for section in config.sections():
        if not section.startswith("persona_set:"):
            continue
        existing = sorted(_read_persona_set(config, section.split(":", 1)[1]))
        if ",".join(existing) == normalized:
            return section.split(":", 1)[1]
    return ""
