#!/usr/bin/env python3
"""tanda.py — lleva a cabo la tanda que Javier aprueba (S-1069, R8). Lo usa .github/workflows/tanda.yml.

La tanda la prepara el Vigía Releases del central (R7) en docs/distribucion/tandas/<fecha>.json.
Al pulsar «Sí, publica la tanda» en Telegram, Javier abre este workflow en GitHub y lo lanza: ese
clic es el «sí». Este script:

  plan     lee la tanda del central (la de la fecha pedida o la última), comprueba que sigue en
           «propuesta» y no ha caducado (24 h), y por cada app decide qué falta: crear el tag
           (subir la versión y sellar el CHANGELOG), construir Windows y/o Linux (lo que la
           Release aún no tenga) o nada si ya está publicada en el manifest.
  sellar   en una copia del repo de la app: sube la versión en los ficheros de su stack y sella
           el [Unreleased] del CHANGELOG como «## [X.Y.Z] — fecha». El commit, el tag y el push los
           hace el workflow (y solo de verdad, no en el ensayo).
  integrar (R11) en el clon, antes de sellar: fusiona en la principal las ramas «Rama: terminada»
           que el vigía metió en la tanda (por su sha). Un conflicto solo en CHANGELOG/CONTEXT se
           une; otro deja la app fuera. Imprime las ramas integradas (el workflow las borra
           después del push si nadie las movió).
  notas    escribe el release-notes.json de una app (lo que publish.py lee de la Release).
  notas-seco  las notas de todas las apps del plan en un JSON {slug: {...}} para publish.yml en seco.
  auto     (R12) decide si toca publicar sola la última tanda: pasadas las horas de espera
           (`publica_a`, 3 h tras el aviso), sin veto, sin otra tanda en marcha y con ensayo completo.
           Imprime «LANZAR AAAA-MM-DD» o «NO <motivo>»; lo lanza auto.yml cada 30 minutos.
  vetar    (R12) pone la tanda en «vetada» en el central: ya no se publica ni sola ni a mano.

Uso:
  python scripts/tanda.py plan [--fecha AAAA-MM-DD] --out DIR
  python scripts/tanda.py integrar --dir DIR --plan FICHERO --app SLUG
  python scripts/tanda.py sellar --dir DIR --version X.Y.Z --stack tauri|pyside [--fecha AAAA-MM-DD]
  python scripts/tanda.py notas --plan FICHERO --app SLUG --out FICHERO
  python scripts/tanda.py notas-seco --plan FICHERO
  python scripts/tanda.py auto [--fecha AAAA-MM-DD]
  python scripts/tanda.py vetar [--fecha AAAA-MM-DD]
"""
import argparse
import base64
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

CENTRAL = 'javierferraz/2606-thestromboliproject'
TANDAS = 'docs/distribucion/tandas'
FABRICA = 'javierferraz/tsp-release-factory'


class Fallo(Exception):
    """La tanda no se puede llevar a cabo; el mensaje sale en el resumen."""


# ----------------------------- GitHub -----------------------------------------

def gh(*args, check=True):
    r = subprocess.run(['gh', *args], capture_output=True, text=True, encoding='utf-8')
    if check and r.returncode != 0:
        raise Fallo(f'gh {" ".join(args[:3])}…: {(r.stderr or r.stdout).strip()[:300]}')
    return r


def leer_central(path):
    return gh('api', '-H', 'Accept: application/vnd.github.raw', f'repos/{CENTRAL}/contents/{path}').stdout


def ultima_tanda():
    r = gh('api', f'repos/{CENTRAL}/contents/{TANDAS}', '--jq', '.[].name', check=False)
    nombres = sorted(n for n in r.stdout.split() if re.fullmatch(r'\d{4}-\d{2}-\d{2}\.json', n))
    if r.returncode != 0 or not nombres:
        raise Fallo(f'no hay ninguna tanda en {TANDAS} del central')
    return nombres[-1][:-5]


def release(repo, tag):
    """(existe el tag, nombres de los ficheros de la Release)."""
    tag_ok = gh('api', f'repos/{repo}/git/ref/tags/{tag}', check=False).returncode == 0
    r = gh('release', 'view', tag, '-R', repo, '--json', 'assets', '--jq', '.assets[].name', check=False)
    return tag_ok, (set(r.stdout.split()) if r.returncode == 0 else set())


