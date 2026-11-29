"""Reject common accidental secrets before presentation; escaping is separate."""
import re
from urllib.parse import urlsplit, parse_qsl

SECRET_KEYS={'api_key','apikey','authorization','private_key','privatekey','seed','seed_phrase','mnemonic','access_token','client_secret','password'}


def check_secrets(value):
    errors=[]
    def walk(obj):
        if isinstance(obj,dict):
            for key,val in obj.items():
                if key.lower().replace('-','_') in SECRET_KEYS and val:
                    errors.append('Secret-bearing field is not allowed in a report: '+key)
                walk(val)
        elif isinstance(obj,list):
            for val in obj:walk(val)
        elif isinstance(obj,str):
            for url in re.findall(r'https?://[^\s<>"\)]+',obj):
                try:
                    parts=urlsplit(url)
                    if parts.username or parts.password or any(key.lower().replace('-','_') in SECRET_KEYS or 'signature' in key.lower() or key.lower() in ('key','token') for key,_ in parse_qsl(parts.query)):
                        errors.append('Credential-bearing URL is not allowed in a report.')
                except ValueError:
                    errors.append('Malformed URL in report.')
            if re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',obj):
                errors.append('Private key material is not allowed in a report.')
    walk(value)
    return errors
