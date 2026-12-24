"""La firma del actualizador de Tauri lleva la version dentro (S-1673).

Una app con requireSignedVersion rechaza una firma sin "version:X.Y.Z" en el comentario de
confianza: a Fearless Tiger 1.3.1 y 1.3.2 les paso. Se ejecuta la MISMA linea `signer sign` del
workflow, con la CLI fijada en signing/tauri-cli y una clave de usar y tirar.
"""
import base64
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FACTORY = Path(__file__).resolve().parent.parent
WORKFLOW = (FACTORY / '.github/workflows/build-tauri-windows.yml').read_text(encoding='utf-8')


def linea(patron):
    found = [x.strip() for x in WORKFLOW.splitlines() if re.search(patron, x) and not x.strip().startswith('#')]
    assert len(found) == 1, found
    return found[0]


def verificar(setup, pubkey, *extra):
    p = subprocess.run([sys.executable, '-I', str(FACTORY / 'scripts/verify_minisign.py'), str(setup),
                        f'{setup}.sig', pubkey, *extra], capture_output=True, text=True)
    return p.returncode, p.stdout


def test_el_workflow_firma_y_comprueba_la_version():
    assert '--app-version $env:VERSION' in linea(r'signer sign --')
    assert '$env:SIGNER_CLI' in linea(r'signer sign --')
    assert linea(r'verify_minisign\.py').endswith('--version $env:VERSION')


@pytest.fixture(scope='module')
def firma(tmp_path_factory):
    npm, node, ps = shutil.which('npm'), shutil.which('node'), shutil.which('pwsh') or shutil.which('powershell')
    if not (npm and node and ps):
        pytest.skip('hace falta npm, node y PowerShell')
    d = tmp_path_factory.mktemp('firma')
    for n in ('package.json', 'package-lock.json'):
        shutil.copy(FACTORY / 'signing/tauri-cli' / n, d / n)
    p = subprocess.run([npm, 'ci', '--ignore-scripts', '--no-audit', '--no-fund'], cwd=d, capture_output=True, text=True)
    if p.returncode:
        pytest.skip(f'npm ci no pudo bajar la CLI de Tauri: {p.stderr[-300:]}')
    cli = d / 'node_modules/@tauri-apps/cli/tauri.js'
    key, setup = d / 'k.key', d / 'app setup.exe'
    subprocess.run([node, str(cli), 'signer', 'generate', '--ci', '-p', '', '-w', str(key)], check=True, capture_output=True)
    setup.write_bytes(b'instalador')

    def firmar(comando):
        Path(f'{setup}.sig').unlink(missing_ok=True)
        if Path(ps).stem.lower() == 'powershell':   # la 5.1 se come los argumentos vacios
            comando = comando.replace("''", "'\"\"'")
        ps1 = d / 'firmar.ps1'
        ps1.write_text(f"$env:SIGNER_CLI = '{cli}'\n$env:VERSION = '1.2.3'\n$key = '{key}'\n$setup = '{setup}'\n"
                       f'{comando}\nexit $LASTEXITCODE\n', encoding='utf-8')
        p = subprocess.run([ps, '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ps1)], capture_output=True, text=True)
        assert p.returncode == 0, p.stdout + p.stderr
        return setup, Path(f'{key}.pub').read_text().strip()
    return firmar


def test_la_linea_del_workflow_deja_la_version_en_la_firma(firma):
    setup, pub = firma(linea(r'signer sign --'))
    trusted = base64.b64decode(Path(f'{setup}.sig').read_text()).decode().splitlines()[2]
    assert 'version:1.2.3' in trusted.split('\t')
    assert verificar(setup, pub, '--version', '1.2.3')[0] == 0
    assert verificar(setup, pub)[0] == 0
    # otra version no vale ni aunque la version sea opcional
    assert verificar(setup, pub, '--version', '1.2.4')[0] == 1
    assert verificar(setup, pub, '--version', '1.2.4', '--opcional')[0] == 1


def test_sin_version_en_la_firma_solo_pasa_si_es_opcional(firma):
    setup, pub = firma(linea(r'signer sign --').replace('--app-version $env:VERSION ', ''))
    code, out = verificar(setup, pub, '--version', '1.2.3')
    assert code == 1 and 'no lleva la version' in out
    assert verificar(setup, pub, '--version', '1.2.3', '--opcional')[0] == 0