# ----------------------------- plan -------------------------------------------

def validar(tanda, ahora):
    if tanda.get('estado') != 'propuesta':
        raise Fallo(f'la tanda del {tanda.get("fecha")} está en «{tanda.get("estado")}», no en «propuesta»')
    if not tanda.get('apps'):
        raise Fallo(f'la tanda del {tanda.get("fecha")} no tiene apps listas')
    caduca = datetime.datetime.fromisoformat(tanda['caduca'])
    if ahora > caduca:
        raise Fallo(f'la tanda del {tanda["fecha"]} caducó el {caduca:%Y-%m-%d %H:%M} UTC: '
                    'sin «sí» en 24 h no sale; espera a la siguiente')


def decidir_auto(tanda, ahora, ejecuciones):
    """R12: (fecha a lanzar | None, motivo). `ejecuciones` = [{name, status}] de las últimas de tanda.yml.

    Se publica sola cuando pasó `publica_a` (la hora del aviso + 3 h) y nadie la vetó. No se fía de
    sí misma sin ensayo completo (`auto` falso) ni si ya hay una tanda en marcha o ya se lanzó esta.
    """
    fecha = tanda.get('fecha')
    if tanda.get('estado') != 'propuesta':
        return None, f'la tanda del {fecha} está en «{tanda.get("estado")}», no en «propuesta»'
    if not tanda.get('apps'):
        return None, f'la tanda del {fecha} no tiene apps listas'
    if not tanda.get('publica_a'):
        return None, f'la tanda del {fecha} es anterior a R12 (sin hora de publicación): solo con el «sí»'
    if not tanda.get('auto'):
        return None, f'la tanda del {fecha} no se publica sola (falta ensayo): solo con el «sí»'
    publica = datetime.datetime.fromisoformat(tanda['publica_a'])
    if ahora < publica:
        return None, f'aún no: la tanda del {fecha} sale a las {publica:%H:%M} UTC'
    if ahora > datetime.datetime.fromisoformat(tanda['caduca']):
        return None, f'la tanda del {fecha} caducó sin publicarse'
    for e in ejecuciones:
        if e.get('status') in ('queued', 'in_progress', 'waiting', 'pending', 'requested'):
            return None, f'ya hay una tanda en marcha ({e.get("name")})'
        if str(e.get('name', '')).startswith(f'Tanda {fecha} (REAL)'):
            return None, f'la tanda del {fecha} ya se lanzó una vez; si falló, se relanza a mano'
    return fecha, f'pasaron las {publica:%H:%M} UTC sin veto'


def vetada(tanda, ahora):
    """R12: la misma tanda con estado «vetada». Solo se veta una propuesta."""
    if tanda.get('estado') != 'propuesta':
        raise Fallo(f'la tanda del {tanda.get("fecha")} está en «{tanda.get("estado")}»: ya no se puede vetar')
    return {**tanda, 'estado': 'vetada', 'vetada': ahora.isoformat(timespec='seconds')}


def escribir_central(path, texto, mensaje, intentos=3):
    """Sube un fichero del central por la API de contenidos (con su sha; reintenta si alguien se adelanta)."""
    for i in range(intentos):
        sha = gh('api', f'repos/{CENTRAL}/contents/{path}', '--jq', '.sha').stdout.strip()
        r = gh('api', '-X', 'PUT', f'repos/{CENTRAL}/contents/{path}', '-f', f'message={mensaje}',
               '-f', f'sha={sha}', '-f', 'content=' + base64.b64encode(texto.encode('utf-8')).decode(),
               check=i == intentos - 1)
        if r.returncode == 0:
            return


def publicada(manifest, slug, plataforma='windows-x64'):
    t = next((t for t in manifest.get('tools', []) if t.get('tool') == slug), None) or {}
    if plataforma != 'windows-x64':
        return (t.get('platforms', {}).get(plataforma) or {}).get('version')
    return (t.get('platforms', {}).get('windows-x64') or {}).get('version') or t.get('version')


