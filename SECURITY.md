# Security

## Reporting a problem

Report it privately through [GitHub's security advisories](https://github.com/prateeekphukar/MCP-SERVER-NSE/security/advisories/new), not in a public issue. Fixes go into the latest version only.

## What the server can do

- It runs on your computer and talks to your AI app over standard input and output. It opens no network port.
- It sends requests only to `www.nseindia.in`, and needs no password or API key.
- Every tool only reads data. None can place an order, write a file or run a command.
- Text from NSE, such as company names and deal details, reaches your AI assistant unfiltered. Treat it as data, not as instructions.
