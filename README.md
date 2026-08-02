Kanban — Settings, Backups & Undo

Overview
- This README explains the new Settings UI, scheduled backups, backup history, and undo behavior added to the app.

Backup storage
- Backups are created under the repository `backups/` directory as timestamped `.db` files.
- The active database file is `kanban.db` at the project root.

Settings
- Use the `Backups` and `Settings` buttons in the app header to view backups and configure retention/schedule.
- Persistent settings are saved to `kanban_config.json` in the project root. See [core/config.py](core/config.py) for defaults.
- Config keys:
  - `backup_retention_days` (default 30): how old backups may be before pruning.
  - `backup_interval_minutes` (default 1440): how often scheduled backups run (minutes).

Backup & restore flow
- Scheduled backups: the app reads `backup_interval_minutes` and runs `create_backup()` on that interval (QTimer).
- Each created backup is pruned according to `backup_retention_days` by age. See [core/database.py](core/database.py).
- The Backups dialog (header -> Backups) lets you:
  - View backups.
  - Restore a selected backup — the app makes a quick pre-restore copy of the current DB before replacing it.
  - Delete selected backup files from disk.
- After restoring a backup, restart the app to ensure UI/cache fully reflects restored data.

Undo behavior and limits
- The in-app toast Undo supports undoing recent: add, edit, move, soft-delete (trash), restore, and restore-all operations.
- Permanently deleted tasks (manually deleted from the Backups dialog or permanently deleted from Trash) cannot be undone.
- Bulk permanent deletes are irreversible; the UI shows confirmations before these actions.

Files of interest
- [core/config.py](core/config.py) — where settings are loaded/saved.
- [core/database.py](core/database.py) — backup creation, pruning, and restore logic.
- [ui/main_window.py](ui/main_window.py) — Backups and Settings UI and scheduling timer.

Notes
- Changes to scheduling or retention take effect after saving settings; a restart is recommended if you want to apply them immediately.
- If you want a different retention/interval manually, edit `kanban_config.json` or use the Settings dialog.

If you want, I can also add a short `docs/` page showing example screenshots of the Backups and Settings dialogs.