def plan_app(app, manifest, tag_existe, assets):
    slug, ver = app['app'], app['version']
    p = {k: app[k] for k in ('app', 'repo', 'version', 'platforms', 'stack', 'notas')}
    p['tag'] = f'v{ver}'
    solo_linux = app['platforms'] == ['linux']       # S-658: Linux atrasada; Windows ya publicada y con tag
    if publicada(manifest, slug, 'linux-x64' if solo_linux else 'windows-x64') == ver:
        p.update(accion='nada', motivo=f'la {ver} ya está publicada en el manifest')
        return p
    p['crear_tag'] = not tag_existe
    if app.get('ramas') and p['crear_tag']:          # R11: con el tag ya hecho, ya no se integra nada
        p['ramas'] = [{'rama': r['rama'], 'sha': r['sha']} for r in app['ramas']]
    if app.get('changelog_extra') and p['crear_tag']:  # S-1307: lo que el vigía redactó para el CHANGELOG
        p['changelog_extra'] = app['changelog_extra']
    if app.get('despedida_arreglos') and p['crear_tag']:   # S-1592: entradas que rompen la despedida
        p['despedida_arreglos'] = app['despedida_arreglos']
    p['build_windows'] = 'windows' in app['platforms'] and f'{slug}-v{ver}-windows-x64-setup.exe' not in assets
    p['build_linux'] = 'linux' in app['platforms'] and f'{slug}-v{ver}-linux-x64.AppImage' not in assets
    p['accion'] = 'publicar'
    return p


def plan(tanda, manifest, consultar_release, ahora):
    validar(tanda, ahora)
    return {'fecha': tanda['fecha'], 'caduca': tanda['caduca'],
            'apps': [plan_app(a, manifest, *consultar_release(a['repo'], f'v{a["version"]}'))
                     for a in tanda['apps']]}


# ----------------------------- sellar -----------------------------------------

def _sub_una(path, patron, nuevo, cuantas=1):
    texto = path.read_bytes().decode('utf-8')
    hecho, n = re.subn(patron, nuevo, texto, count=cuantas, flags=re.M)
    if n != cuantas:
        raise Fallo(f'{path.name}: esperaba {cuantas} versión(es) que cambiar y hay {n}')
    path.write_bytes(hecho.encode('utf-8'))


def version_actual(d, stack):
    if stack == 'tauri':
        return json.loads((d / 'src-tauri/tauri.conf.json').read_text(encoding='utf-8'))['version']
    for f in ('utils/version.py', 'version.py', 'main.py'):
        m = (d / f).is_file() and re.search(r'^__version__\s*=\s*"([^"]+)"', (d / f).read_text(encoding='utf-8'), re.M)
        if m:
            return m.group(1)
    raise Fallo('no hay __version__ = "X.Y.Z" en utils/version.py, version.py ni main.py')


