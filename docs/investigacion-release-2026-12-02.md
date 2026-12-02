# Investigación — tanda de releases del 2026-12-02 publicada a medias

- **Tarea:** S-1451 (Roaring Lion T-2026-12-02-03). Solo investigación: no se ha arreglado, relanzado, fusionado ni etiquetado nada.
- **Run:** [46839571943](https://github.com/javierferraz/tsp-release-factory/actions/runs/46839571943) (`tanda.yml`, real, 08:15–08:27 UTC, conclusión `success`), con su build [46839655730](https://github.com/javierferraz/tsp-release-factory/actions/runs/46839655730) y su publish [46840548630](https://github.com/javierferraz/tsp-release-factory/actions/runs/46840548630).
- **Tanda:** `docs/distribucion/tandas/2026-12-02.json` del central (generada 05:08 UTC, estado final `parcial`).
- **Método:** log completo del run (`gh run view --log`) y su artefacto `resultado-tanda.json`; después, clones limpios de los cuatro repos y los **mismos scripts de la fábrica** (`scripts/tanda.py integrar` y `sellar`, en `main` = `28c0c17`, el commit que usó el run) con el plan de la tanda. Los tres fallos se reproducen idénticos. Fábrica a la hora del informe: `main` = `28c0c17`, sin cambios desde el run.

## Resumen

| App | Qué pasó | Causa raíz | Arreglo inmediato (producto) | Arreglo de fondo (fábrica / vigía) |
|---|---|---|---|---|
| Tidy Koala 1.8.0 | Publicada solo en Windows | **No es un fallo**: la app es solo de Windows por decisión de producto; la tanda no pidió Linux | Nada | Que el aviso diga «solo Windows (sin Linux por diseño)» y que «Linux 19 min» no parezca un build de Linux |
| Clever Cat 1.9.1 | Fuera al integrar | `feat/tab-copy-path` y `s1416` tocan **la misma línea** de `package.json` (`scripts.test`); cada una por separado entra limpia, juntas chocan. El vigía solo las prueba **de una en una** | Fusionar las dos ramas con la línea `test` que lleve los dos ficheros de test | El vigía debe probar la fusión **acumulada**, en el mismo orden que la fábrica |
| Neat Bluejay 1.7.0 | Fuera al subir versión | `src-tauri/Cargo.toml` está en **`0.1.0`** desde junio y nunca siguió la versión de la app (`1.6.0`); el script busca `version = "1.6.0"` | Poner `1.6.0` en `Cargo.toml` y en su entrada de `Cargo.lock` | `subir_version` debe reconocer la versión del `[package]` por el nombre del crate, no por la versión vieja |
| Clear Parrot 1.4.0 | Fuera en el commit | **Commit vacío**: `1.4.0` ya estaba subida y sellada en `master` desde noviembre (sin publicar), así que `sellar` no tocó nada y `git commit` falló con «nothing to commit». No es el tag ni los permisos | Que la próxima tanda use otra versión (recomendado 1.4.1, quitando una línea duplicada del CHANGELOG) o resellar 1.4.0 con lo nuevo | El vigía no debe proponer una versión ya sellada si después ha entrado más; la fábrica no debe intentar un commit vacío |

**¿Causa común de 2-4?** Tres causas técnicas distintas, pero **un mismo hueco**: el vigía (`scripts/tanda_releases.py` del central) da la tanda por buena comprobando cada condición por separado y sin ejecutar lo que la fábrica hará después (integrar todas las ramas juntas, subir la versión, commitear), y **no hubo ensayo** (`dry_run`) entre la generación de la tanda (05:08) y el run real (08:15). El ensayo ejecuta `integrar`, `sellar` y el commit + tag en local (`tanda.yml:121-130`, solo se salta el push y los builds), así que habría sacado los tres fallos antes de publicar. Detalle en la sección «Causa común».

> **Actualización (S-1452, mismo día): arreglado.** Javier dio luz verde a los arreglos. Ensayo de
> punta a punta en clones nuevos, con el vigía y la fábrica arreglados: **Cat 1.9.1** integra sus dos
> ramas y pasan sus 38 tests; **Bluejay 1.7.0** sube Cargo de 0.1.0 a 1.7.0; **Parrot** sale como
> **1.4.1** sin la línea repetida. Qué cambió:
>
> - **Fábrica** (`tanda.py`, `tanda.yml`): versión de Cargo por `[package]` sea cual sea la vieja;
>   versión ya sellada sin nada nuevo → solo el tag, sin commit vacío (con algo nuevo, para con el
>   motivo); al sellar se quitan de Unreleased las líneas ya selladas (las repetía la unión de notas
>   de `settings-aire`, rama de antes del resellado de la 1.4.0; no hizo falta tocar la rama).
> - **Vigía** (central): ramas probadas una tras otra con las anteriores dentro; con una versión
>   sellada sin publicar y más cambios, propone la siguiente; el detector separa lo sellado sin
>   publicar, que ya no cuenta como «sin anotar» (de ahí las diez líneas duplicadas de Parrot).
> - **Clever Cat:** en `feat/tab-copy-path` y `s1416`, `npm test` corre `"scripts/*.test.mjs"`:
>   la línea es la misma en las dos y ya no chocan. Sin fusión manual (el contrato Turbo no deja
>   resolver conflictos de fusión).
> - **Koala:** el aviso de cierre dice «no tiene versión Linux, por diseño» y que los minutos de
>   Linux incluyen la orquestación.
>
> Lo que sigue abajo describe el estado **antes** de estos arreglos.

**Importante:** el aviso dice «Las que quedaron fuera vuelven a salir en la próxima tanda». Vuelven a entrar, **pero fallarán igual**: las ramas y las principales siguen en los mismos commits que en el run (comprobado con `git ls-remote`), y el detector de ramas del vigía, ejecutado hoy sobre los clones, vuelve a dar por buenas las mismas ramas (ver «Estado y próxima tanda»).

---

## 1. Tidy Koala 1.8.0 — solo Windows

**Veredicto:** se **omitió** Linux a propósito; no falló nada.

**Causa raíz.** Tidy Koala no tiene versión de Linux por decisión de producto: coloca iconos manipulando el `SysListView32` del escritorio de Windows, que no tiene equivalente en Linux. La tanda solo pide las plataformas que dice su configuración.

**Evidencia.**
- `2606-thestromboliproject/docs/distribucion/tanda-config.json:15` → `"tidy-koala": {"repo": "javierferraz/2608-tidy-koala", "stack": "pyside", "platforms": ["windows"]}`; el `_comentario` (línea 2) dice «Tidy Koala solo Windows (la app es solo de Windows)».
- `2606-thestromboliproject/docs/portability/app-matrix.md:31` → «**N0 — sin objetivo Linux (decisión de producto)**».
- Tanda `2026-12-02.json`: `tidy-koala 1.8.0 … "platforms": ["windows"]`.
- Plan del run (log 08:15:21.6393443Z): `tidy-koala 1.8.0: crear_tag, build_windows, integra ajustes-equilibrio fix-atajo-limite-zonas zona-privada zona-privada-prototipos` — no aparece `build_linux` (`scripts/tanda.py:107` solo lo pone si `'linux' in app['platforms']`).
- Log 08:21:24.2159301Z: `- tidy-koala 1.8.0: build de windows verde`; 08:21:34.4094837Z: `publish.yml con: [{"app":"tidy-koala",…,"platforms":["windows"]}]`; `resultado-tanda.json`: `"estado": "publicada"`, un solo fichero `tidy-koala-v1.8.0-windows-x64-setup.exe` (35,3 MB).
- Manifest del central: `tidy-koala` `windows-x64` = `1.8.0`, `linux-x64` = sin versión.

**Sobre «Linux 19 min».** No hubo ningún build de Linux en esta tanda. Los 19 minutos «linux» son los runners Ubuntu de la propia orquestación: el job `publish` (08:21:40 → 08:27:03, 6 min, `tanda.yml:209`) más el propio job `tanda`, que espera a los demás (`tanda.yml:230`: `l=$(( l + ($(date +%s) - JOB_START) / 60 + 1 ))`, unos 13 min). Los 6 de Windows son `checks` (1) + `windows` (5) del build 46839655730.

**Arreglo propuesto (opcional, cosmético).** En el aviso de Telegram, marcar las apps de una sola plataforma por diseño («Windows; sin Linux por diseño») y llamar «orquestación (Ubuntu)» a los minutos que no son builds de Linux, para que no parezca una publicación a medias.

---

## 2. Clever Cat 1.9.1 — `s1416` choca en `package.json`

**Veredicto:** conflicto real de código **entre las dos ramas de la tanda**, no entre `s1416` y la `main` del repo.

**Causa raíz.** La fábrica integra las ramas en orden (`feat/tab-copy-path` y después `s1416`). Las dos salen de `main` (`s1416` de su punta `66bfbfb`; `feat/tab-copy-path` de `4dc3951`, del 2026-11-17, con la misma línea 11) y cada una añade un fichero de test distinto a la **misma línea** de `package.json` (línea 11, `scripts.test`). La primera entra (su único conflicto es en `CONTEXT.md`, que la fábrica une sola); la segunda choca con la principal **ya modificada por la primera**. El vigía no lo vio porque prueba cada rama por separado contra la principal original (`2606-thestromboliproject/scripts/tanda_releases.py:278-283`, `merge-tree … base, sha`).

**Evidencia.**
- Log 08:15:27.2745019Z: `- clever-cat 1.9.1: no pude integrar sus ramas terminadas (la rama s1416 choca con la principal en package.json), fuera`.
- Reproducción con el script de la fábrica sobre un clon de `main` (`66bfbfb`): `tanda.py integrar` → integra `feat/tab-copy-path` (`0a40437 Integra feat/tab-copy-path (tanda 2026-12-02)`) y sale con `::error::la rama s1416 choca con la principal en package.json`, rc=1. Único fichero en conflicto: `package.json`.
- `git merge-tree --write-tree` contra `origin/main`: `2db3aef` (tab-copy-path) sola → rc=1 solo en notas; `40a54d5` (s1416) sola → **rc=0, limpia** (su base es la propia `main`); `40a54d5` sobre la `main` con tab-copy-path ya integrada → **rc=1 en `package.json`**.

**Líneas en conflicto** (`package.json:11`, base `66bfbfb` = punta de `main`):

```
<<<<<<< HEAD   (main + feat/tab-copy-path, commit 7ef1a7e del 2026-11-29, «Copy path» en la pestaña)
    "test": "node --test scripts/a11y.test.mjs scripts/ai-language.test.mjs scripts/report-problem.test.mjs scripts/tab-context-menu.test.mjs",
=======        (s1416, commit 671fa41 del 2026-12-01, menú ✨ sin clave)
    "test": "node --test scripts/a11y.test.mjs scripts/ai-language.test.mjs scripts/ai-sin-clave.test.mjs scripts/report-problem.test.mjs",
>>>>>>> 40a54d53953c9e22d6120c735fbf8af8dad52e11
```

Línea en la base: `"test": "node --test scripts/a11y.test.mjs scripts/ai-language.test.mjs scripts/report-problem.test.mjs",`. Un lado añade `scripts/tab-context-menu.test.mjs` al final; el otro, `scripts/ai-sin-clave.test.mjs` en medio. No hay más conflictos en código.

**Arreglo propuesto.**
1. **Inmediato (repo de Clever Cat, próxima sesión):** integrar las dos ramas a mano en `main` con la línea que lleva los dos tests: `"test": "node --test scripts/a11y.test.mjs scripts/ai-language.test.mjs scripts/ai-sin-clave.test.mjs scripts/report-problem.test.mjs scripts/tab-context-menu.test.mjs"`, pasar `npm test` y subir `main`. Con las dos ya dentro, la próxima tanda no tiene ramas que integrar en Cat. Alternativa: llevar `main` + tab-copy-path a `s1416`, resolver allí y volver a marcarla `Rama: terminada`.
2. **De fondo (vigía, `tanda_releases.py:ramas_terminadas`):** probar las ramas **acumuladas** en el orden en que las integrará la fábrica (cada `merge-tree` sobre el resultado del anterior, por ejemplo con `commit-tree` del árbol que devuelve) y sacar a `ramas_fuera` la que choque con las anteriores, con el motivo «choca con la rama X en package.json». Así sale el resto de la app en vez de quedarse fuera entera.

---

## 3. Neat Bluejay 1.7.0 — «Cargo.toml: esperaba 1 versión(es) que cambiar y hay 0»

**Veredicto:** el `Cargo.toml` de Bluejay no lleva la versión de la app.

**Causa raíz.** `subir_version` (stack tauri) lee la versión actual de `src-tauri/tauri.conf.json` (`scripts/tanda.py:130-131` → `1.6.0`) y la sustituye en cada fichero buscando **ese mismo número** (`tanda.py:160`: `_sub_una(cargo, rf'^(version\s*=\s*"){v}"', …)` con `v = re.escape("1.6.0")`). En Bluejay, `src-tauri/Cargo.toml:3` dice `version = "0.1.0"` desde el F4 (commit `5a87701`, 2026-06-27) y nunca se ha subido: las releases anteriores se hicieron a mano y Tauri toma la versión de `tauri.conf.json`, así que nadie lo notó. La expresión encuentra 0 coincidencias y `_sub_una` lanza el `Fallo` (`tanda.py:123-125`). No es formato, ni ruta, ni workspace de Cargo, ni versión ya subida.

**Evidencia.**
- Log 08:21:30.1219323Z: `- neat-bluejay 1.7.0: no pude subir la versión o sellar el CHANGELOG (Cargo.toml: esperaba 1 versión(es) que cambiar y hay 0), fuera` (antes, 08:21:30.0883486Z, las cuatro ramas se integraron bien).
- `2606-neat-bluejay` `origin/master` (`701c572`): `src-tauri/tauri.conf.json:4` `"version": "1.6.0"`, `package.json:4` `"version": "1.6.0"`, `src-tauri/Cargo.toml:3` `version = "0.1.0"`, `src-tauri/Cargo.lock:2492-2493` `name = "neat-bluejay"` / `version = "0.1.0"`. `Cargo.toml` es un `[package]` normal (línea 1), sin `[workspace]`.
- Reproducción: `tanda.py integrar` → `arranque-sin-bordes s1308 s1416 settings-aire`, rc=0; después `tanda.py sellar --version 1.7.0 --stack tauri` → `::error::Cargo.toml: esperaba 1 versión(es) que cambiar y hay 0`, rc=1, con `tauri.conf.json`, `package.json` y `package-lock.json` ya cambiados en el clon (en el run no se subió nada: el fallo corta antes del commit).
- Contraste: en Clever Cat (`1.9.0`/`1.9.0`) y Clear Parrot (`1.4.0`/`1.4.0`) `Cargo.toml` sí va a la par con `tauri.conf.json`.

**Arreglo propuesto.**
1. **Inmediato (repo de Bluejay, próxima sesión):** poner `version = "1.6.0"` en `src-tauri/Cargo.toml:3` y regenerar `Cargo.lock` (o cambiar su entrada `neat-bluejay`), commit en `master`. Con eso la próxima tanda sube 1.6.0 → 1.7.0 en los cinco ficheros.
2. **De fondo (fábrica, `tanda.py:158-165`):** hacer con `Cargo.toml` y `Cargo.lock` lo mismo que S-1327 ya hace con `package-lock.json`: reconocer la versión del `[package]` (y de la entrada del crate en el lock) por su nombre y sustituir la que haya, sea cual sea, en vez de exigir que sea la de `tauri.conf.json`. Con un test que reproduzca el caso Bluejay (`tests/test_tanda.py` solo prueba Cargo.toml ya sincronizados, líneas 86, 110 y 122). Opcional: que el vigía avise de la desincronía al preparar la tanda.

---

## 4. Clear Parrot 1.4.0 — «no pude hacer el commit o el tag»

**Veredicto:** falló el **commit**, por estar **vacío**. No llegó al tag, no fue un tag ya existente ni un problema de permisos.

**Causa raíz.** La versión 1.4.0 ya está subida y sellada en `master` desde el 14 de noviembre («release: v1.4.0 — versión y CHANGELOG sellado … Sin publicar», commit `b9be2a9`), resellada el 22 («release: v1.4.0 incluye Report a problem (S-1184) y Settings de Animal Tools…», commit `e140026`, el mismo del tag `v1.4.0-factory-test`), y nunca se publicó (lo último publicado es 1.3.2). El vigía propone `1.4.0` con tipo `codigo` porque la versión del código va por delante de la publicada (`tanda_releases.py:90-94`). En la fábrica:
- `subir_version` devuelve `[]` porque la versión actual ya es la nueva (`tanda.py:141-143`);
- `sellar_changelog` devuelve `False` porque ya existe `## [1.4.0]` (`tanda.py:217-218`) — y lo hace **antes** de añadir las 10 líneas `changelog_extra` del vigía, que se pierden en silencio;
- `sellar` imprime una lista vacía; `git add -- ` sin ficheros no falla («Nothing specified, nothing added.», rc=0) y `git commit` sí: «nothing to commit, working tree clean» (`tanda.yml:129-130`).

Además, las tres ramas integradas meten sus cambios en `## [Unreleased]`, por encima de `## [1.4.0]`: aunque el commit vacío se hubiera saltado, un tag `v1.4.0` sobre esa punta llevaría código que el CHANGELOG no atribuye a la 1.4.0.

**Evidencia.**
- Log 08:21:34.0205399Z: `- clear-parrot 1.4.0: ramas integradas en la principal: s1279-ui-fit s1416 settings-aire`; 08:21:34.0539233Z `Nothing specified, nothing added.`; 08:21:34.0587571Z `Your branch is ahead of 'origin/master' by 10 commits.`; 08:21:34.0588474Z `nothing to commit, working tree clean`; 08:21:34.0602061Z `- clear-parrot 1.4.0: no pude hacer el commit o el tag, fuera`.
- `2606-clear-parrot` `origin/master` (`494d3c7`): `CHANGELOG.md:11` `## [1.4.0] — 2026-11-22`; `src-tauri/tauri.conf.json:4`, `package.json:4` y `src-tauri/Cargo.toml:3` ya en `1.4.0`.
- Tags: `v1.4.0` **no existe** (API: 404); sí existe `v1.4.0-factory-test` (pre-release del 2026-11-24, commit `e140026`).
- Reproducción: `tanda.py integrar` → `s1279-ui-fit s1416 settings-aire` (10 commits por delante); `tanda.py sellar --version 1.4.0` → rc=0 con salida vacía; `git add -- ` → «Nothing specified, nothing added.», rc=0. El `git commit` vacío no se repitió en local (el hook de Turbo no deja commitear desde un comando compuesto); su salida es la del log del run.
- Hallazgo secundario: las 10 líneas `changelog_extra` del vigía repiten cambios que ya están en `## [1.4.0]` (S-1105, S-1160, S-1184, S-1212, S-547, S-707, S-667, S-1181/S-641…). El vigía las dio por «sin anotar» aunque ya lo estaban; no se ha investigado más por qué.

**Arreglo propuesto.**
1. **Inmediato (decisión de versión, Javier):** la próxima Clear Parrot tiene que salir con una versión que recoja también lo nuevo. Lo realmente nuevo tras integrar las tres ramas son solo cambios (`### Changed`: S-1214 ×3, S-1416, S-1421); el `### Added` «Report a problem» (S-1184) que trae una de las ramas a `[Unreleased]` **es un duplicado** de lo que ya está en `## [1.4.0]` (comprobado en el clon tras `integrar`). **Recomendado: 1.4.1**, quitando antes esa línea duplicada del `[Unreleased]`, y dejando 1.4.0 como versión sellada que no llegó a publicarse. Si la línea duplicada se queda, `proponer_version` la contaría como `Added` y pediría 1.5.0 (`tanda_releases.py:97-98`). Alternativa: resellar a mano el `[Unreleased]` dentro de `## [1.4.0]` con fecha nueva (1.4.0 nunca se publicó) y que la tanda solo etiquete. Alternativa: resellar a mano el `[Unreleased]` dentro de `## [1.4.0]` con fecha nueva (1.4.0 nunca se publicó) y que la tanda solo etiquete.
2. **De fondo (vigía, `proponer_version`):** si la versión «por delante» ya está sellada en el CHANGELOG y hay contenido en `[Unreleased]` o ramas que integrar, proponer la siguiente desde esa versión (minor si hay `Added`), no reutilizarla.
3. **De fondo (fábrica):** si `sellar` no toca nada, no intentar un commit vacío: saltar el commit y etiquetar solo si `[Unreleased]` está vacío; si no, dejar la app fuera con un motivo claro («la 1.4.0 ya está sellada y hay cambios sin sellar») en vez de «no pude hacer el commit o el tag». Y mover el `if re.search(## [version])` de `sellar_changelog` para que no descarte sin avisar las líneas `changelog_extra`.

---

## Causa común (puntos 2-4)

- **Causas técnicas distintas:** conflicto entre dos ramas (Cat), fichero de versión desincronizado (Bluejay) y versión ya sellada (Parrot). No hay un único bug que las explique.
- **Hueco compartido:** las tres son condiciones que **se deciden en el vigía y solo se descubren en la fábrica**. El vigía comprueba cada rama por separado (`tanda_releases.py:278`), no mira si `Cargo.toml` sigue la versión y propone una versión ya sellada (`tanda_releases.py:90-94`). Nada ejecuta `integrar` + `sellar` + commit sobre la tanda real antes del «sí».
- **No hubo ensayo:** el único run de `tanda.yml` posterior a la generación de la tanda (05:08 UTC) es el real (`46839571943`, 08:15). El anterior (`46765798223`, 2026-12-01 23:01) es de otra tanda. El ensayo (`dry_run: true`, el valor por defecto) ejecuta clonar, `integrar`, `sellar` y el commit + tag local (`tanda.yml:121-130`); habría parado las tres apps con los mismos mensajes sin gastar minutos de build.
- **Propuesta común:** que el vigía, al generar la tanda, ejecute en sus clones lo mismo que la fábrica (integrar acumulado + `sellar` + comprobar que hay algo que commitear), o lance un ensayo automático y deje fuera, con motivo, lo que no pase. Es más barato que el run real (sin builds).

---

## Estado y próxima tanda

Comprobado a las ~15:40 UTC del 2026-12-02 con `gh api`, `gh release list` y `git ls-remote`.

| App | Tag de la tanda | Principal | Ramas de la tanda (sha en remoto) | ¿Quedó algo a medias? |
|---|---|---|---|---|
| Tidy Koala | `v1.8.0` existe → `0efcdb6` = punta de `master` («release: v1.8.0 (tanda 2026-12-02)»), Release `Latest` del 08:20 | `master` `0efcdb6`, `__version__ = "1.8.0"` | Las cuatro integradas y **borradas** del remoto (log 08:15:32–08:15:37); en remoto quedan `fix-soltar-iconos-confirma` y `lion/42816503` (la tanda las dejó fuera por no tener marca `Rama:`, pero hoy ya están dentro de `master`) y `spike/desktop-surface-v2` (sin integrar) | No. Manifest `windows-x64` = 1.8.0. Tarjeta S-1424 en Por validar |
| Clever Cat | `v1.9.1` **no existe** | `main` `66bfbfb` (sin tocar; versión 1.9.0) | `feat/tab-copy-path` `2db3aef`, `s1416` `40a54d5` — iguales que en la tanda | No: falló al integrar, antes de cualquier push |
| Neat Bluejay | `v1.7.0` **no existe** | `master` `701c572` (sin tocar; 1.6.0, Cargo 0.1.0) | `arranque-sin-bordes` `6c9412a`, `s1308` `cca9fde`, `s1416` `19e978e`, `settings-aire` `d08dfaf` — iguales | No: la integración y los cambios de versión solo existieron en el clon del runner |
| Clear Parrot | `v1.4.0` **no existe** (solo `v1.4.0-factory-test`) | `master` `494d3c7` (sin tocar; 1.4.0 sellada sin publicar) | `s1279-ui-fit` `f90a878`, `s1416` `8d1fd36`, `settings-aire` `f7ff304` — iguales | No: los 10 commits de integración se quedaron en el clon del runner |

**Ningún fallo dejó un repo a medias** (ni versión subida sin tag, ni tag sin release, ni ramas borradas sin integrar). Lo único publicado es Tidy Koala 1.8.0 Windows, completo.

**Por qué fallarían igual en la próxima tanda.** Las principales y las ramas no se han movido; el detector de ramas del vigía (`ramas_terminadas`), ejecutado hoy sobre los clones, vuelve a dar como listas `feat/tab-copy-path` + `s1416` (Cat), las cuatro de Bluejay y las tres de Parrot; y `proponer_version` volverá a proponer 1.4.0 para Parrot. Sin cambios, el resultado será el mismo.

**Pasos para que salgan en la próxima tanda** (ninguno hecho aquí):
1. **Clever Cat:** integrar `feat/tab-copy-path` y `s1416` en `main` resolviendo `package.json:11` con los dos tests (sección 2), `npm test` en verde y subir `main`. Repo con releases: lo puede hacer `ramas-a-release` con esa resolución, o una sesión con orden expresa.
2. **Neat Bluejay:** `src-tauri/Cargo.toml` a `1.6.0` (y su entrada en `Cargo.lock`) en `master`.
3. **Clear Parrot:** decidir la versión (recomendado 1.4.1, sección 4). Lo limpio es el cambio de `proponer_version` del punto 4.2. Sin tocar scripts, hay un atajo que **no se ha probado**: subir en `master` solo los ficheros de versión a la nueva (`tauri.conf.json`, `package.json`, `package-lock.json`, `Cargo.toml`, `Cargo.lock`) **sin sellar el CHANGELOG**; por `proponer_version` (`tanda_releases.py:90-94`) el vigía la propondría como `codigo` y la fábrica sellaría `[Unreleased]` con ella, que sí deja algo que commitear. **Riesgo:** si el vigía vuelve a traer las 10 líneas `changelog_extra` que repiten lo ya sellado en `[1.4.0]`, `anotar_unreleased` solo las deduplica contra `[Unreleased]` (`tanda.py:197`) y acabarían selladas otra vez en la versión nueva; hay que mirar el plan antes del «sí». Confirmarlo todo con el ensayo del paso 4. La otra salida es resellar 1.4.0 a mano (alternativa 4.1).
4. **Antes del «sí»:** lanzar `tanda.yml` en ensayo (`dry_run` marcado, el valor por defecto) y comprobar en su resumen que las tres llegan a «ensayo, se crearía el tag …». Solo entonces lanzar el real.
5. **De fondo (tarjetas aparte):** integración acumulada en el vigía (2.2), `Cargo.toml` por nombre en `sellar` (3.2), versión ya sellada en vigía y fábrica (4.2, 4.3), ensayo automático tras generar la tanda (Causa común).

## Lo que no se ha podido comprobar

- El `git commit` vacío de Clear Parrot no se repitió en local (el hook de Turbo lo bloquea en un comando compuesto); se cita la salida literal del log del run.
- Por qué la IA del vigía marcó como «sin anotar» diez cambios que ya están en `## [1.4.0]` de Clear Parrot: visto, no investigado.
- No se ha ejecutado `npm test` de Clever Cat con la resolución propuesta (no se ha tocado el repo del producto).
