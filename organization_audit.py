"""Check organization URLs and publish a reversible directory exclusion list."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import ipaddress
import json
import socket
import subprocess
from urllib.parse import urlsplit

from organizations import DIRECTORY, catalog


def page_status(url, *, head=True):
    for _ in range(4):
        try:
            address = urlsplit(url)
            port = {'http': 80, 'https': 443}.get(address.scheme)
            host = address.hostname
            if not port or not host or address.port not in (None, port) or address.username is not None or address.password is not None:
                return 'unconfirmed', 'unsupported URL'
            endpoints = [item[4][0] for item in socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)]
        except socket.gaierror as error:
            return ('missing', 'DNS name not found') if error.errno == socket.EAI_NONAME else ('unconfirmed', 'DNS lookup failed')
        except ValueError:
            return 'unconfirmed', 'invalid URL'
        if not endpoints or any(not ipaddress.ip_address(value).is_global for value in endpoints):
            return 'unconfirmed', 'no public address'
        endpoint = next((value for value in endpoints if ':' not in value), endpoints[0])
        if ':' in endpoint:
            endpoint = f'[{endpoint}]'
        try:
            cmd = ['curl', '--silent', '--max-time', '5', '--max-filesize', '262144', '--noproxy', '*', '--proto', '=https,http',
                   '--resolve', f'{host}:{port}:{endpoint}', '--output', '/dev/null',
                   '--write-out', '%{http_code}\n%{redirect_url}', '--user-agent', 'Derfet link check']
            cmd.extend(['--head'] if head else ['--range', '0-1023'])
            result = subprocess.run([*cmd, '--', url], capture_output=True, text=True, timeout=7)
            code, _, redirect = result.stdout.strip().partition('\n')
        except (OSError, subprocess.SubprocessError):
            return 'unconfirmed', 'request failed'
        if code.startswith('2'):
            return 'working', f'HTTP {code}'
        if code.startswith('3') and redirect:
            url = redirect
            continue
        if code in ('404', '410'):
            return 'missing', f'HTTP {code}'
        return 'unconfirmed', f'HTTP {code}' if code and code != '000' else 'connection, TLS or timeout'
    return 'unconfirmed', 'redirect limit reached'


def check_website(url):
    first, reason = page_status(url)
    if first == 'working':
        return first, reason
    second, checked = page_status(url, head=False)
    if second == 'working':
        return second, checked
    if first == second == 'missing' and reason == checked:
        address = urlsplit(url)
        if checked == 'DNS name not found':
            host = address.hostname
            alternate = host.removeprefix('www.') if host.startswith('www.') else 'www.' + host
            variant_status, variant_reason = page_status(address._replace(netloc=alternate).geturl())
            if variant_status != 'missing' or variant_reason != checked:
                return 'unconfirmed', 'alternate hostname may work'
        elif address.port is None:
            alternate_scheme = 'https' if address.scheme == 'http' else 'http'
            if page_status(address._replace(scheme=alternate_scheme).geturl())[0] == 'working':
                return 'unconfirmed', f'alternate {alternate_scheme.upper()} URL works'
        return 'dead', checked
    return 'unconfirmed', checked


def audit_result(url, status, reason):
    record = {'website': url, 'status': status, 'reason': reason}
    address = urlsplit(url)
    other = 'https' if address.scheme == 'http' else 'http'
    if reason == f'alternate {other.upper()} URL works':
        record.update(status='working', replacement=address._replace(scheme=other).geturl())
    return record


def audit_websites():
    entries = catalog()

    def check(entry):
        status, reason = check_website(entry['website'])
        return entry['id'], audit_result(entry['website'], status, reason)

    checked = {}
    with ThreadPoolExecutor(max_workers=20) as workers:
        for index, (key, result) in enumerate(workers.map(check, entries), 1):
            checked[key] = result
            if index % 100 == 0:
                print(f'Checked {index} of {len(entries)} organization websites.', flush=True)
    target = DIRECTORY / 'website-audit.json'
    temporary = target.with_suffix('.tmp')
    temporary.write_text(json.dumps({'checked_at': datetime.now(timezone.utc).isoformat(), 'sites': checked}, indent=2) + '\n', encoding='utf-8')
    temporary.replace(target)
    return Counter(record['status'] for record in checked.values())


if __name__ == '__main__':
    print(json.dumps(audit_websites(), indent=2))