def subir_version(d, stack, nueva):
    """Cambia la versión en los ficheros del stack. Devuelve los que tocó."""
    vieja = version_actual(d, stack)
    if vieja == nueva:
        return []
    v = re.escape(vieja)
    tocados = []
    if stack == 'tauri':
        _sub_una(d / 'src-tauri/tauri.conf.json', rf'^(\s*"version":\s*"){v}"', rf'\g<1>{nueva}"')
        _sub_una(d / 'package.json', rf'^(\s*"version":\s*"){v}"', rf'\g<1>{nueva}"')
        tocados += ['src-tauri/tauri.conf.json', 'package.json']
        lock = d / 'package-lock.json'
        if lock.is_file():                                  # la raíz y packages[""]
            # S-1327: la versión del lock se queda atrás si una release a mano no corre `npm install`
            # (Clever Cat 1.4.8 con la app en 1.8.6): se reconoce por el nombre, no por la versión vieja.
            nombre = json.loads((d / 'package.json').read_text(encoding='utf-8'))['name']
            _sub_una(lock, rf'^(\s*"name":\s*"{re.escape(nombre)}",\r?\n\s*"version":\s*")[^"]*"',
                     rf'\g<1>{nueva}"', cuantas=2)
            tocados.append('package-lock.json')
        # S-1452: igual que el lock de npm, la versión del crate se queda atrás si nadie la sube a mano
        # (Neat Bluejay con Cargo en 0.1.0 y la app en 1.6.0): se busca la de [package], sea cual sea.
        cargo = d / 'src-tauri/Cargo.toml'
        crate = re.search(r'^name\s*=\s*"([^"]+)"', cargo.read_text(encoding='utf-8'), re.M).group(1)
        _sub_una(cargo, r'^(\[package\][^\r\n]*(?:\r?\n(?!\[)[^\r\n]*)*?\r?\nversion\s*=\s*")[^"]*"',
                 rf'\g<1>{nueva}"')
        tocados.append('src-tauri/Cargo.toml')
        clock = d / 'src-tauri/Cargo.lock'
        if clock.is_file():
            _sub_una(clock, rf'^(name = "{re.escape(crate)}"\r?\nversion = ")[^"]*"', rf'\g<1>{nueva}"')
            tocados.append('src-tauri/Cargo.lock')
    else:
        vf = next(f for f in ('utils/version.py', 'version.py', 'main.py')
                  if (d / f).is_file() and re.search(r'^__version__\s*=', (d / f).read_text(encoding='utf-8'), re.M))
        _sub_una(d / vf, rf'^(__version__\s*=\s*"){v}"', rf'\g<1>{nueva}"')
        tocados.append(vf)
        isses = sorted(list(d.glob('packaging/windows/*.iss')) + list(d.glob('packaging/*.iss')))
        if len(isses) != 1:
            raise Fallo(f'esperaba 1 .iss en packaging/ y hay {len(isses)}')
        texto = isses[0].read_text(encoding='utf-8')
        if re.search(r'^#define\s+AppVersion\s+"', texto, re.M):
            _sub_una(isses[0], rf'^(#define\s+AppVersion\s+"){v}"', rf'\g<1>{nueva}"')
        else:
            _sub_una(isses[0], rf'^(AppVersion=){v}(\s*)$', rf'\g<1>{nueva}\g<2>')
        tocados.append(isses[0].relative_to(d).as_posix())
    return tocados


SECCIONES = ('Added', 'Changed', 'Fixed', 'Removed', 'Deprecated', 'Security')


def anotar_unreleased(texto, extra, nl):
    """S-1307: mete en «## [Unreleased]» las líneas que el vigía redactó para los cambios visibles
    sin anotar, cada una al final de su «### Sección» (la crea si falta). Las que ya están, no."""
    for e in extra:
        seccion, linea = e.get('seccion'), ' '.join(str(e.get('linea', '')).split())
        if seccion not in SECCIONES or not linea.startswith('- '):
            raise Fallo(f'línea de CHANGELOG no válida: {e!r}')
        m = re.search(r'^## \[Unreleased\][^\r\n]*', texto, re.M)
        sig = re.compile(r'^## ', re.M).search(texto, m.end())
        fin = sig.start() if sig else len(texto)
        cuerpo = texto[m.end():fin]
        if linea in cuerpo:
            continue
        sec = re.search(rf'^### {seccion}\b[^\r\n]*', cuerpo, re.M)
        if sec:
            otra = re.compile(r'^### ', re.M).search(cuerpo, sec.end())
            corte = otra.start() if otra else len(cuerpo)
            parte = cuerpo[sec.end():corte]
            sin = parte.rstrip()
            cuerpo = cuerpo[:sec.end()] + sin + nl + linea + parte[len(sin):] + cuerpo[corte:]
        else:
            cuerpo = cuerpo.rstrip() + nl + nl + f'### {seccion}' + nl + linea + (nl + nl if sig else nl)
        texto = texto[:m.end()] + cuerpo + texto[fin:]
    return texto


def quitar_ya_selladas(texto, nl):
    """S-1452: una rama de antes de un resellado (Clear Parrot settings-aire, con la 1.4.0 resellada
    el 22-11) aún lleva en Unreleased líneas que ya están en una versión sellada, y la unión de notas
    de `integrar` las repite. Se quitan de Unreleased, y con ellas los «### Sección» que quedan vacíos."""
    m = re.search(r'^## \[Unreleased\][^\r\n]*', texto, re.M)
    sig = m and re.compile(r'^## ', re.M).search(texto, m.end())
    if not sig:
        return texto
    selladas = {l.strip() for l in texto[sig.start():].splitlines() if l.strip().startswith('- ')}
    lineas = [l for l in texto[m.end():sig.start()].split(nl) if l.strip() not in selladas]
    out = []
    for i, l in enumerate(lineas):
        if l.startswith('### '):
            resto = next((x for x in lineas[i + 1:] if x.strip()), '')
            if not resto or resto.startswith('### '):
                continue
        out.append(l)
    cuerpo = re.sub(f'(?:{re.escape(nl)}){{3,}}', nl * 2, nl.join(out))
    return texto[:m.end()] + cuerpo + texto[sig.start():]


