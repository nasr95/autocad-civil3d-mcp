# Security

## Reporting a problem

Please write to nasrallah1995@outlook.com and do not open a public issue for it. Say which version you use, what
happened and how to repeat it. Remove your own drawings and paths first. This is a small open source project, so there
is no promised reply time.

## Supported versions

Only the latest release gets fixes. The tool is in alpha.

## What the tool can reach

- It runs on your computer. The plugin listens on 127.0.0.1 only, and every request carries a token kept in your own
  Windows account.
- It can read and change the drawings you open. Civil 3D asks once before the plugin's first edit to each drawing.
- `ALLOWED_PATHS` limits the folders it may use, and `READ_ONLY=true` stops every change.
- Raw commands, AutoLISP and C# are separate tools that a batch can never call.
- Try it on a copy of your drawing.
