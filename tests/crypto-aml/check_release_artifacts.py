#!/usr/bin/env python3
"""Validate saved evidence packages and portable archive round trips."""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str((Path(__file__).resolve().parents[2] / 'crypto-aml') / 'scripts'))
from evidence_package import validate_package, unpack_zip


def manifests(root):
    for path in sorted(root.rglob('manifest.json')):
        if json.loads(path.read_text(encoding='utf-8')).get('format') == 'crypto-aml-evidence-bundle-v1':
            yield path.parent


def check(root, round_trip):
    for path in manifests(root):
        validate_package(path)
        if round_trip:
            with tempfile.TemporaryDirectory() as tmp:
                archive = shutil.make_archive(str(Path(tmp) / 'bundle'), 'zip', path)
                extracted = Path(tmp) / 'relocated'
                unpack_zip(archive, extracted)
                validate_package(extracted)
        print('PASS', path)
        yield path
    for path in sorted(root.rglob('*.zip')):
        with tempfile.TemporaryDirectory() as tmp, ZipFile(path) as archive:
            if not any(Path(name).name == 'manifest.json' for name in archive.namelist()):
                continue
            unpack_zip(path, Path(tmp) / 'archive')
            packages = list(manifests(Path(tmp)))
            for package in packages:
                validate_package(package)
                print('PASS', path, package.relative_to(tmp))
                yield path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path)
    parser.add_argument('--round-trip', action='store_true')
    args = parser.parse_args()
    count = len(list(check(args.directory, args.round_trip)))
    if not count:
        parser.exit(1, 'No evidence packages found.\n')
    print('Validated packages:', count)


if __name__ == '__main__':
    main()
