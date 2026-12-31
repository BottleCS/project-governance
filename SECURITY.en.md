# Security Policy

## Supported version

The current supported series is `4.x`.

## Reporting a security issue

Do not put tokens, passwords, private keys, cookies, or complete exploit material in a public issue. Use a private GitHub security report, or revoke the affected credentials locally before contacting the maintainer.

## Credential handling

When a credential leak is found, revoke and rotate the credential first, then handle Git history. The repository `secrets` command displays index metadata only and never returns real values.


**Languages:** [English](SECURITY.en.md) · [简体中文](SECURITY.md)
