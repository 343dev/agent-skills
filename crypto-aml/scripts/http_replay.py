"""Replay saved HTTP responses. Never fall back to a live request."""
import hashlib
import io
import json
from pathlib import Path
from urllib.error import URLError
from urllib.parse import parse_qsl, urlsplit

from collect import MAX_BYTES, safe_url
from review import valid_time


def request_key(url, method, body_hash):
    parts = urlsplit(safe_url(url))
    return (parts.scheme, parts.netloc, parts.path, tuple(sorted(parse_qsl(parts.query))), method, body_hash)


class SavedResponse(io.BytesIO):
    def __init__(self, body, row):
        super().__init__(body)
        self.acquisition = {key: row[key] for key in ('url', 'retrieved_at', 'sha256', 'bytes')}
        self.acquisition.update(origin='RECORDED_HTTP', recorded_from=row['url'])
        self.status = row['http_status']
        self.headers = {}

    def geturl(self):
        return self.acquisition['url']


class ReplayMiss(URLError):
    replay_status = "not_in_manifest"


class HTTPReplay:
    def __init__(self, manifest):
        self.root = Path(manifest).resolve(strict=True).parent
        records = json.loads(Path(manifest).read_text(encoding='utf-8'))['responses']
        self.records = {}
        for row in records:
            url = urlsplit(row['url'])
            if (url.scheme != 'https' or not url.hostname or url.username or url.fragment or
                    safe_url(row['url']) != row['url'] or not valid_time(row['retrieved_at']) or
                    row['http_status'] != 200 or not 0 <= row['bytes'] <= MAX_BYTES):
                raise ValueError('Invalid replay acquisition metadata.')
            key = request_key(row['url'], row.get('method', 'GET'), row.get('body_sha256'))
            if key in self.records:
                raise ValueError('Duplicate replay request.')
            self.records[key] = row

    def __call__(self, request, timeout=None):
        digest = hashlib.sha256(request.data).hexdigest() if request.data is not None else None
        key = request_key(request.full_url, request.get_method(), digest)
        row = self.records.get(key)
        if row is None:
            raise ReplayMiss('No saved response for this request.')
        from evidence_package import validate_artifact
        path = validate_artifact(self.root, row['artifact'], row['sha256'])
        with path.open('rb') as stream:
            body = stream.read(MAX_BYTES + 1)
        if len(body) != row['bytes'] or hashlib.sha256(body).hexdigest() != row['sha256']:
            raise ValueError('Saved response bytes do not match the replay manifest.')
        return SavedResponse(body, row)

    def protocol_action_pages(self, endpoint):
        parts = urlsplit(endpoint + '/v2/actions')
        return [row['url'] for key, row in self.records.items()
                if key[:3] == (parts.scheme, parts.netloc, parts.path) and key[4] == 'GET'
                and not {'address', 'txid'} & {name for name, value in key[3]}]
