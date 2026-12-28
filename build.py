"""Checks every feature and packs the good ones: build.py OUT [--url URL] [--previous DIR]

OUT gets a zip for each feature, resources.zip with everyone's models and textures, and index.json, which Everblock
reads. URL is where these files will be. A feature with a mistake is held back: the version in DIR, the files of the
last release, stays in its place. Exit code 2 says that this happened.
"""
import argparse, hashlib, io, json, pathlib, re, shutil, sys, zipfile, zlib

ROOT = pathlib.Path(__file__).resolve().parent
# The pack formats of the Minecraft versions Everblock has (pack_version in the game's version.json).
FORMATS = {"26.3": {"data": 121, "assets": 97}, "26.4.1": {"data": 129, "assets": 104}}
RESERVED = {"minecraft", "everblock", "horizon", "resources", "index"}
LIMIT = 20 << 20


JUNK = re.compile(r"(^|/)(__MACOSX/|\.DS_Store$|Thumbs\.db$|desktop\.ini$)")


def read(path, problems):
    """The files of a feature, which is a folder or a zip."""
    if path.is_dir():
        found = [p for p in sorted(path.rglob("*")) if p.is_symlink() or p.is_file()]
        if any(p.is_symlink() for p in found):
            problems.append("links aren't allowed")
            return {}
        if sum(p.stat().st_size for p in found) > LIMIT:
            problems.append(f"it is larger than {LIMIT >> 20} MB")
            return {}
        files = {p.relative_to(path).as_posix(): p.read_bytes() for p in found}
    else:
        try:
            with zipfile.ZipFile(path) as zipped:
                found = [entry for entry in zipped.infolist() if not entry.is_dir()]
                if sum(entry.file_size for entry in found) > LIMIT:
                    problems.append(f"it is larger than {LIMIT >> 20} MB")
                    return {}
                files = {entry.filename.replace("\\", "/"): zipped.read(entry) for entry in found}
        except (zipfile.BadZipFile, zlib.error, RuntimeError, NotImplementedError, EOFError) as error:
            problems.append(f"the zip can't be read: {error}")
            return {}
    files = {where: data for where, data in files.items() if not JUNK.search(where)}
    # Zipping a folder often puts that folder itself in the zip.
    tops = {where.split("/", 1)[0] for where in files}
    if "feature.json" not in files and len(tops) == 1:
        files = {where.split("/", 1)[1]: data for where, data in files.items() if "/" in where}
    return files


def parse(where, data, problems):
    try:
        return json.loads(data.decode("utf-8-sig"))
    except ValueError as error:
        problems.append(f"{where} is not valid JSON: {error}")

def under(value, keys):
    """The texts that a JSON value has under these keys, at any depth."""
    if isinstance(value, list):
        for part in value:
            yield from under(part, keys)
    elif isinstance(value, dict):
        for key, part in value.items():
            if key in keys and not (isinstance(part, dict) and "type" in part):
                yield from strings(part)
            else:
                yield from under(part, keys)