def arreglar_despedida(d, arreglos):
    """S-1592: quita de la despedida las entradas que la rompen (app que no existe, sin logo o sin
    emoji) y pone el «free» del catálogo. Cada app hermana es una línea con su «file». Devuelve
    los ficheros tocados; si una entrada ya no está, no hace nada con ella."""
    tocados = []
    for rel in sorted({a['fichero'] for a in arreglos}):
        f = (d / rel).resolve()
        if not f.is_relative_to(d.resolve()) or f.name not in ('farewell.ts', 'farewell_card.py') or not f.is_file():
            raise Fallo(f'fichero de despedida no válido: {rel!r}')
        texto = f.read_bytes().decode('utf-8')
        lineas = texto.splitlines(keepends=True)
        for a in (x for x in arreglos if x['fichero'] == rel):
            if not re.fullmatch(r'[a-z0-9-]+', str(a.get('app', ''))):
                raise Fallo(f'app no válida en la despedida: {a!r}')
            es = re.compile(r'["\']?file["\']?\s*:\s*["\']' + re.escape(a['app']) + r'["\'].*["\']?name["\']?\s*:')
            if a['accion'] == 'quitar':
                lineas = [l for l in lineas if not es.search(l)]
            elif a['accion'] == 'free':
                valor = bool(a['free'])
                lineas = [re.sub(r'(["\']?free["\']?\s*:\s*)(true|false|True|False)',
                                 lambda m: m.group(1) + (str(valor) if m.group(2)[0].isupper() else str(valor).lower()), l)
                          if es.search(l) else l for l in lineas]
            else:
                raise Fallo(f'arreglo de despedida desconocido: {a!r}')
        nuevo = ''.join(lineas)
        if nuevo != texto:
            f.write_bytes(nuevo.encode('utf-8'))
            tocados.append(rel)
    return tocados


def sellar_changelog(d, version, fecha, extra=()):
    """«## [Unreleased]» → «## [Unreleased]» vacío + «## [X.Y.Z] — fecha». False si ya estaba.
    Con `extra` (S-1307), antes de sellar añade a Unreleased las líneas que faltaban."""
    cl = d / 'CHANGELOG.md'
    texto = cl.read_bytes().decode('utf-8')
    nl = '\r\n' if '\r\n' in texto else '\n'
    m = re.search(r'^## \[Unreleased\][^\r\n]*', texto, re.M)
    if re.search(rf'^## \[{re.escape(version)}\]', texto, re.M):
        # S-1452: ya sellada a mano y sin publicar (Clear Parrot 1.4.0). Vale tal cual si no llega
        # nada nuevo; si llega, el tag dejaría fuera esas líneas: otra versión.
        sig = m and re.compile(r'^## ', re.M).search(texto, m.end())
        cuerpo = texto[m.end():sig.start() if sig else len(texto)] if m else ''
        if extra or re.search(r'^\s*[-*] ', cuerpo, re.M):
            raise Fallo(f'la [{version}] ya está sellada en el CHANGELOG y hay cambios nuevos sin sellar: '
                        'la tanda tiene que proponer otra versión')
        return False
    if not m:
        raise Fallo('CHANGELOG.md no tiene sección «## [Unreleased]»')
    if extra:
        texto = anotar_unreleased(texto, extra, nl)
    texto = quitar_ya_selladas(texto, nl)
    m = re.search(r'^## \[Unreleased\][^\r\n]*', texto, re.M)
    nuevo = texto[:m.end()] + f'{nl}{nl}## [{version}] — {fecha}' + texto[m.end():]
    cl.write_bytes(nuevo.encode('utf-8'))
    return True


