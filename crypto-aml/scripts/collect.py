#!/usr/bin/env python3
"""Collect read-only BTC evidence or match identifiers in standard OFAC SDN XML."""
import argparse
import hashlib
import json
import math
import random
import re
import sys
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse, parse_qsl, urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

OFAC_URL = "https://sanctionslistservice.ofac.treas.gov/api/PublicationPreview/exports/SDN.XML"
BTC_URL = "https://blockstream.info/api/tx/"
MAX_BYTES = 64 * 1024 * 1024


class DataError(ValueError):
    pass


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def retry_delay(value, attempt, now=None):
    """Return None when the requested delay exceeds this run's wait budget."""
    if value:
        try:
            delay = float(value)
        except ValueError:
            try:
                delay = (parsedate_to_datetime(value) - (now or datetime.now(timezone.utc))).total_seconds()
            except (ValueError, TypeError, OverflowError):
                delay = 2 ** attempt
        if not math.isfinite(delay) or delay > 30:
            return None
        return max(0, delay)
    return min(30, 2 ** attempt + random.uniform(0, 0.5))


def safe_url(url):
    """Keep request scope, but never persist query credentials."""
    parsed = urlparse(url)
    query = [(key, '[REDACTED]' if key.lower() in ('apikey', 'api_key', 'key', 'token') else value)
             for key, value in parse_qsl(parsed.query, keep_blank_values=True)]
    return parsed._replace(query=urlencode(query), fragment='').geturl()


def fetch(url, *, opener=urlopen, sleep=time.sleep, attempts=3, data=None, error_sink=None, headers=None):
    """Bounded GET. Preserve unavailable as a distinct result, never as no-match."""
    record = {"origin": "LIVE", "url": safe_url(url), "retrieved_at": utc_now(), "status": "unavailable", "attempts": 0,
              "request": {"method": "POST" if data is not None else "GET", "endpoint": safe_url(url),
                          "body_sha256": hashlib.sha256(data).hexdigest() if data is not None else None}}
    for attempt in range(attempts):
        record["attempts"] = attempt + 1
        try:
            request = Request(url, data=data, headers={"User-Agent": "crypto-aml/1.0 (read-only evidence collection)",
                                                        "Content-Type": "application/json", **(headers or {})})
            with opener(request, timeout=25) as response:
                final_url = response.geturl()
                if urlparse(final_url).scheme != "https":
                    raise DataError("The source redirected to a non-HTTPS URL.")
                body = response.read(MAX_BYTES + 1)
                if len(body) > MAX_BYTES:
                    raise DataError("The response exceeds the 64 MiB limit.")
                # Redirects can contain temporary signed credentials. Keep only origin/path.
                safe_final_url = urlparse(final_url)._replace(query="", fragment="").geturl()
                record.update(status="ok", final_url=safe_final_url,
                              retrieved_at=utc_now(), sha256=hashlib.sha256(body).hexdigest(),
                              bytes=len(body), http_status=response.status,
                              last_modified=response.headers.get("Last-Modified"))
                record.update(getattr(response, "acquisition", {}))
                return body, record
        except HTTPError as exc:
            record.update(http_status=exc.code, error=f"HTTP {exc.code}")
            if error_sink is not None:
                error_sink(exc.read(MAX_BYTES + 1)[:MAX_BYTES], attempt + 1)
            delay = retry_delay(exc.headers.get("Retry-After"), attempt)
            if exc.code not in (429, 500, 502, 503, 504) or delay is None:
                break
        except (URLError, TimeoutError, OSError) as exc:
            # Do not include arbitrary remote payloads or credentials in errors.
            record["error"] = type(exc).__name__
            if getattr(exc, "replay_status", None):
                record.update(origin="RECORDED_HTTP", replay_status=exc.replay_status)
                break
            delay = retry_delay(None, attempt)
        except DataError as exc:
            record["error"] = str(exc)
            break
        if attempt + 1 < attempts:
            sleep(delay)
    return None, record


