"""Persistent test isolation and cooperative storage lock (including workers)."""
import fcntl
import ipaddress
import json
import os
import re
import stat
import sys
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlsplit

TEST_MARKER = '.openfablab-test-instance.json'
MANAGEMENT_PROFILE = '.openfablab-management-trust.json'
MANAGEMENT_VOLUME_APPROVAL = '.openfablab-management-volume-trust.json'
_PROFILE_LIMIT = 4096
_MANAGEMENT_NETWORKS = tuple(map(ipaddress.ip_network, ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16','fc00::/7')))
_mutex = threading.RLock()
_local = threading.local()
_installed = False


class ManagementProfile(NamedTuple):
    raw: bytes
    mode: int
    values: tuple


def _unique_pairs(pairs):
    value = {}
    for key, item in pairs:
        if key in value:
            raise ValueError('Clé dupliquée dans un fichier de confiance.')
        value[key] = item
    return value


def _trust_json(raw):
    if not 0 < len(raw) <= _PROFILE_LIMIT:
        raise ValueError('Taille de fichier de confiance invalide.')
    try:
        data = json.loads(raw.decode('utf-8'), object_pairs_hook=_unique_pairs)
    except (UnicodeError, RecursionError):
        raise ValueError('Fichier de confiance illisible.') from None
    if type(data) is not dict or type(data.get('version')) is not int or data['version'] != 1:
        raise ValueError('Format de fichier de confiance invalide.')
    return data


def management_origin(value):
    """Canonical HTTPS authority only, no path or forwarded-header fallback."""
    if not re.fullmatch(r'https://(?:[a-zA-Z0-9.-]+|\[[a-fA-F0-9:]+\])(?::[0-9]{1,5})?', value):
        return None
    try:
        url = urlsplit(value)
        return (url.hostname.lower(), url.port or 443) if url.port != 0 else None
    except (AttributeError, ValueError):
        return None


def management_parameters(values):
    origin, peer, proof_digest, raw_lan = values
    proxy = ipaddress.ip_address(peer)
    if getattr(proxy, 'scope_id', None):
        raise ValueError('Pair Gestion invalide.')
    proxy = getattr(proxy, 'ipv4_mapped', None) or proxy
    expected = management_origin(origin)
    parts = raw_lan.split(',')
    if not 1 <= len(parts) <= 8:
        raise ValueError('Réseaux Gestion invalides.')
    networks = tuple(map(ipaddress.ip_network, parts))
    if (not expected or not re.fullmatch(r'[0-9a-f]{64}', proof_digest)
            or not (proxy.is_loopback or any(proxy in network for network in _MANAGEMENT_NETWORKS))
            or any(not any(n.subnet_of(private) for private in _MANAGEMENT_NETWORKS if n.version == private.version)
                   for n in networks)):
        raise ValueError('Profil Gestion invalide.')
    return expected, proxy, proof_digest, networks


def management_profile_values(raw):
    data = _trust_json(raw)
    fields = ('origin', 'proxy_peer', 'proof_sha256', 'allowed_lan')
    if set(data) != {'version', *fields} or any(type(data[field]) is not str for field in fields):
        raise ValueError('Champs du profil Gestion invalides.')
    values = tuple(data[field] for field in fields)
    management_parameters(values)
    return values


def management_profile_mode(mode):
    if type(mode) is not int or not 0 < mode <= 0o777 or mode & 0o077 or not mode & 0o400:
        raise ValueError('Permissions du profil Gestion non sûres.')
    return mode & 0o600


def _check_visible_acl(fd):
    # This can refuse observable ACLs; it cannot certify proprietary DSM ACLs.
    # The separately provisioned approval asserts the operator checked those.
    if not hasattr(os, 'listxattr') or any('acl' in k.lower() for k in os.listxattr(fd)):
        raise ValueError('Le volume Gestion nécessite une vérification des ACL.')


def _read_trust_at(directory, name, *, owners, root_group=False, check_acl=False):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | getattr(os, 'O_CLOEXEC', 0),
                 dir_fd=directory)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_uid not in owners
                or (root_group and info.st_gid != 0) or not 0 < info.st_size <= _PROFILE_LIMIT):
            raise ValueError('Fichier de confiance non sûr.')
        mode = management_profile_mode(stat.S_IMODE(info.st_mode))
        if check_acl:
            _check_visible_acl(fd)
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(_PROFILE_LIMIT + 1)
        if not 0 < len(raw) <= _PROFILE_LIMIT:
            raise ValueError('Taille de fichier de confiance invalide.')
        return raw, mode
    finally:
        os.close(fd)


def _approved_management_volume(directory, info):
    if sys.platform != 'linux' or os.geteuid() != 0 or stat.S_IMODE(info.st_mode) != 0o700:
        raise ValueError('Propriétaire du volume Gestion non approuvé.')
    _check_visible_acl(directory)
    raw, _ = _read_trust_at(directory, MANAGEMENT_VOLUME_APPROVAL, owners=(0,), root_group=True, check_acl=True)
    proof = _trust_json(raw)
    expected = dict(device=info.st_dev, inode=info.st_ino, operator_uid=info.st_uid, operator_gid=info.st_gid)
    if (set(proof) != {'version', 'acl_reviewed', *expected}
            or proof['acl_reviewed'] is not True
            or any(type(proof[k]) is not int or proof[k] != v for k, v in expected.items())):
        raise ValueError('Autorisation du volume Gestion invalide.')


