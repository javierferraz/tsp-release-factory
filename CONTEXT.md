# tsp-release-factory — CONTEXT

Read this before touching any code.

> **BEFORE ANY WRITE — semaphore protocol is mandatory (see §Conventions and `semaforo.md`)**
> Every `Edit`, `Write`, `git mv`, or `rm` requires taking the file first with `sema.py tomar` (see `CLAUDE.md`).
> No exceptions — not even when you think you are the only agent active.

## 1. Resumen

Fábrica de builds y publicación de las apps de The Stromboli Project (TSP). Construye, firma y prueba los instaladores (Windows y Linux) en runners de GitHub, sin depender del portátil, y publica la tanda de releases aprobada. Es un repo de **infraestructura de CI**: no contiene ninguna app, solo los workflows y scripts que construyen las de otros repos (`javierferraz/<repo-app>`). Plan completo en el repo central (`2606-thestromboliproject`): `docs/distribucion/releases-automaticas.md` (S-1069). Detalle operativo de cada workflow: `README.md`.

## 2. Stack

- GitHub Actions (`.github/workflows/*.yml`), acciones fijadas por SHA.
- Python (scripts de `scripts/`, tests con pytest; en CI 3.12, en el portátil se ve 3.14), PowerShell (smokes de instalador) y shell.
- Apps que construye: Tauri (Node 22 + Rust, NSIS, AppImage/.deb) y PySide6 (PyInstaller + Inno Setup, AppImage/.deb).
- Firma: Azure Trusted Signing (Authenticode) vía `signing/sign.cmd`; `.sig` del actualizador Tauri con clave por app.

## 3. Estructura

| Ruta | Qué hay |
|---|---|
| `.github/workflows/` | `build-tauri-windows`, `build-tauri-linux`, `build-pyside-windows`, `build-pyside-linux` (construir), `publish` (publicar una tanda ya construida), `tanda` (el «sí» de la tanda), `auto` y `veto` (publicación automática salvo veto) |
| `scripts/` | `tanda.py` (plan, integrar, sellar, notas, auto, vetar), `publish.py` (publicación completa, en seco por defecto), `mock_servers.py` (FTP y sign-manifest simulados), `web_json.py`, `anterior.py`, `informe_visual.py`, `pruebas_windows.py`, `verify_minisign.py`, `vigilar_run.sh`, smokes `smoke-nsis.ps1` / `smoke-inno.ps1` / `smoke-update.ps1` |
| `tests/` | pytest de los scripts: `test_tanda`, `test_publish`, `test_web_json`, `test_informe_visual`, `test_pruebas`, `test_vigilar_run`, `test_firma_tauri` |
| `config/` | `linux-apt-extra.txt` (paquetes apt extra por app), `tests-en-windows.txt` (apps PySide6 cuyos tests no corren en Linux), `publish-requirements.txt` (versiones fijadas de `publish.yml`) |
| `signing/` | `sign.cmd` y `metadata.json` (Azure Trusted Signing); `tauri-cli/` (CLI de Tauri fijada que firma el `.sig` de todas las apps con la versión dentro, S-1673) |
| `vendor/` | `osslsigncode` 2.9 (`.deb`) para comprobar Authenticode en `publish.yml` |
| `docs/` | Investigación de la tanda del 2026-12-02 (`investigacion-release-2026-12-02.md`) |

## 4. Flujo principal

1. El Vigía Releases del central prepara la tanda en `docs/distribucion/tandas/<fecha>.json` y avisa por Telegram.
2. `tanda.yml` («Sí, publica la tanda», o `auto.yml` pasadas 3 h sin veto) lee la tanda con `tanda.py plan`, integra las ramas `Rama: terminada`, sube versión, sella el CHANGELOG, crea el tag `vX.Y.Z` en el repo de la app y lanza los builds que falten.
3. Los builds dejan los ficheros como prerelease en la Release del repo de la app.
4. `publish.yml` publica (comprobaciones, FTP, manifest, web del central); en ensayo corre en seco con servidores simulados.
5. El resultado queda en el central (`docs/distribucion/tandas/resultados/<fecha>.json`), que cierra la tanda y avisa.