def parse_sdn(body):
    """Parse standard SDN XML. Reject incompatible or empty datasets."""
    if b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper():
        raise DataError("DTD and entity declarations are not accepted.")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        raise DataError("The source is not valid standard SDN XML.") from exc
    # Accept OFAC namespace changes, but not advanced/enhanced XML structures.
    for element in root.iter():
        element.tag = element.tag.rsplit("}", 1)[-1]
    if root.tag != "sdnList":
        raise DataError("Expected the standard sdnList root.")
    published = root.findtext("publshInformation/Publish_Date")
    entries = root.findall("sdnEntry")
    if not published or not entries:
        raise DataError("The list has no publication date or entries.")
    records = []
    for entry in entries:
        for identifier in entry.findall("idList/id"):
            kind = identifier.findtext("idType", "")
            if kind.startswith("Digital Currency Address"):
                number = identifier.findtext("idNumber", "").strip()
                uid = entry.findtext("uid", "").strip()
                if not number or not uid:
                    raise DataError("A digital currency identifier has no address or entity UID.")
                records.append({"address": number, "currency_annotation": kind,
                                "entity_uid": uid,
                                "entity_name": " ".join(filter(None, [entry.findtext("firstName"), entry.findtext("lastName")])),
                                "programs": [p.text for p in entry.findall("programList/program") if p.text]})
    if not records:
        raise DataError("No digital currency identifiers were found. Verify the format and coverage.")
    return published, records


def normalized_address(value):
    # EVM hex addresses identify bytes, not checksum casing. Other formats remain exact.
    if re.fullmatch(r"0x[0-9a-fA-F]{40}", value):
        return value.lower()
    # Bech32 case normalization only for uniform-case strings, never mixed case.
    if value.lower().startswith(("bc1", "tb1", "bcrt1")) and (value.islower() or value.isupper()):
        return value.lower()
    return value


def validate_sanctions_address(network, address):
    """Validate address syntax for sanctions interpretation, not legal identity."""
    from identity import canonical_address, network_identity
    import re
    net = network_identity(network)
    canonical_address(net, address)
    if net == 'bitcoin-mainnet' and not re.fullmatch(r'(?:[13][1-9A-HJ-NP-Za-km-z]{25,34}|bc1[ac-hj-np-z02-9]{11,71})', address.lower() if address.lower().startswith('bc1') else address):
        raise ValueError('Invalid Bitcoin address format.')
    if net == 'xrpl-mainnet' and not re.fullmatch(r'r[1-9A-HJ-NP-Za-km-z]{24,34}', address):
        raise ValueError('Invalid XRPL classic address format.')
    if net not in ('bitcoin-mainnet', 'tron-mainnet', 'xrpl-mainnet') and not net.startswith('eip155:'):
        raise ValueError('Unknown blockchain address format.')
    return net


def screen_sdn(body, address, network=None):
    published, records = parse_sdn(body)
    matches = [record for record in records
               if normalized_address(record["address"]) == normalized_address(address)]
    if network is not None:
        from identity import canonical_address, network_identity
        try:
            network_id = network_identity(network)
            validate_sanctions_address(network_id, address)
        except (ValueError, TypeError):
            applicability = "invalid_format"
        else:
            annotation_networks = {"ETH": "eip155:1", "TRX": "tron-mainnet", "XRP": "xrpl-mainnet",
                                   "BTC": "bitcoin-mainnet", "XBT": "bitcoin-mainnet"}
            tickers = [record.get("currency_annotation", "").rsplit(" - ", 1)[-1].strip().upper()
                       for record in matches]
            applicability = ("exact_network_match" if any(annotation_networks.get(ticker) == network_id for ticker in tickers)
                             else "cross_network_identifier_match" if any(ticker in annotation_networks for ticker in tickers)
                             else "unknown_applicability")
    else:
        applicability = "unknown_applicability"
    return {"screening_status": "identifier_match" if matches else "no_match_in_checked_dataset",
            "list_published": published, "identifier_count": len(records), "matches": matches,
            "network_applicability": applicability,
            "scope": "Exact identifiers in this SDN snapshot only. Network, ownership, legal applicability and other lists require review.",
            "aml_risk": "UNKNOWN"}


