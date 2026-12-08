"""Restore the published H1-H3 inputs without changing their Git commits."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

ROOT = Path(__file__).resolve().parents[2]

def main():
    archive = ROOT / 'e13e14/inputs/e13-upstream-student.zip'
    provenance = json.loads((archive.parent / '来源.json').read_text())
    if hashlib.sha256(archive.read_bytes()).hexdigest() != provenance['sha256']:
        raise ValueError('H1-H3 source archive hash mismatch')
    destination = ROOT / 'data/e13-upstream-student-20261208'
    request_dir = ROOT / 'data/e13-h-20261208'
    if destination.exists() or request_dir.exists():
        raise FileExistsError('Preserve existing inputs; use a fresh checkout for preparation')
    with zipfile.ZipFile(archive) as package:
        for item in package.infolist():
            path = PurePosixPath(item.filename)
            if (path.is_absolute() or '..' in path.parts or not path.parts
                    or path.parts[0] != 'e13-upstream-student'
                    or (item.external_attr >> 16) & 0o170000 == 0o120000):
                raise ValueError('Unsafe archive entry')
        destination.mkdir(parents=True)
        for item in package.infolist():
            path = destination.joinpath(*PurePosixPath(item.filename).parts[1:])
            if item.is_dir():
                path.mkdir(parents=True, exist_ok=True)
            else:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(package.read(item))
                path.chmod(0o755 if (item.external_attr >> 16) & 0o111 else 0o644)
    request_dir.mkdir()
    for source in sorted((ROOT / 'e13e14/requests').glob('request-H*.json')):
        (request_dir / source.name).write_bytes(source.read_bytes())
    print('H1-H3 inputs restored:', destination)

if __name__ == '__main__':
    main()
