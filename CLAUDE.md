# CLAUDE

Before starting any task, read `CONTEXT.md` (architecture, conventions, current state). Same operating rules as `AGENTS.md`.

## SEMAPHORE — mandatory before every write (no exceptions)

Before **any** `Edit`, `Write`, `git mv`, or `rm` on productive repo files, take them with
the command — always, even when you believe you are the only agent (S-760, 2026-10-17):

```
py C:/xampp/htdocs/agentes-comun/sema.py tomar <file>... --desc "what you do" --est 1|2|3 --agente claude-<card>
```

- **Run it with the Bash timeout at 600000.** It waits and retries by itself every 10 s for up to
  9 min. Exit 0 = taken, go ahead. Exit 2 = still busy: tell Javier who holds it and why (the
  command prints it), don't edit. Never write lock lines by hand any more.
- **Busy means:** an Open lock of a session that is still alive, an old hand-written lock inside its
  TTL, or **uncommitted changes that are not yours** (a sleeping or unfinished session's work).
  Locks of dead sessions are closed automatically.
- **Release:** you don't have to. The Stop hook releases your locks on files that no longer have
  pending changes (i.e. once you commit), and SessionEnd releases all of them. To release
  earlier: `sema.py soltar <file>...` (or `--todo`).
- `--con-cambios` takes a file despite foreign uncommitted changes — **only** when Javier says so.
- `sema.py estado [<file>...]` lists the open locks with their owner alive or dead.

Full spec (edge cases, zombies, rotation): `semaforo.md` of the central repo
(`C:/xampp/htdocs/2606-thestromboliproject/semaforo.md`), section «Desde el 2026-10-17».
Skipping this — even "just this once" — breaks the guarantee for every other agent.

## After every commit

Update `CONTEXT.md` only if structure or state changed.

## Pending items for other agents — review when closing every main task

Before handing control back, review §«Pendientes otros agentes» in `CONTEXT.md`. If there are entries addressed to you: read and analyse them (do not execute), summarise to the user and ask for explicit confirmation. Never tackle them autonomously. When completed, delete the entry in the same lock.

## Repo rules

This is the release factory: never run a workflow for real, publish, or create tags without Javier's explicit order. Untracked files that aren't yours (`semaforo.txt`, `__pycache__/`) are never added to git.
