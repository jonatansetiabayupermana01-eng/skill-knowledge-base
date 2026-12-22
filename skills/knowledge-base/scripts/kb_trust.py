#!/usr/bin/env python3
"""Trust check for a plugin's knowledge base and hooks (skill-knowledge-base, beta).

Knowledge-base entries are instructions to the model and hooks are commands Claude
Code runs, so both are treated as code: they reach a session only from a source the
user trusts, and only in the exact bytes the user (or a trusted signer) approved.
See docs/security.md for the trust boundary.

Usage:
  kb_trust.py manifest PLUGIN --source SOURCE   write PLUGIN/kb-manifest.json
  kb_trust.py pin PLUGIN --trust FILE           record the current manifest as approved
  kb_trust.py verify PLUGIN --trust FILE        check source, signature, pin and hashes

PLUGIN is a plugin root (the folder holding hooks/ and skills/). The manifest lists the
SHA-256 of every file under hooks/ and every skills/*/knowledge-base/ file.

FILE is the user's trust file. It must live outside every plugin (for example
~/.config/skill-knowledge-base/trust.json), because a plugin update must not be able
to change what the user trusts:
  {
    "allowed_signers": "~/.config/skill-knowledge-base/allowed_signers",
    "sources": {
      "github.com/OWNER/REPO": {"signer": "owner@example", "pin": "<sha256 of kb-manifest.json>"}
    }
  }
A source with "signer" needs a valid PLUGIN/kb-manifest.json.sig made with
  ssh-keygen -Y sign -f KEY -n skill-knowledge-base kb-manifest.json
A source with "pin" needs the manifest to be byte-identical to the one approved.
A source with neither passes on hashes alone, with a warning.
Exit code 0 when every check passes, 1 otherwise.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

MANIFEST = "kb-manifest.json"
NAMESPACE = "skill-knowledge-base"


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def unsafe(rel):
    return Path(rel).is_absolute() or ".." in Path(rel).parts


def covered_files(plugin):
    """Relative paths of the files the manifest covers, and any symlinks found there.
    Symlinks are refused: they could point outside the plugin."""
    plugin = Path(plugin)
    files, links = [], []
    roots = [plugin / "hooks"] + sorted((plugin / "skills").glob("*/knowledge-base"))
    for root in roots:
        if root.is_symlink():
            links.append(root.relative_to(plugin).as_posix())
            continue
        if not root.is_dir():
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            for name in dirnames + filenames:
                p = Path(dirpath, name)
                if p.is_symlink():
                    links.append(p.relative_to(plugin).as_posix())
            dirnames[:] = [d for d in dirnames
                           if d != "__pycache__" and not Path(dirpath, d).is_symlink()]
            for name in filenames:
                p = Path(dirpath, name)
                if not p.is_symlink() and not name.endswith(".pyc"):
                    files.append(p.relative_to(plugin).as_posix())
    return sorted(files), sorted(links)


def manifest_text(plugin, source):
    files, links = covered_files(plugin)
    if links:
        raise ValueError("symlinks are not allowed: " + ", ".join(links))
    data = {"version": 1, "source": source,
            "files": {f: sha256(Path(plugin) / f) for f in files}}
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def load_trust(path):
    trust = json.loads(Path(path).expanduser().read_text(encoding="utf-8"))
    if not isinstance(trust.get("sources"), dict):
        raise ValueError(f'{path}: needs a "sources" object')
    return trust


def check_signature(manifest_path, signers_file, principal):
    """None when the OpenSSH signature is valid, else the reason."""
    sig = Path(str(manifest_path) + ".sig")
    if not sig.is_file():
        return f"{sig.name} missing; the source requires a signature"
    if not signers_file:
        return "trust file has no allowed_signers"
    signers = Path(signers_file).expanduser()
    if not signers.is_file():
        return f"allowed_signers file not found: {signers}"
    try:
        with open(manifest_path, "rb") as fh:
            run = subprocess.run(
                ["ssh-keygen", "-Y", "verify", "-f", str(signers), "-I", principal,
                 "-n", NAMESPACE, "-s", str(sig)],
                stdin=fh, capture_output=True, text=True, timeout=5)  # hook timeout is 10 s
    except FileNotFoundError:
        return "ssh-keygen not found; install OpenSSH to check signatures"
    except subprocess.TimeoutExpired:
        return "ssh-keygen took too long; signature not checked"
    if run.returncode == 0:
        return None
    return "signature check failed: " + (run.stderr or run.stdout).strip()


def verify(plugin, trust, use_pin=True):
    """Return (errors, warnings)."""
    plugin = Path(plugin)
    mpath = plugin / MANIFEST
    if not mpath.is_file():
        return [f"{MANIFEST} missing in {plugin}"], []
    try:
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
    except ValueError as e:
        return [f"{MANIFEST} is not valid JSON: {e}"], []
    source = manifest.get("source", "")
    entry = trust["sources"].get(source)
    if entry is None:
        return [f"source {source!r} is not in the trust file's allowlist"], []
    errors, warnings = [], []
    if entry.get("signer"):
        reason = check_signature(mpath, trust.get("allowed_signers"), entry["signer"])
        if reason:
            errors.append(reason)
    if use_pin and entry.get("pin") and sha256(mpath) != entry["pin"]:
        errors.append(f"{MANIFEST} changed since it was pinned; review the change, then run pin")
    if not entry.get("signer") and not (use_pin and entry.get("pin")):
        warnings.append(f"source {source!r} has no signer and no pin: hashes are checked against "
                        "a manifest the plugin ships itself, which catches drift, not tampering")
    listed = manifest.get("files") or {}
    errors += [f"unsafe path in manifest: {rel}" for rel in listed if unsafe(rel)]
    files, links = covered_files(plugin)
    errors += [f"symlink not allowed: {p}" for p in links]
    for rel in files:
        if rel not in listed:
            errors.append(f"not in manifest: {rel}")
        elif sha256(plugin / rel) != listed[rel]:
            errors.append(f"hash mismatch: {rel}")
    errors += [f"listed but missing: {rel}" for rel in listed
               if rel not in files and not unsafe(rel)]
    return errors, warnings


def check(plugin, trust_path):
    """All errors for one plugin against one trust file; [] when it passes.
    Used by the hook (inject_rules.py) and by verify."""
    trust_path = Path(trust_path).expanduser()
    try:
        trust = load_trust(trust_path)
    except (OSError, ValueError) as e:
        return [f"trust file: {e}"]
    if trust_path.resolve().is_relative_to(Path(plugin).resolve()):
        return ["the trust file sits inside the plugin; keep it outside so an update cannot change it"]
    return verify(plugin, trust)[0]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest")
    m.add_argument("plugin")
    m.add_argument("--source", required=True, help="where the plugin comes from, e.g. github.com/OWNER/REPO")
    for name in ("pin", "verify"):
        p = sub.add_parser(name)
        p.add_argument("plugin")
        p.add_argument("--trust", required=True)
    args = ap.parse_args(argv)
    plugin = Path(args.plugin)

    if args.cmd == "manifest":
        try:
            text = manifest_text(plugin, args.source)
        except ValueError as e:
            print(f"FAIL {e}")
            return 1
        (plugin / MANIFEST).write_text(text, encoding="utf-8")
        print(f"wrote {plugin / MANIFEST} ({len(json.loads(text)['files'])} files)")
        return 0

    trust_path = Path(args.trust).expanduser()
    try:
        trust = load_trust(trust_path)
    except (OSError, ValueError) as e:
        print(f"FAIL trust file: {e}")
        return 1
    if trust_path.resolve().is_relative_to(plugin.resolve()):
        print("FAIL the trust file sits inside the plugin; keep it outside so an update cannot change it")
        return 1

    # pin: everything but the old pin must pass, then the current manifest becomes the approved one.
    errors, warnings = verify(plugin, trust, use_pin=args.cmd == "verify")
    if args.cmd == "verify":
        for w in warnings:
            print(f"WARN {w}")
    for e in errors:
        print(f"FAIL {e}")
    if errors:
        return 1
    if args.cmd == "pin":
        source = json.loads((plugin / MANIFEST).read_text(encoding="utf-8"))["source"]
        trust["sources"][source]["pin"] = sha256(plugin / MANIFEST)
        trust_path.write_text(json.dumps(trust, indent=2) + "\n", encoding="utf-8")
        print(f"pinned {source} at {trust['sources'][source]['pin'][:12]}")
    else:
        print("OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
