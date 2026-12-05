"""Import the exact reviewed cloud release, only into the bootstrap repository."""
import hashlib
import json
import subprocess
import zipfile
from pathlib import Path, PurePosixPath

ARCHIVE = 'NexusAgent_X_v2.1_cloud_publish.zip'
SHA256 = '5291c6e9d1255b2dfdb9f952702f5deafe305497e08c51ac6d608915016091e4'
PREFIX = 'NexusAgent_X_v2.1/'
WORKFLOW = '.github/workflows/ci.yml'
ALLOWED = {'README.md', '.devcontainer/devcontainer.json', WORKFLOW,
           '.github/workflows/import-release.yml', 'tools/import_release.py', ARCHIVE}


def main():
    tracked = set(subprocess.check_output(['git', 'ls-files', '-z']).decode().split('\0')) - {''}
    if not tracked <= ALLOWED:
        raise SystemExit('Refusing to overwrite an existing source tree')
    archive = Path(ARCHIVE)
    if not archive.is_file() or archive.stat().st_size > 1_000_000:
        raise SystemExit('Expected the original release ZIP')
    if hashlib.sha256(archive.read_bytes()).hexdigest() != SHA256:
        raise SystemExit('Release ZIP checksum mismatch')
    with zipfile.ZipFile(archive) as z:
        data = {}
        for info in z.infolist():
            name = info.filename
            if not name.startswith(PREFIX) or info.is_dir():
                raise SystemExit('Unexpected archive entry')
            rel = name[len(PREFIX):]
            p = PurePosixPath(rel)
            if not rel or p.is_absolute() or p.as_posix() != rel or any(s in ('.', '..', '.git') for s in p.parts) or '\\' in rel or rel in data:
                raise SystemExit('Invalid archive path')
            if rel.startswith('.github/') and rel != WORKFLOW:
                raise SystemExit('Unexpected workflow file')
            data[rel] = z.read(info)
    manifest = json.loads(data['source-manifest.json'])['files']
    expected = {row['path']: row['sha256'] for row in manifest}
    if len(data) != 97 or len(expected) != 96 or set(expected) != set(data) - {'source-manifest.json'}:
        raise SystemExit('Incomplete or inconsistent release manifest')
    for name, digest in expected.items():
        if hashlib.sha256(data[name]).hexdigest() != digest:
            raise SystemExit(f'File checksum mismatch: {name}')
    if Path(WORKFLOW).read_bytes() != data[WORKFLOW]:
        raise SystemExit('Existing CI differs from release; manual review required')
    for name, payload in data.items():
        if name == WORKFLOW:
            continue
        p = Path(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(payload)
    # Do not stage untracked files from test execution or the original ZIP.
    subprocess.run(['git', 'add', '-f', '--', *sorted(data)], check=True)
    subprocess.run(['git', 'rm', '--', ARCHIVE], check=True)
    for name, payload in data.items():
        actual = subprocess.check_output(['git', 'show', ':' + name])
        if actual != payload:
            raise SystemExit(f'Staged file mismatch: {name}')
    print(f'Validated and staged {len(data)} release files.')


if __name__ == '__main__':
    main()
