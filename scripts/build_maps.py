#!/usr/bin/env python3
"""Copy iRacing layout maps into images/maps/ and write data/maps.js.

Usage: python3 scripts/build_maps.py /path/to/racing-track-maps-vector
Source: https://github.com/meowmachine/racing-track-maps-vector
Run by hand; the weekly update does not touch these files.
"""
import json, re, shutil, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAYERS = ["active", "pitroad", "start-finish", "turns"]
UNSAFE = re.compile(rb'<script|<foreignObject|<image|\son[a-z]+\s*=|javascript:|href="(https?:|data:)|@import|url\((https?:)', re.I)


def fix(s):
    """The source metadata has double-encoded accents."""
    try:
        return s.encode("cp1252").decode("utf-8")
    except UnicodeError:
        return s


def key(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s.replace("[legacy]", ""))


# catalog name -> map collection name, where the two differ
ALIASES = {
    "Autódromo Hermanos Rodríguez (Mexico City)": "Autódromo Hermanos Rodríguez",
    "Dover International Speedway": "Dover Motor Speedway",
    "EchoPark Speedway (ATL)": "EchoPark Speedway (Atlanta)",
    "Mount Washington Auto Road": "Mount Washington Hillclimb",
    "Kokomo Speedway - All Configs": "Kokomo Speedway",
    "Lanier National Speedway – Dirt": "Lanier National Speedway",
    "USA International Speedway – Dirt": "USA International Speedway",
    "Daytona International Speedway – Rallycross": "Daytona Rallycross and Dirt Road",
}
# catalog ids that stand for an older version of a venue
LEGACY_IDS = {
    "asphalt-kentucky-speedway-legacy": "[Legacy] Kentucky Speedway - 2011",
    "asphalt-texas-motor-speedway-legacy": "[Legacy] Texas Motor Speedway - 2009",
}


def main():
    src = Path(sys.argv[1]) / "from-iracing"
    meta = json.loads((src / "iracing-tracks-metadata.json").read_text(encoding="utf-8-sig"))
    by_name = {}
    for t in meta["tracks"]:
        by_name.setdefault(key(fix(t["track_name"])), []).extend(t.get("configurations") or [t])
    folders = {int(p.name.split("-")[0]): p for p in src.glob("*/*/*") if p.is_dir()}
    out = ROOT / "images" / "maps"
    shutil.rmtree(out, ignore_errors=True)
    result, missing = {}, []
    rows = json.loads((ROOT / "data" / "tracks.json").read_text(encoding="utf-8"))
    # venues the catalog lists separately for asphalt and dirt
    split = {key(r["name"]) for r in rows if r["surface"] == "asphalt"} & {key(r["name"]) for r in rows if r["surface"] == "dirt"}
    for r in rows:
        name = LEGACY_IDS.get(r["id"]) or ALIASES.get(r["name"], r["name"])
        maps = []
        for c in sorted(by_name.get(key(name), []), key=lambda c: c["track_id"]):
            folder = folders.get(c["track_id"])
            if not folder:
                continue
            dirt = folder.parent.parent.name.startswith("Dirt") or "dirt" in folder.name
            if key(name) in split and dirt != (r["surface"] == "dirt"):
                continue
            dest = out / str(c["track_id"])
            dest.mkdir(parents=True, exist_ok=True)
            layers = []
            for layer in LAYERS:
                f = folder / f"{layer}.svg"
                if not f.is_file():
                    continue
                if UNSAFE.search(f.read_bytes()):
                    sys.exit(f"Refusing unsafe SVG: {f}")
                shutil.copyfile(f, dest / f.name)
                layers.append(layer)
            maps.append({"id": c["track_id"], "name": fix(c.get("config_name") or ""),
                         "mi": c.get("track_config_length"), "turns": c.get("corners_per_lap"), "layers": layers})
        if maps:
            result[r["id"]] = maps
        elif r["status"] == "active":
            missing.append(r["name"])
    (ROOT / "data" / "maps.js").write_text("window.TRACK_MAPS = " + json.dumps(result, ensure_ascii=False) + ";\n", encoding="utf-8")
    print("tracks with maps:", len(result), "| layouts:", len({m["id"] for v in result.values() for m in v}))
    print("active tracks without maps:", missing)


if __name__ == "__main__":
    main()