def btc_transaction(body, expected_txid):
    try:
        tx = json.loads(body)
    except (ValueError, UnicodeError) as exc:
        raise DataError("The transaction response is not JSON.") from exc
    if not isinstance(tx, dict) or tx.get("txid") != expected_txid:
        raise DataError("The response does not identify the requested transaction.")
    status = tx.get("status")
    if not isinstance(status, dict) or type(status.get("confirmed")) is not bool:
        raise DataError("The response has no valid confirmation status.")
    for name in ("vin", "vout"):
        if not isinstance(tx.get(name), list) or not tx[name]:
            raise DataError(f"The response has no valid {name} array.")
    outputs = []
    for index, output in enumerate(tx["vout"]):
        value = output.get("value") if isinstance(output, dict) else None
        if type(value) is not int or value < 0:
            raise DataError("An output has no valid integer satoshi value.")
        outputs.append({"vout": index, "address": output.get("scriptpubkey_address"),
                        "scriptpubkey": output.get("scriptpubkey"), "amount_raw": str(value), "decimals": 8})
    return {"chain": "bitcoin-mainnet", "txid": expected_txid, "status": status,
            "inputs": tx["vin"], "outputs": outputs, "fee_satoshi": tx.get("fee"),
            "explorer_url": "https://blockstream.info/tx/" + expected_txid,
            "coverage": "One transaction only. No address history, attribution or Source of Funds assessment.",
            "aml_risk": "UNKNOWN"}


def main(argv=None, *, opener=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    ofac = sub.add_parser("ofac", help="Match an address against a standard SDN snapshot.")
    ofac.add_argument("--address", required=True)
    ofac.add_argument("--chain", required=True, help="Declared network. Not inferred or validated by this utility.")
    ofac.add_argument("--xml", type=Path, help="Use a local snapshot. Its freshness is not assumed.")
    ofac.add_argument("--out", type=Path, required=True, help="A new output directory.")
    btc = sub.add_parser("btc-tx", help="Collect one BTC mainnet transaction from Esplora.")
    btc.add_argument("--txid", required=True)
    btc.add_argument("--out", type=Path, required=True, help="A new output directory.")
    import collection
    collection.add_commands(sub)
    args = parser.parse_args(argv)
    if args.command not in ("ofac", "btc-tx"):
        collection.validate_args(parser, args)
        return collection.run(args, opener=opener) if opener else collection.run(args)
    if args.command == "btc-tx" and not re.fullmatch(r"[0-9a-fA-F]{64}", args.txid):
        parser.error("TXID must contain 64 hexadecimal characters.")
    if args.command == "ofac" and not re.fullmatch(r"[A-Za-z0-9]{14,120}", args.address):
        parser.error("Address must be a plain public address, not a URL or a secret.")
    # Never overwrite a prior evidence run.
    args.out.mkdir(parents=True, exist_ok=False)
    if args.command == "ofac" and args.xml:
        record = {"url": args.xml.resolve().as_uri(), "retrieved_at": utc_now(),
                  "status": "unavailable", "freshness": "unverified_local_snapshot"}
        try:
            with args.xml.open("rb") as source:
                body = source.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                raise DataError("The local file exceeds the 64 MiB limit.")
            record.update(status="ok", sha256=hashlib.sha256(body).hexdigest(), bytes=len(body))
        except (OSError, DataError) as exc:
            body = None
            record["error"] = str(exc)
    else:
        url = OFAC_URL if args.command == "ofac" else BTC_URL + args.txid.lower()
        body, record = fetch(url, opener=opener, sleep=lambda _: None, attempts=1) if opener else fetch(url)
    result = {"aml_risk": "UNKNOWN", "screening_status": "UNKNOWN"}
    if body is not None:
        raw_name = "raw.xml" if args.command == "ofac" else "raw.json"
        (args.out / raw_name).write_bytes(body)
        record["artifact"] = raw_name
        try:
            result = screen_sdn(body, args.address, network=args.chain) if args.command == "ofac" else btc_transaction(body, args.txid.lower())
        except DataError as exc:
            record.update(status="unavailable", error=str(exc), transport_status="ok")
    if args.command == "ofac":
        result.update(queried_address=args.address, declared_chain=args.chain,
                      network_scope="Currency annotations require manual review. Matching does not establish control on every chain.")
    (args.out / "source.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
    (args.out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"status": record["status"], "out": str(args.out), "aml_risk": "UNKNOWN"}))
    return 0 if record["status"] == "ok" else 2


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError) as error:
        print(json.dumps({"status": "error", "error": str(error), "aml_risk": "UNKNOWN"}), file=sys.stderr)
        sys.exit(2)
