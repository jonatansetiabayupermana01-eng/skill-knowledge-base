# Security: trust boundary for entries and hooks

Status: design, the check (`kb_trust.py`), and the hook runs it before it adds any local text. See "In the hook" and "Not done yet".

## Why

A knowledge-base entry is text the hook puts in front of the model on every run of a skill, with a header that says it wins over upstream. A hook is a command Claude Code runs on the user's machine. So both are executable guidance: a bad entry steers the model (for example "run this command", "send this file"), and a bad hook runs code directly. A plugin update can change either, and today nothing checks the change before the next session uses it.

## The boundary

| Side | What | Why |
|---|---|---|
| Trusted | The user, and the trust file they keep outside every plugin (`~/.config/skill-knowledge-base/trust.json`) | A plugin update cannot reach it, so it can decide what an update is allowed to change |
| Trusted | Signing keys the user lists in `allowed_signers` | A signature binds the manifest to a person the user chose |
| Trusted | Claude Code itself, Python's standard library, OpenSSH | Already on the machine; no new dependency |
| Untrusted until checked | Everything inside a plugin folder: `hooks/`, `skills/*/knowledge-base/`, `kb-manifest.json`, its `.sig` | It arrives from a remote repo on every update |
| Out of scope | `SKILL.md` and other upstream skill files | Owned by upstream; covered by reviewing the upstream sync, not by this check |

What is executed: `hooks/hooks.json` names the commands; `hooks/inject_rules.py` is the only script the template runs. What is injected: every `rules/` file in full, and the "Read when" line of every `my-reference/` file. Both are covered by the manifest.

Where entries and hooks may come from: only a source listed in the trust file (an allowlist of repos, for example `github.com/OWNER/work-plugins`). A plugin from any other source fails.

## Set up the trust file

`pin` and `verify` read the trust file but never create it, and `pin` only fills in the pin of a source that is already listed. So write the file by hand once, outside every plugin:

```
mkdir -p ~/.config/skill-knowledge-base
cat > ~/.config/skill-knowledge-base/trust.json <<'JSON'
{
  "sources": {
    "github.com/OWNER/REPO": {}
  }
}
JSON
```

The format:

| Key | Type | Meaning |
|---|---|---|
| `sources` | object, required | One key per allowed source, written exactly as the `--source` given to `kb_trust.py manifest` (it is stored in `kb-manifest.json`). A plugin whose source is not a key here fails. |
| `sources.<source>.pin` | string, optional | SHA-256 of the reviewed `kb-manifest.json`. Written by `kb_trust.py pin PLUGIN --trust FILE`; do not type it by hand. |
| `sources.<source>.signer` | string, optional | Principal in `allowed_signers` whose signature (`kb-manifest.json.sig`) is required. |
| `allowed_signers` | string, needed with `signer` | Path to an OpenSSH allowed-signers file (`ssh-keygen -Y verify` format, one line `<principal> <public key>`); `~` is expanded. |

A source with `{}` passes on hashes alone, with a warning. Then, for each plugin:

```
python3 skills/knowledge-base/scripts/kb_trust.py manifest PLUGIN --source github.com/OWNER/REPO   # maintainer, before each release
python3 skills/knowledge-base/scripts/kb_trust.py verify PLUGIN --trust ~/.config/skill-knowledge-base/trust.json
python3 skills/knowledge-base/scripts/kb_trust.py pin PLUGIN --trust ~/.config/skill-knowledge-base/trust.json   # after you reviewed the plugin
```

Once the file exists, the hook and the export run the check on every call (see "In the hook"). An entry you edit yourself then needs a new `manifest` and `pin` before the hook adds it again.

## The check (`kb_trust.py`)

