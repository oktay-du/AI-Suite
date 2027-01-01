# Offline updates

This source snapshot targets existing AI Suite installations. It contains no executable, release key, enabled update channel or personal search paths. A maintainer must verify the previous public release hashes before enabling an upgrade. The empty allowlist in bases.json deliberately rejects unfamiliar existing files.

Build AI-Suite.exe from desktop_windows.go in the project root before running package tests. Keep the executable outside version control. A local dry run uses --check. A real update requires UPDATE in interactive mode. Stop all workers and save your work first. Rollback uses --rollback and ROLLBACK. Backups can contain private configuration. Never upload them.