## 5. Convenciones

- **Multi-agent semaphore — MANDATORY before every write:**
  Before any `Edit`, `Write`, `git mv`, or `rm` on productive files, take them with
  `py C:/xampp/htdocs/agentes-comun/sema.py tomar <file>... --desc "…" --est 1|2|3 --agente claude-<card>`
  (Bash timeout 600000; it retries by itself). Exit 0 = go ahead; exit 2 = busy, report who holds it and don't edit.
  Locks are released by the Stop/SessionEnd hooks once the file is committed. Never write lock lines by hand.
  Full spec + edge cases: `semaforo.md`. The system is cooperative — it only works if **every agent follows it always**, even when alone.
- **Pendientes otros agentes:** buzón asíncrono de §9. Al terminar cada tarea principal, léelo; si hay entradas para ti, resúmelas al usuario y pide confirmación explícita antes de abordarlas. Nunca las ejecutes por tu cuenta.
- **Dispara el usuario o el vigía, no el código.** Los workflows de build y publicación son `workflow_dispatch`; publicar de verdad exige el «sí» (o la espera sin veto de `auto.yml`). Nunca lances un workflow en real sin orden expresa.
- **No pisa nada:** un build falla antes de construir si la Release ya tiene los ficheros; `publish.py` va en seco salvo `--publicar`.
- **Claves del actualizador Tauri:** las graba el agente en los secretos del repo (`TAURI_KEY_<SLUG>`), nunca se piden a Javier (README §Secretos).
- Entradas de los workflows validadas y pasadas por variable de entorno, nunca interpoladas en el script; `.cmd` y `.ps1` con CRLF (`.gitattributes`).
- Tests: `python -m pytest tests -q -p no:cacheprovider` (así los lanza `publish.yml`; algunos tests de Authenticode real solo corren en CI).

## 6. Estado actual

- Repo en `main`, sin tags de versión; remoto `origin` (`javierferraz/tsp-release-factory`). Hay además una rama `ci/render-real-prueba`.
- Últimos cambios (git log): entrada de apps nuevas en el manifest con «What's new» a su guía de la web (S-216), publicación automática de la tanda a las 3 h salvo veto (R12) y arreglos de la tanda tras el fallo parcial del 2026-12-02 (S-1451, S-1452).
- Secretos y su uso: README §Secretos.

## 7. Roadmap / siguientes pasos

No hay roadmap escrito en este repo; el plan vive en el central (`docs/distribucion/releases-automaticas.md`). Pendiente en README: quitar los tests duplicados de `build-tauri-windows` (propuesta «Dónde corre cada test», sin aplicar).

## 8. Riesgos e incertidumbres

- **README desfasado en una frase:** su cabecera dice que todos los workflows son `workflow_dispatch`, pero `auto.yml` tiene además `schedule` cada 30 minutos (por defecto solo informa; la publicación real depende de `tanda.py auto`). Se deja el README como está, sin corregir.
- No se ha comprobado qué comprobaciones automáticas debería pasar el repo antes de fusionar (no hay `.claude/checks.json`); la única suite visible es `tests/` (pytest).
- Rama `ci/render-real-prueba`: no se sabe si sigue viva o es un resto; no se ha revisado.
- Los scripts dependen de scripts y ficheros del repo central (`sync_fallback_hrefs.py`, `ftp_release.py`, `validate_manifest.py`…) que no están aquí; no se han auditado desde este repo.

## 9. Pendientes otros agentes

> Buzón asíncrono entre agentes. Cuando un agente detecta una tarea que pertenece
> a otro, la deja anotada aquí. Cada agente, al terminar su tarea principal,
> revisa esta sección, lee las entradas dirigidas a él y pide confirmación al
> usuario antes de abordarlas.

- *(vacío de momento)*