def management_volume_status(database):
    """Report only the local authorization check, never the owner's identity."""
    try:
        directory=os.open(Path(database).parent,os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            parent=os.fstat(directory)
            if parent.st_mode & 0o022:
                return 'Invalide'
            if parent.st_uid in (0,os.geteuid()):
                return 'Non nécessaire'
            _approved_management_volume(directory,parent)
            return 'Valide'
        finally:
            os.close(directory)
    except FileNotFoundError:
        return 'Non configuré'
    except (OSError,ValueError,AttributeError):
        return 'Invalide'


def read_management_profile(database):
    """Read from the checked fd; never rediscover the pathname to get the bytes."""
    path = Path(database).parent / MANAGEMENT_PROFILE
    try:
        os.lstat(path)
    except FileNotFoundError:
        return None
    if not hasattr(os, 'O_NOFOLLOW') or not hasattr(os, 'O_DIRECTORY') or os.open not in os.supports_dir_fd:
        raise ValueError('Ouverture sûre du profil Gestion non disponible.')
    directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0))
    try:
        parent = os.fstat(directory)
        if not stat.S_ISDIR(parent.st_mode) or parent.st_mode & 0o022:
            raise ValueError('Droits du dossier Gestion non sûrs.')
        approved = parent.st_uid not in (0, os.geteuid())
        if approved:
            _approved_management_volume(directory, parent)
        raw, mode = _read_trust_at(directory, MANAGEMENT_PROFILE,
                                   owners=(0,) if approved else (0, os.geteuid()),
                                   root_group=approved, check_acl=approved)
        return ManagementProfile(raw, mode, management_profile_values(raw))
    finally:
        os.close(directory)


def is_test_instance(database_path):
    # Fail closed: even an unreadable/corrupted marker must not enable networking.
    return Path(database_path).with_name(TEST_MARKER).exists()


def external_allowed(database_path=None):
    if os.environ.get('OPENFABLAB_EXTERNAL_ACTIONS') == '0':
        return False
    try:
        flask = sys.modules.get('flask')
        if flask and flask.has_app_context():
            if flask.current_app.config.get('EXTERNAL_ACTIONS') is False:
                return False
            database_path = database_path or flask.current_app.config['DATABASE']
    except ImportError:
        pass
    database_path = database_path or os.environ.get('OPENFABLAB_DATABASE') or os.environ.get('COMPTEUR_DATABASE')
    return not database_path or not is_test_instance(database_path)


def require_external():
    if not external_allowed():
        raise OSError('Connexions externes interdites pour cette instance isolée.')


def _loopback(host):
    if host in ('localhost', b'localhost'):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except (ValueError, TypeError):
        return False


def install_network_guard():
    """Audit the socket boundary too: no DNS/HTTPS/SMTP bypass in a test clone."""
    global _installed
    if _installed:
        return
    def audit(event, args):
        if event not in ('socket.getaddrinfo', 'socket.connect', 'socket.sendto'):
            return
        if external_allowed():
            return
        if event == 'socket.getaddrinfo' and not _loopback(args[0]):
            require_external()
        if event in ('socket.connect', 'socket.sendto'):
            address = args[-1]
            if isinstance(address, tuple) and not _loopback(address[0]):
                require_external()
    sys.addaudithook(audit)
    _installed = True


@contextmanager
def storage_guard(database_path):
    """One reentrant lock per process plus flock across processes/CLI backups."""
    with _mutex:
        depth = getattr(_local, 'depth', 0)
        descriptor = None
        if depth == 0:
            path = Path(database_path).with_name('.openfablab-state.lock')
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                descriptor = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
            except PermissionError:
                descriptor = os.open(path, os.O_RDONLY)
            fcntl.flock(descriptor, fcntl.LOCK_EX)
        _local.depth = depth + 1
        try:
            yield
        finally:
            _local.depth = depth
            if descriptor is not None:
                fcntl.flock(descriptor, fcntl.LOCK_UN)
                os.close(descriptor)


def register_storage(application):
    from flask import g
    # Acquire BEFORE Flask decodes a session cookie, not just before a route.
    # Otherwise a queued request could keep the old installation's authority
    # across a full restore that replaces the signing key and PIN credentials.
    original_wsgi = application.wsgi_app
    def guarded_wsgi(environ, start_response):
        queued = time.monotonic()
        with storage_guard(application.config['DATABASE']):
            environ['openfablab.guard_ms'] = (time.monotonic() - queued) * 1000
            return original_wsgi(environ, start_response)
    application.wsgi_app = guarded_wsgi
    @application.before_request
    def acquire():
        g._storage_guard = storage_guard(application.config['DATABASE'])
        g._storage_guard.__enter__()
    @application.teardown_request
    def release(_error):
        # Close the connection before allowing a complete replacement.
        database = g.pop('database', None)
        if database is not None:
            database.close()
        guard = g.pop('_storage_guard', None)
        if guard is not None:
            guard.__exit__(None, None, None)
