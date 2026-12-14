# AGENTS

Antes de empezar cualquier tarea, lee `CONTEXT.md`: contiene la arquitectura, las convenciones y el estado actual del repo.

## Semáforo — obligatorio antes de cada escritura

```
Before any Edit / Write / git mv / rm on productive repo files, take them:
  py C:/xampp/htdocs/agentes-comun/sema.py tomar <file>... --desc "…" --est 1|2|3 --agente claude-<card>
It waits and retries by itself (up to 9 min). Exit 0 = go ahead; exit 2 = busy: report who holds it, don't edit.
Exit 3 = not taken and waiting won't fix it (unfinished merge/rebase, or abandoned foreign changes): report it, don't edit.
Released automatically once you commit (Stop hook) or the session ends. Never write lock lines by hand.
--con-cambios takes a file despite foreign uncommitted changes: only when the user says so.
sema.py estado [<file>...] lists the open locks.
Full spec: semaforo.md. Skipping this breaks the system for everyone.
```

## Al terminar

- Después de cada `git commit`, actualiza `CONTEXT.md` solo si cambió la estructura o el estado.
- Al terminar cada tarea principal, antes de devolver el control, revisa la sección «Pendientes otros agentes» de `CONTEXT.md`. Si hay entradas dirigidas a ti, léelas y analízalas sin ejecutarlas, resúmelas al usuario y pide confirmación explícita. Nunca las abordes por tu cuenta; al completarlas, borra la entrada en el mismo lock.

## Reglas propias del repo

- Es la fábrica de releases: no lances workflows en real, no publiques ni crees tags sin orden expresa.
- Los ficheros sin trackear ajenos (`semaforo.txt`, `__pycache__/`) no se añaden a git.