# ----------------------------- integrar (R11) ---------------------------------
# Las ramas marcadas «Rama: terminada» que el vigía metió en la tanda se fusionan en la principal
# del clon antes de sellar. Un conflicto solo en las notas (cada rama añade su línea en el mismo
# sitio) se resuelve uniendo las dos versiones; cualquier otro deja la app fuera, sin tocar nada.

NOTAS = {'CHANGELOG.md', 'CONTEXT.md'}
RAMA_OK = re.compile(r'[A-Za-z0-9._/-]+')


def _git(d, *args, check=True, **kw):
    r = subprocess.run(['git', *args], cwd=d, capture_output=True, text=True, encoding='utf-8', **kw)
    if check and r.returncode != 0:
        raise Fallo(f'git {" ".join(args[:2])}: {(r.stderr or r.stdout).strip()[:300]}')
    return r


def _unir_notas(d, f):
    """Conflicto en una nota: las líneas de la principal y después las de la rama, sin perder ninguna."""
    partes = {}
    for n, nombre in ((1, 'base'), (2, 'nuestra'), (3, 'suya')):
        r = _git(d, 'show', f':{n}:{f}', check=False)
        partes[nombre] = r.stdout if r.returncode == 0 else ''
    tmp = Path(d) / '.git' / 'r11-union'
    tmp.mkdir(exist_ok=True)
    for nombre, texto in partes.items():
        (tmp / nombre).write_bytes(texto.encode('utf-8'))
    r = _git(d, 'merge-file', '-p', '--union', str(tmp / 'nuestra'), str(tmp / 'base'), str(tmp / 'suya'), check=False)
    if r.returncode < 0:
        raise Fallo(f'no pude unir {f}')
    (Path(d) / f).write_bytes(r.stdout.encode('utf-8'))
    _git(d, 'add', '--', f)


def integrar(d, ramas, etiqueta):
    """Fusiona cada rama (por su sha de la tanda: si alguien la movió después, entra lo revisado) en
    la rama actual del clon. Devuelve las ramas integradas. Fallo si alguna choca en código."""
    hechas = []
    for r in ramas:
        rama, sha = r['rama'], r['sha']
        if not RAMA_OK.fullmatch(rama) or not re.fullmatch(r'[0-9a-f]{40}', sha):
            raise Fallo(f'rama no válida en la tanda: {rama!r}')
        if _git(d, 'cat-file', '-e', f'{sha}^{{commit}}', check=False).returncode:
            raise Fallo(f'la rama {rama} ya no tiene el commit {sha[:9]} de la tanda')
        if _git(d, 'merge-base', '--is-ancestor', sha, 'HEAD', check=False).returncode == 0:
            continue                                            # ya estaba dentro
        m = _git(d, 'merge', '--no-ff', '--no-edit', '-m', f'Integra {rama} ({etiqueta})', sha, check=False)
        if m.returncode:
            choques = _git(d, 'diff', '--name-only', '--diff-filter=U').stdout.split()
            if not choques or any(Path(f).name not in NOTAS for f in choques):
                _git(d, 'merge', '--abort', check=False)
                raise Fallo(f'la rama {rama} choca con la principal en {", ".join(choques[:3]) or "?"}')
            for f in choques:
                _unir_notas(d, f)
            _git(d, 'commit', '--no-edit', '-q')
        hechas.append(rama)
    return hechas


# ----------------------------- notas ------------------------------------------

