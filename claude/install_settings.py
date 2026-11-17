"""Apply the checkout's Claude settings while preserving machine-specific hooks."""

import fcntl
import json
import os
from pathlib import Path
import stat
import sys
import tempfile


TEMPLATE = Path(__file__).with_name("settings.harness.json")
LEGACY_SETTINGS = TEMPLATE.with_name("settings.json")


def read_object(path, *, optional=False):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        if optional:
            return {}
        raise
    except (ValueError, UnicodeError) as exc:
        raise ValueError(f"{path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return data


def read_hooks(hooks, path):
    if not isinstance(hooks, dict):
        raise ValueError(f"{path}: expected an object for hooks")
    for event, groups in hooks.items():
        if not isinstance(groups, list) or any(
            not isinstance(group, dict) or not isinstance(group.get("hooks"), list)
            for group in groups
        ):
            raise ValueError(f"{path}: expected hook groups for {event}")
    return hooks


def merge(local, harness):
    if isinstance(local, dict) and isinstance(harness, dict):
        return {**local, **{key: merge(local.get(key), value) for key, value in harness.items()}}
    if isinstance(local, list) and isinstance(harness, list):
        return local + [item for item in harness if item not in local]
    return harness


def actions_with_selector(groups, group):
    selector = {key: value for key, value in group.items() if key != "hooks"}
    return [
        action
        for candidate in groups
        if selector == {key: value for key, value in candidate.items() if key != "hooks"}
        for action in candidate["hooks"]
    ]


def update_hooks(local, previous, current):
    result = {}
    for event, groups in local.items():
        kept = []
        for group in groups:
            old_actions = actions_with_selector(previous.get(event, []), group)
            new_actions = actions_with_selector(current.get(event, []), group)
            actions = [action for action in group["hooks"] if action not in old_actions or action in new_actions]
            if actions or not group["hooks"]:
                kept.append({**group, "hooks": actions})
        if kept or not groups:
            result[event] = kept

    for event, groups in current.items():
        installed = result.setdefault(event, [])
        for group in groups:
            existing_actions = actions_with_selector(installed, group)
            missing = [action for action in group["hooks"] if action not in existing_actions]
            if missing:
                installed.append({**group, "hooks": missing})
    return result


def file_revision(path):
    def identity(info):
        return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns)

    try:
        entry = identity(path.lstat())
    except FileNotFoundError:
        return None
    try:
        target = identity(path.stat()) if path.is_symlink() else entry
    except FileNotFoundError:
        target = None
    return entry, target


def write_json(path, data, mode=0o600, *, before_replace=None):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
        ) as stream:
            temporary = Path(stream.name)
            os.fchmod(stream.fileno(), mode)
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write("\n")
        if before_replace is not None:
            before_replace()
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def configuration(path, state, template):
    legacy_link = path.is_symlink()
    if legacy_link and path.resolve() != LEGACY_SETTINGS.resolve():
        raise ValueError(f"{path}: refusing to replace an external settings link")
    if state.is_symlink():
        raise ValueError(f"{state}: refusing to use an external state link")

    local = read_object(path, optional=True)
    previous = read_hooks(read_object(state, optional=True), state)
    current = read_hooks(template.get("hooks", {}), TEMPLATE)
    hooks = update_hooks(read_hooks(local.get("hooks", {}), path), previous, current)
    updated = merge(local, {key: value for key, value in template.items() if key != "hooks"})
    if hooks or "hooks" in local or "hooks" in template:
        updated["hooks"] = hooks
    return local, updated, previous, current, legacy_link


def install(path):
    state = path.with_name(".agent-harness-hooks.json")
    template = read_object(TEMPLATE)
    # Validate before creating anything, then read the local files again under the install lock.
    configuration(path, state, template)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.with_name(".agent-harness-install.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        original_revision = file_revision(path)
        local, updated, previous, current, legacy_link = configuration(path, state, template)
        pending = merge(previous, current)
        # Keep both sets of managed hooks until the settings write succeeds, so a retry can finish it.
        if pending != previous:
            write_json(state, pending)
        if updated != local or legacy_link:
            def check_for_other_writer():
                if file_revision(path) != original_revision:
                    raise ValueError(f"{path}: changed during installation; run install.sh again")

            mode = stat.S_IMODE(path.stat().st_mode) if path.exists() else 0o600
            write_json(path, updated, mode, before_replace=check_for_other_writer)
            print(f"merged: {path}")
        if pending != current:
            write_json(state, current)


if __name__ == "__main__":
    try:
        install(Path(sys.argv[1]))
    except (OSError, ValueError) as error:
        sys.exit(str(error))
