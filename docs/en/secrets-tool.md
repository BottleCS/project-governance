# General secret tool

**Languages:** [English](secrets-tool.md) · [简体中文](../zh-CN/secrets-tool.md)






`scripts/secret_tool.py` is a service-neutral local credential entry point. It separates secret handling into explicit boundaries.

- `set` uses hidden input and writes to the operating-system credential store.
- `status` returns existence and backend metadata, never the value.
- `list` lists registered credential names, descriptions, sources, and status without reading or displaying values.
- `run` injects a value only into a child-process environment and redacts captured output.
- `redact` redacts standard input before writing it to standard output.
- `export` encrypts a credential bundle with a passphrase and can copy only the encrypted text to the clipboard.
- `import` previews an encrypted bundle first and writes it only after explicit confirmation.
- `copy` writes one credential to the clipboard only after explicit confirmation and clears it after a countdown or a clipboard change.
- `delete` requires explicit `--confirm`.

OAuth login, application creation, and user authorization remain service-owned flows. After authorization, pass the token to this tool for storage. Never put a token in command arguments, project files, or chat messages.

## Backends

Windows uses Windows Credential Manager by default. It accesses the current user's system credential store through `CredWrite` and `CredRead`. Other platforms can use the optional Python `keyring` backend. If no operating-system credential backend is available, the tool fails instead of falling back to a plaintext file.

The Windows credential API is documented by Microsoft through [CredWrite](https://learn.microsoft.com/en-us/windows/desktop/api/WinCred/nf-wincred-credwritea) and [CredRead](https://learn.microsoft.com/windows/win32/api/wincred/nf-wincred-credreadw). The cross-platform extension follows mature [Python keyring](https://github.com/jaraco/keyring) behavior.

## Baidu Netdisk example

Authorize through the Baidu Open Platform and obtain an `access_token`. Do not send it in chat.

```powershell
python scripts/secret_tool.py set baidu-netdisk access_token
```

The command requests the token twice with hidden input and shows only the service and backend after success.

List registered credential names and descriptions.

```powershell
python scripts/secret_tool.py list --json
```

Export an encrypted bundle. The bundle can be copied to another device. Neither export nor import displays plaintext values.

```powershell
python scripts/secret_tool.py export `
  --item baidu-netdisk/access_token `
  --output .\secrets.bundle `
  --confirm-export
python scripts/secret_tool.py import .\secrets.bundle
python scripts/secret_tool.py import .\secrets.bundle --confirm-local-write
```

The encrypted bundle text can be copied to the clipboard. The clipboard contains encrypted content only.

```powershell
python scripts/secret_tool.py export `
  --output .\secrets.bundle `
  --confirm-export --clipboard --clipboard-seconds 60
```

If a single credential must be pasted temporarily, explicit confirmation is required. The tool clears the clipboard after the countdown or when another program replaces it. Windows does not provide a reliable global paste event, so the tool does not pretend to know exactly when a paste finished.

```powershell
python scripts/secret_tool.py copy baidu-netdisk access_token `
  --confirm-clipboard --seconds 30
```

Check status without displaying the value.

```powershell
python scripts/secret_tool.py status baidu-netdisk access_token --json
```

Run a Baidu upload with the token present only in the child-process environment.

```powershell
python scripts/secret_tool.py run baidu-netdisk access_token `
  --env BAIDU_NETDISK_ACCESS_TOKEN -- `
  python scripts/gov.py backup baidu-upload `
    --source . --target /apps/project-governance `
    --confirm-external-write --json
```

The download path uses the same entry point.

```powershell
python scripts/secret_tool.py run baidu-netdisk access_token `
  --env BAIDU_NETDISK_ACCESS_TOKEN -- `
  python scripts/gov.py backup baidu-download `
    --source /apps/project-governance/README.md `
    --target .\README.restored.md `
    --confirm-local-write --overwrite-local --json
```

Deleting a credential requires explicit confirmation.

```powershell
python scripts/secret_tool.py delete baidu-netdisk access_token --confirm
```

## Records and boundaries

- Audit files record only time, action, service, username, backend, and status at `~/.codex/governance/secret-events.jsonl`.
- Audit files never record tokens, authorization codes, secret keys, complete command arguments, or child-process environments.
- `run` captures stdout and stderr before writing them and replaces a complete token with `<redacted>`.
- The tool never requests OAuth permission, accepts a service agreement, uploads a file, or deletes a remote file automatically.
- External uploads, releases, and permission changes still require explicit confirmation parameters.
- To rotate a credential, run `set` again. The same service and username are overwritten.