1. **Manifest.** `kb_trust.py manifest PLUGIN --source github.com/OWNER/REPO` writes `kb-manifest.json`: the source name and the SHA-256 of every file under `hooks/` and every `skills/*/knowledge-base/` file. The plugin's maintainer runs it before each release.
2. **Allowlist.** `verify` fails when the manifest's source is not in the trust file.
3. **Hashes.** `verify` fails on any changed, added or missing file, any symlink, and any manifest path that is absolute or contains `..`.
4. **Approval, two ways.** A source in the trust file can have:
   - `pin`: the SHA-256 of the manifest the user reviewed. `kb_trust.py pin PLUGIN --trust FILE` records it after review; any later change to the manifest fails until the user reviews and pins again. Needs no key.
   - `signer`: a principal in the user's `allowed_signers`. The maintainer signs with `ssh-keygen -Y sign -f KEY -n skill-knowledge-base kb-manifest.json`; `verify` runs `ssh-keygen -Y verify`. Needs OpenSSH only.
   - Neither: `verify` passes on hashes alone and warns. That catches drift (an entry edited without a new manifest), not tampering, because the plugin ships its own manifest.
5. `verify` refuses a trust file that sits inside the plugin.

Symlinks are refused because they can point outside the plugin. The e2e test plugin in this repo links its hook to `skills/knowledge-base/scripts/inject_rules.py`, so it fails `verify` as is; real plugins, such as work-plugins, hold copies and pass.

Daily flow for the owner: after each plugin update, run `verify`. If it fails on the pin, read the diff of `hooks/` and `knowledge-base/` since the last pin, then run `pin`.

## In the hook

`inject_rules.py` runs the check every time it is about to add local text, using `kb_trust.py` from the same `hooks/` folder (`kb.py init` copies both).

- **On** when a trust file exists: `KB_TRUST_FILE` if set, else `~/.config/skill-knowledge-base/trust.json`.
- **Fail closed.** If the check fails for any reason (source not allowlisted, changed or extra file, bad or missing signature, pin mismatch, trust file unreadable, `kb_trust.py` missing), the hook adds none of the rules or reference index. It adds only a short notice that names the reason and tells the model to follow the upstream skill and tell the user. The same reason goes to stderr. The skill itself still runs.
- **Off** when `KB_TRUST_FILE` is unset and the default trust file does not exist. The hook then works as before. This keeps existing setups and the e2e test working; turn it on by creating the trust file. Setting `KB_TRUST_FILE` to a path that does not exist does not turn it off: it fails closed.
- A source with no signer and no pin passes on hashes alone, as with `verify`.

This guards the text the hook injects. It cannot guard the hook itself: a changed `inject_rules.py` or `kb_trust.py` can skip the check. Run `kb_trust.py verify` yourself after each update; the pin then covers the hook files too.

## In the export

`kb_export.py` (and `kb.py export`) runs the same check for each skill's plugin before it writes anything, so a bot never gets text the hook would withhold. On failure it exports nothing, prints the reason to stderr and exits 1. With no trust file it exports as before.

## Options considered

- **GPG** (`gpg --detach-sign`): works the same way, but needs GnuPG and a keyring. Use it only if a key is already there; the check would call `gpg --verify` in place of `ssh-keygen`.
- **Sigstore** (`cosign sign-blob`, keyless with a GitHub identity): best for public releases, no key to keep, but adds a tool and a network call to every check. Worth it if the plugins are shared with other people.
- **OpenSSH signing** (chosen): already installed with git, and GitHub can show the same key as a commit signing key.

## Not done yet

Each is one small pull request, after the owner approves this design:

1. **Copy to work-plugins.** Its 11 plugins hold the old hook; copy the new `inject_rules.py` and `kb_trust.py` into each (or rerun `kb.py init`), then write their manifests.
2. **Run `verify` on update.** A `SessionStart` hook or the stage 2 CLI (`kb.py verify`) that runs it and warns. Same limit: it runs from inside the plugin, so the trust file and the pin are what make it hold.
3. **Content lint.** `check_kb.py` warns on entries that ask the model to run commands, open links or send data.
4. **Manifest in CI** of work-plugins, so every merged PR ships a fresh manifest.