def strings(value):
    """Every text in a JSON value, except the keys."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, (list, dict)):
        for part in value.values() if isinstance(value, dict) else value:
            yield from strings(part)


def check(name, uploads):
    """The feature's info and files, and what is wrong with it."""
    problems, files, documents = [], {}, {}
    if len(uploads) > 1:
        return None, {}, ["there is a folder and a zip with this name: keep one"]
    if not re.fullmatch(r"[a-z][a-z0-9_]{2,31}", name) or name in RESERVED:
        problems.append("its name needs 3 to 32 small letters, digits or _, starting with a letter")
    found = read(uploads[0], problems)
    if "feature.json" not in found:
        return None, {}, problems or ["feature.json is missing"]
    info = parse("feature.json", found.pop("feature.json"), problems)
    if not isinstance(info, dict):
        return None, {}, problems or ["feature.json needs { } around it"]
    for key in ("name", "description", "creator"):
        if not isinstance(info.get(key), str) or not info[key].strip() or len(info[key]) > 200:
            problems.append(f'feature.json needs "{key}", a text of up to 200 letters')
    versions = info.get("minecraft")
    if not isinstance(versions, list) or not versions or any(v not in FORMATS for v in map(str, versions)):
        problems.append(f'feature.json needs "minecraft", a list with one or more of: {", ".join(FORMATS)}')

    found.pop("README.md", None)
    for where, data in sorted(found.items()):
        tag = where.startswith("data/minecraft/tags/")
        if not (tag or where.startswith((f"data/{name}/", f"assets/{name}/"))) or ".." in where:
            problems.append(f"{where}: files go in data/{name}/ or assets/{name}/, so features can't clash")
            continue
        if not re.fullmatch(r"[a-z0-9_./-]+", where):
            problems.append(f"{where}: file names can only have small letters, digits, _, - and .")
        files[where] = data
        if where.endswith((".json", ".mcmeta")):
            documents[where] = parse(where, data, problems)
        elif where.endswith(".png") and not data.startswith(b"\x89PNG\r\n\x1a\n"):
            problems.append(f"{where} is not a PNG picture")
        elif where.endswith(".mcfunction"):
            for number, line in enumerate(data.decode("utf-8", "replace").splitlines(), 1):
                if line.strip().startswith("/"):
                    problems.append(f"{where} line {number}: commands in functions don't start with /")
        if tag:
            document = documents.get(where)
            if not isinstance(document, dict) or document.get("replace"):
                problems.append(f'{where}: a shared tag needs "values" and can\'t use "replace"')
    if not files:
        problems.append("there is nothing in data/ or assets/")
    # A model or texture that isn't there shows up in the game as a purple and black block.
    assets = f"assets/{name}/"
    for where, document in documents.items():
        wanted = []
        if where.startswith(assets + "items/"):
            wanted = [("models", "json", text) for text in under(document, ("model", "base"))]
        elif where.startswith(assets + "models/"):
            wanted = [("models", "json", text) for text in under(document, ("parent",))]
            wanted += [("textures", "png", text) for text in under(document, ("textures",))]
        for kind, ending, text in wanted:
            if text.startswith(name + ":"):
                file = f"{assets}{kind}/{text.split(':', 1)[1]}.{ending}"
                if file not in files:
                    problems.append(f"{where} uses {text}, but there is no {file}")
    return info, files, problems

def pack(files, kind, versions, description):
    """A zip that comes out the same whenever the files are the same."""
    formats = [FORMATS[v][kind] for v in versions]
    files = dict(files)
    files["pack.mcmeta"] = json.dumps({"pack": {
        "description": description, "min_format": min(formats), "max_format": max(formats)}}, indent=2).encode()
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as zipped:
        for name in sorted(files):
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0))
            entry.compress_type, entry.external_attr = zipfile.ZIP_DEFLATED, 0o644 << 16
            zipped.writestr(entry, files[name])
    return data.getvalue()


def main():
    options = argparse.ArgumentParser()
    options.add_argument("out", type=pathlib.Path)
    options.add_argument("--url", default="")
    options.add_argument("--previous", type=pathlib.Path)
    options = options.parse_args()
    shutil.rmtree(options.out, ignore_errors=True)
    options.out.mkdir(parents=True)
    before = {}
    if options.previous and (options.previous / "index.json").is_file():
        index = json.loads((options.previous / "index.json").read_text(encoding="utf-8"))
        before = {feature["id"]: feature for feature in index["features"]}

    def save(name, data):
        (options.out / name).write_bytes(data)
        return {"url": f"{options.url}/{name}", "sha1": hashlib.sha1(data).hexdigest(), "size": len(data)}

    features, assets, held_back = [], {}, False
    uploads = {}
    for path in sorted((ROOT / "features").iterdir()):
        if path.is_dir() or path.suffix == ".zip":
            uploads.setdefault(path.name.removesuffix(".zip"), []).append(path)
    for name, paths in uploads.items():
        info, files, problems = check(name, paths)
        if problems:
            held_back = True
            for problem in problems:
                print(f"::error title={name}::{problem}")
            if name not in before:
                print(f"held back: {name}")
                continue
            print(f"held back: {name}. Its last good version stays.")
            entry = {k: before[name][k] for k in ("id", "name", "description", "creator", "minecraft")}
            data = (options.previous / f"{name}.zip").read_bytes()
            with zipfile.ZipFile(io.BytesIO(data)) as zipped:
                files = {where: zipped.read(where) for where in zipped.namelist()}
        else:
            print(f"good: {name}")
            versions = [str(v) for v in info["minecraft"]]
            entry = {"id": name, **{k: info[k].strip() for k in ("name", "description", "creator")},
                     "minecraft": versions}
            data = pack(files, "data", versions, entry["name"])
        features.append(entry | save(f"{name}.zip", data))
        assets |= {where: content for where, content in files.items() if where.startswith("assets/")}
    # One pack for all features: a game takes one link, and models nobody switched on do nothing.
    resources = save("resources.zip", pack(assets, "assets", list(FORMATS), "Everblock features"))
    index = {"format": 1, "features": features, "resources": resources}
    (options.out / "index.json").write_text(json.dumps(index, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sys.exit(2 if held_back else 0)


main()
