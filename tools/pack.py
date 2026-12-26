#!/usr/bin/env python3
"""Проверка и сборка ресурспака.

  pack.py check            проверить модели, текстуры и имена файлов
  pack.py build OUT.zip    собрать архив (одинаковые файлы дают одинаковый SHA1)
  pack.py diff OLD.zip     что изменилось по сравнению с прошлым релизом
"""
import glob
import hashlib
import json
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOP = ("assets", "pack.mcmeta", "pack.png")


def files():
    out = []
    for top in TOP:
        path = os.path.join(ROOT, top)
        if os.path.isfile(path):
            out.append(top)
        for base, _, names in os.walk(path):
            out += [os.path.relpath(os.path.join(base, n), ROOT).replace(os.sep, "/") for n in names]
    return sorted(out)


def read_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def split(ref):
    return ref.split(":", 1) if ":" in ref else ("minecraft", ref)


def model_path(ref):
    ns, name = split(ref)
    return os.path.join(ROOT, "assets", ns, "models", name + ".json")


def item_models(node):
    if isinstance(node, dict):
        if str(node.get("type", "")).endswith("model") and isinstance(node.get("model"), str):
            yield node["model"]
        for value in node.values():
            yield from item_models(value)
    elif isinstance(node, list):
        for value in node:
            yield from item_models(value)


def chain(ref):
    """Текстуры и элементы модели с учётом родителей из пака."""
    textures, elements = {}, None
    for _ in range(9):
        if not ref or not os.path.exists(model_path(ref)):
            break
        data = read_json(model_path(ref))
        for key, value in data.get("textures", {}).items():
            textures.setdefault(key, value)
        if elements is None:
            elements = data.get("elements")
        ref = data.get("parent")
    return textures, elements or []


def check():
    errors = []
    for name in files():
        if not re.fullmatch(r"[a-z0-9_./-]+", name):
            errors.append(f"{name}: недопустимые символы в имени (только a-z, 0-9, _ . -)")
        if name.endswith((".json", ".mcmeta")):
            try:
                read_json(os.path.join(ROOT, name))
            except ValueError as ex:
                errors.append(f"{name}: битый JSON ({ex})")
    if errors:
        return errors

    assets = os.path.join(ROOT, "assets")
    for path in glob.glob(os.path.join(assets, "*", "items", "**", "*.json"), recursive=True):
        for ref in item_models(read_json(path)):
            if split(ref)[0] != "minecraft" and not os.path.exists(model_path(ref)):
                errors.append(f"{os.path.relpath(path, ROOT)}: нет модели {ref}")

    for path in glob.glob(os.path.join(assets, "*", "models", "**", "*.json"), recursive=True):
        rel = os.path.relpath(path, assets).replace(os.sep, "/")
        ns, _, name = rel.partition("/models/")
        if ns == "minecraft":
            continue
        ref = f"{ns}:{name[:-5]}"
        textures, elements = chain(ref)
        atlases = set()
        for value in textures.values():
            if not isinstance(value, str) or value.startswith("#"):
                continue
            tex_ns, tex = split(value)
            atlases.add("items" if tex.startswith("item/") else "blocks")
            if tex_ns != "minecraft" and not os.path.exists(os.path.join(assets, tex_ns, "textures", tex + ".png")):
                errors.append(f"{ref}: нет текстуры {value}")
        if len(atlases) > 1:
            errors.append(f"{ref}: смешаны текстуры item/ и block/, модель станет фиолетовой")
        for element in elements:
            for face in element["faces"].values():
                value, seen = face.get("texture", "#missing"), set()
                while value.startswith("#") and value[1:] in textures and value not in seen:
                    seen.add(value)
                    value = textures[value[1:]]
                if value.startswith("#"):
                    errors.append(f"{ref}: грань без текстуры ({value})")
    return sorted(set(errors))


def build(out):
    with zipfile.ZipFile(out, "w") as z:
        for name in files():
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            with open(os.path.join(ROOT, name), "rb") as f:
                z.writestr(info, f.read(), compresslevel=9)


def diff(old):
    """Возвращает (добавлено, удалено, изменено)."""
    with zipfile.ZipFile(old) as z:
        before = {n: hashlib.sha1(z.read(n)).digest() for n in z.namelist() if not n.endswith("/")}
    after = {}
    for name in files():
        with open(os.path.join(ROOT, name), "rb") as f:
            after[name] = hashlib.sha1(f.read()).digest()
    return (sorted(after.keys() - before.keys()),
            sorted(before.keys() - after.keys()),
            sorted(n for n in after.keys() & before.keys() if after[n] != before[n]))


def main():
    command = sys.argv[1] if len(sys.argv) > 1 else "check"
    if command == "check":
        errors = check()
        print("\n".join(errors) if errors else "Ошибок нет")
        sys.exit(1 if errors else 0)
    elif command == "build":
        build(sys.argv[2])
    elif command == "diff":
        added, removed, changed = diff(sys.argv[2])
        print(f"Добавлено: {len(added)}, удалено: {len(removed)}, изменено: {len(changed)}")
        # удалённое перечисляем всегда: так в прошлый раз потерялся минотавр
        for name in removed[:200]:
            print(f"  удалён: {name}")
        if len(removed) > 200:
            print(f"  ...и ещё {len(removed) - 200}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
