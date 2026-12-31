# Baidu Netdisk backup adapter

**Languages:** [English](baidu-netdisk.md) · [简体中文](../zh-CN/baidu-netdisk.md)






The adapter uses the Baidu Netdisk Open Platform upload sequence used by the
official-compatible SDKs and mature integrations.

1. Precreate the remote file and obtain an `uploadid`.
2. Upload missing slices to `superfile2` with a multipart request.
3. Create the file to merge the slices.

## Authentication

Create and authorize an application in the Baidu Netdisk Open Platform, then
put the access token in the process environment.

```powershell
$env:BAIDU_NETDISK_ACCESS_TOKEN = "<token from the authorization flow>"
```

The token is never accepted as a command-line argument and is never written to
project files, logs or JSON output. Store it in an operating-system credential
manager or another approved secret manager, then inject it into the process.

## Commands

Generate a local plan without network access or external writes.

```powershell
python scripts/gov.py backup baidu-upload --source . --target /apps/project-governance --json
```

Execute the upload only after reviewing the plan and explicitly confirming the
external write.

```powershell
python scripts/gov.py backup baidu-upload --source . --target /apps/project-governance --ondup fail --confirm-external-write --json
```

Generate a restore plan or restore one remote file after reviewing the local
target path.

```powershell
python scripts/gov.py backup baidu-download --source /apps/project-governance/README.md --target .\README.restored.md --json
python scripts/gov.py backup baidu-download --source /apps/project-governance/README.md --target .\README.restored.md --confirm-local-write --overwrite-local --json
```

The source can be one file or a directory. Directory plans skip `.git`, virtual
environments, `node_modules`, Python caches, `build`, `dist` and other generated
dependency directories. The adapter reports every remote path, size, MD5 and status. It
also skips common environment and private-key files during directory scans.
An explicitly selected single file is still uploaded because that is an intentional
user choice. It does not delete remote files and does not claim that a remote upload is a
complete disaster-recovery backup until a separate restore has been verified.

`--ondup` supports `fail`, `newcopy` and `overwrite`. The default is `fail`.
Use `overwrite` only with an explicit review because it can replace a remote
file.

## Verification and boundaries

- The default plan is local and can run without a token.
- Confirmed uploads require `BAIDU_NETDISK_ACCESS_TOKEN`.
- Transient HTTP and network failures use bounded exponential retry.
- The adapter attempts Baidu's dynamic upload-host locator and falls back to the documented upload endpoint.
- API errors are reduced to error codes and sanitized messages.
- Empty files are rejected before any network write because the Open Platform upload flow does not reliably support zero-byte precreate requests.
- The restore command downloads one remote file through metadata and dlink, then atomically replaces the local target.
- A production restore drill should still verify a complete backup set and application behavior.
- No real account upload is performed by the automated test suite.

The implementation uses Python standard-library HTTP and multipart encoding.
The upload sequence follows the [Baidu Netdisk Open Platform](https://yun.baidu.com/open/platform),
the [Baidu Netdisk Go SDK API description](https://pkg.go.dev/github.com/baidu-netdisk/baidu-drive-sdk-go@v0.2.0/baidudriver/api),
and the [Baidu Netdisk MCP integration](https://github.com/baidu-netdisk/mcp).
