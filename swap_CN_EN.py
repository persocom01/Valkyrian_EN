"""Swap the mod between its English (_EN) and Chinese (_CN) versions.

The script scans this folder for files and folders named X_CN.ext or X_EN.ext
(the suffix goes before the extension). X.ext next to them is the live copy.
Swapping renames the live copy to the other language's name and the partner
to the live name. Folders are swapped as a whole, without looking inside.

Usage:
    python swap_CN_EN.py             swap everything found
    python swap_CN_EN.py --dry-run   only check and print what would be renamed
"""
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.basename(__file__)

# Folders that are never scanned.
SKIP_DIRS = {".git", "__pycache__", "_to_delete", "node_modules"}

# Live paths (relative to ROOT, with "/") that look like a pair but should
# not be swapped. Add a path here if the dry run lists something by mistake.
IGNORE = set()

NAME = re.compile(r"^(?P<stem>.+)_(?P<lang>CN|EN)(?P<ext>\.[^.]*)?$")


def scan():
    """Return {live_rel_path: {"CN": bool, "EN": bool}} for every name in the
    tree that looks like X_CN.ext or X_EN.ext."""
    found = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        # Do not enter skipped folders or folders that are swapped as a whole.
        dirnames[:] = sorted(d for d in dirnames
                             if d not in SKIP_DIRS and not NAME.match(d))
        for name in sorted(filenames + [d for d in os.listdir(dirpath)
                                        if NAME.match(d) and os.path.isdir(os.path.join(dirpath, d))]):
            match = NAME.match(name)
            if not match or (dirpath == ROOT and name == SCRIPT):
                continue
            live = os.path.relpath(os.path.join(
                dirpath, match["stem"] + (match["ext"] or "")), ROOT).replace("\\", "/")
            found.setdefault(live, {"CN": False, "EN": False})[match["lang"]] = True
    # Drop anything inside a folder that is itself swapped as a whole.
    folders = [p for p in found if os.path.isdir(os.path.join(ROOT, p))]
    return {p: v for p, v in found.items()
            if p not in IGNORE and not any(p.startswith(f + "/") for f in folders)}


def partner_path(live_rel, lang):
    base, ext = os.path.splitext(live_rel)
    if os.path.isdir(os.path.join(ROOT, live_rel)):
        base, ext = live_rel, ""
    return os.path.join(ROOT, f"{base}_{lang}{ext}")


def build_plan():
    """Return (plan, errors). Plan items are (live, partner, new_name_for_live,
    direction) with absolute paths. Nothing is renamed here."""
    plan, errors = [], []
    for rel, langs in sorted(scan().items()):
        live = os.path.join(ROOT, rel)
        if not os.path.exists(live):
            errors.append(f"partner without a live copy: {rel}")
        elif langs["CN"] and langs["EN"]:
            errors.append(f"both _CN and _EN partners exist: {rel}")
        elif os.path.isdir(live) != os.path.isdir(partner_path(rel, "CN" if langs["CN"] else "EN")):
            errors.append(f"file and folder mixed up: {rel}")
        elif langs["CN"]:
            plan.append((live, partner_path(rel, "CN"), partner_path(rel, "EN"), "EN -> CN"))
        else:
            plan.append((live, partner_path(rel, "EN"), partner_path(rel, "CN"), "CN -> EN"))
    directions = {item[3] for item in plan}
    if len(directions) > 1:
        minority = min(directions, key=lambda d: sum(p[3] == d for p in plan))
        errors.append("files are in mixed states (some EN, some CN); outliers: "
                      + ", ".join(os.path.relpath(p[0], ROOT) for p in plan if p[3] == minority))
    return plan, errors


def swap(live, partner, live_new_name):
    os.rename(live, live_new_name)
    os.rename(partner, live)


def main():
    dry_run = "--dry-run" in sys.argv[1:]
    plan, errors = build_plan()

    for live, _, _, direction in plan:
        print(f"{direction}: {os.path.relpath(live, ROOT)}")
    if errors:
        print("\nNothing was changed. Problems found:")
        for e in errors:
            print("  - " + e)
        sys.exit(1)
    if dry_run:
        print(f"\nDry run: {len(plan)} items would be swapped.")
        return

    done = []
    try:
        for live, partner, live_new_name, _ in plan:
            swap(live, partner, live_new_name)
            done.append((live, partner, live_new_name))
    except OSError as e:
        print(f"\nFailed: {e}\nRolling back {len(done)} swaps...")
        for live, partner, live_new_name in reversed(done):
            os.rename(live, partner)
            os.rename(live_new_name, live)
        sys.exit(1)
    print(f"\nSwapped {len(done)} items.")


if __name__ == "__main__":
    main()
