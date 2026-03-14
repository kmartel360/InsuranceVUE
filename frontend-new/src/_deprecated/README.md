# _deprecated

Local-only safety snapshots — **not tracked by git** (see .gitignore).

## ts-migration-phase2-backups/

Snapshot of the 34 Vue SFCs that currently have `// @ts-nocheck` at the top of their `<script setup lang="ts">` block. These are the files queued for phase-2 TypeScript cleanup (removing the nocheck and adding proper types).

**Created:** 2026-03-14 after phase-1 `lang="ts"` migration commit `ec6c1db`

**To restore a file if a batch edit goes wrong:**
```
copy src\_deprecated\ts-migration-phase2-backups\<relative-path> src\<relative-path>
```
Or just use git:
```
git checkout ec6c1db -- frontend-new/src/<relative-path>
```

**To refresh the backup** (e.g. before starting a new phase-2 batch):
```
python src\_deprecated\backup_phase2.py
```