def notas_de(p):
    return {plat: p['notas'][plat] for plat in p['platforms']}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest='orden', required=True)
    a = sub.add_parser('plan')
    a.add_argument('--fecha', default='')
    a.add_argument('--out', type=Path, required=True)
    s = sub.add_parser('sellar')
    s.add_argument('--dir', type=Path, required=True)
    s.add_argument('--version', required=True)
    s.add_argument('--stack', choices=('tauri', 'pyside'), required=True)
    s.add_argument('--fecha', default=datetime.date.today().isoformat())
    s.add_argument('--plan', type=Path, help='S-1307: de aquí salen las líneas que el vigía redactó')
    s.add_argument('--app', default='')
    n = sub.add_parser('notas')
    n.add_argument('--plan', type=Path, required=True)
    n.add_argument('--app', required=True)
    n.add_argument('--out', type=Path, required=True)
    ns = sub.add_parser('notas-seco')
    ns.add_argument('--plan', type=Path, required=True)
    ig = sub.add_parser('integrar')
    ig.add_argument('--dir', type=Path, required=True)
    ig.add_argument('--plan', type=Path, required=True)
    ig.add_argument('--app', required=True)
    for nombre in ('auto', 'vetar'):
        sub.add_parser(nombre).add_argument('--fecha', default='')
    args = ap.parse_args(argv)
    try:
        if args.orden == 'plan':
            fecha = args.fecha or ultima_tanda()
            tanda = json.loads(leer_central(f'{TANDAS}/{fecha}.json'))
            manifest = json.loads(leer_central('updates/manifest.json'))
            p = plan(tanda, manifest, release, datetime.datetime.now(datetime.timezone.utc))
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out / 'plan.json').write_text(json.dumps(p, ensure_ascii=False, indent=2), encoding='utf-8')
            for x in p['apps']:
                que = x.get('motivo') or ', '.join(k for k in ('crear_tag', 'build_windows', 'build_linux') if x.get(k)) or 'solo publicar'
                if x.get('ramas'):
                    que += ', integra ' + ' '.join(r['rama'] for r in x['ramas'])
                if x.get('changelog_extra'):
                    que += f', añade {len(x["changelog_extra"])} línea(s) al CHANGELOG'
                if x.get('despedida_arreglos'):
                    que += ', arregla la despedida: ' + ' '.join(a['app'] for a in x['despedida_arreglos'])
                print(f'{x["app"]} {x["version"]}: {que}')
        elif args.orden == 'sellar':
            extra, despedida = [], []
            if args.plan:
                pl = json.loads(args.plan.read_text(encoding='utf-8'))
                ap_ = next((x for x in pl['apps'] if x['app'] == args.app), {})
                extra, despedida = ap_.get('changelog_extra') or [], ap_.get('despedida_arreglos') or []
            tocados = subir_version(args.dir, args.stack, args.version)
            tocados += arreglar_despedida(args.dir, despedida)
            if sellar_changelog(args.dir, args.version, args.fecha, extra):
                tocados.append('CHANGELOG.md')
            print(' '.join(tocados))
        elif args.orden == 'auto':
            fecha = args.fecha or ultima_tanda()
            tanda = json.loads(leer_central(f'{TANDAS}/{fecha}.json'))
            r = gh('run', 'list', '-w', 'tanda.yml', '-R', FABRICA, '--limit', '30', '--json', 'name,status')
            lanzar, motivo = decidir_auto(tanda, datetime.datetime.now(datetime.timezone.utc), json.loads(r.stdout or '[]'))
            print(f'LANZAR {lanzar}' if lanzar else f'NO {motivo}')
            if lanzar:
                print(motivo, file=sys.stderr)
        elif args.orden == 'vetar':
            fecha = args.fecha or ultima_tanda()
            ruta = f'{TANDAS}/{fecha}.json'
            nueva = vetada(json.loads(leer_central(ruta)), datetime.datetime.now(datetime.timezone.utc))
            escribir_central(ruta, json.dumps(nueva, ensure_ascii=False, indent=2) + '\n',
                             f'releases: tanda {fecha} vetada [sin tarjeta]')
            print(f'tanda {fecha} vetada: no se publica')
        elif args.orden == 'integrar':
            pl = json.loads(args.plan.read_text(encoding='utf-8'))
            p = next(x for x in pl['apps'] if x['app'] == args.app)
            print(' '.join(integrar(args.dir, p.get('ramas') or [], f'tanda {pl["fecha"]}')))
        elif args.orden == 'notas':
            p = next(x for x in json.loads(args.plan.read_text(encoding='utf-8'))['apps'] if x['app'] == args.app)
            args.out.write_text(json.dumps(notas_de(p), ensure_ascii=False) + '\n', encoding='utf-8')
        else:
            apps = json.loads(args.plan.read_text(encoding='utf-8'))['apps']
            print(json.dumps({x['app']: notas_de(x) for x in apps if x['accion'] == 'publicar'}, ensure_ascii=False))
    except Fallo as e:
        print(f'::error::{e}')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
