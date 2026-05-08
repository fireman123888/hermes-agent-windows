"""Shared utility functions for hermes-agent."""

import json
import logging
import os
import stat
import tempfile
from pathlib import Path
from typing import Any, Union
from urllib.parse import urlparse

import yaml

logger = logging.getLogger(__name__)


TRUTHY_STRINGS = frozenset({"1", "true", "yes", "on"})


def is_truthy_value(value: Any, default: bool = False) -> bool:
    """Coerce bool-ish values using the project's shared truthy string set."""
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in TRUTHY_STRINGS
    return bool(value)


def env_var_enabled(name: str, default: str = "") -> bool:
    """Return True when an environment variable is set to a truthy value."""
    return is_truthy_value(os.getenv(name, default), default=False)


def _preserve_file_mode(path: Path) -> "int | None":
    """Capture the permission bits of *path* if it exists, else ``None``."""
    try:
        return stat.S_IMODE(path.stat().st_mode) if path.exists() else None
    except OSError:
        return None


def _restore_file_mode(path: Path, mode: "int | None") -> None:
    """Re-apply *mode* to *path* after an atomic replace.

    ``tempfile.mkstemp`` creates files with 0o600 (owner-only).  After
    ``os.replace`` swaps the temp file into place the target inherits
    those restrictive permissions, breaking Docker / NAS volume mounts
    that rely on broader permissions set by the user.  Calling this
    right after ``os.replace`` restores the original permissions.
    """
    if mode is None:
        return
    try:
        os.chmod(path, mode)
    except OSError:
        pass


def atomic_replace(tmp_path: Union[str, Path], target: Union[str, Path]) -> str:
    """Atomically move *tmp_path* onto *target*, preserving symlinks.

    ``os.replace(tmp, target)`` atomically swaps ``tmp`` into place at
    ``target``.  When ``target`` is a symlink, the symlink itself is
    replaced with a regular file — silently detaching managed deployments
    that symlink ``config.yaml`` / ``SOUL.md`` / ``auth.json`` etc. from
    ``~/.hermes/`` to a git-tracked profile package or dotfiles repo
    (GitHub #16743).

    This helper resolves the symlink first so ``os.replace`` writes to
    the real file in-place while the symlink survives.  For non-symlink
    and non-existent paths the behavior is identical to a plain
    ``os.replace`` call.

    Returns the resolved real path used for the replace, so callers that
    need to re-apply permissions can target it instead of the symlink.
    """
    target_str = str(target)
    real_path = os.path.realpath(target_str) if os.path.islink(target_str) else target_str
    os.replace(str(tmp_path), real_path)
    return real_path


def atomic_json_write(
    path: Union[str, Path],
    data: Any,
    *,
    indent: int = 2,
    **dump_kwargs: Any,
) -> None:
    """Write JSON data to a file atomically.

    Uses temp file + fsync + os.replace to ensure the target file is never
    left in a partially-written state. If the process crashes mid-write,
    the previous version of the file remains intact.

    Args:
        path: Target file path (will be created or overwritten).
        data: JSON-serializable data to write.
        indent: JSON indentation (default 2).
        **dump_kwargs: Additional keyword args forwarded to json.dump(), such
            as default=str for non-native types.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    original_mode = _preserve_file_mode(path)

    fd, tmp_path = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.stem}_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(
                data,
                f,
                indent=indent,
                ensure_ascii=False,
                **dump_kwargs,
            )
            f.flush()
            os.fsync(f.fileno())
        # Preserve symlinks — swap in-place on the real file (GitHub #16743).
        real_path = atomic_replace(tmp_path, path)
        _restore_file_mode(real_path, original_mode)
    except BaseException:
        # Intentionally catch BaseException so temp-file cleanup still runs for
        # KeyboardInterrupt/SystemExit before re-raising the original signal.
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def atomic_yaml_write(
    path: Union[str, Path],
    data: Any,
    *,
    default_flow_style: bool = False,
    sort_keys: bool = False,
    extra_content: str | None = None,
) -> None:
    """Write YAML data to a file atomically.

    Uses temp file + fsync + os.replace to ensure the target file is never
    left in a partially-written state.  If the process crashes mid-write,
    the previous version of the file remains intact.

    Args:
        path: Target file path (will be created or overwritten).
        data: YAML-serializable data to write.
        default_flow_style: YAML flow style (default False).
        sort_keys: Whether to sort dict keys (default False).
        extra_content: Optional string to append after the YAML dump
            (e.g. commented-out sections for user reference).
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    original_mode = _preserve_file_mode(path)

    fd, tmp_path = tempfile.mkstemp(
        dir=str(path.parent),
        prefix=f".{path.stem}_",
        suffix=".tmp",
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            yaml.dump(data, f, default_flow_style=default_flow_style, sort_keys=sort_keys)
            if extra_content:
                f.write(extra_content)
            f.flush()
            os.fsync(f.fileno())
        # Preserve symlinks — swap in-place on the real file (GitHub #16743).
        real_path = atomic_replace(tmp_path, path)
        _restore_file_mode(real_path, original_mode)
    except BaseException:
        # Match atomic_json_write: cleanup must also happen for process-level
        # interruptions before we re-raise them.
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


# ─── JSON Helpers ─────────────────────────────────────────────────────────────


def safe_json_loads(text: str, default: Any = None) -> Any:
    """Parse JSON, returning *default* on any parse error.

    Replaces the ``try: json.loads(x) except (JSONDecodeError, TypeError)``
    pattern duplicated across display.py, anthropic_adapter.py,
    auxiliary_client.py, and others.
    """
    try:
        return json.loads(text)
    except (json.JSONDecodeError, TypeError, ValueError):
        return default


# ─── Environment Variable Helpers ─────────────────────────────────────────────


def env_int(key: str, default: int = 0) -> int:
    """Read an environment variable as an integer, with fallback."""
    raw = os.getenv(key, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except (ValueError, TypeError):
        return default


def env_bool(key: str, default: bool = False) -> bool:
    """Read an environment variable as a boolean."""
    return is_truthy_value(os.getenv(key, ""), default=default)


# ─── Proxy Helpers ────────────────────────────────────────────────────────────


_PROXY_ENV_KEYS = (
    "HTTPS_PROXY", "HTTP_PROXY", "ALL_PROXY",
    "https_proxy", "http_proxy", "all_proxy",
)


def normalize_proxy_url(proxy_url: str | None) -> str | None:
    """Normalize proxy URLs for httpx/aiohttp compatibility.

    WSL/Clash-style environments often export SOCKS proxies as
    ``socks://127.0.0.1:PORT``. httpx rejects that alias and expects the
    explicit ``socks5://`` scheme instead.
    """
    candidate = str(proxy_url or "").strip()
    if not candidate:
        return None
    if candidate.lower().startswith("socks://"):
        return f"socks5://{candidate[len('socks://'):]}"
    return candidate


def normalize_proxy_env_vars() -> None:
    """Rewrite supported proxy env vars to canonical URL forms in-place."""
    for key in _PROXY_ENV_KEYS:
        value = os.getenv(key, "")
        normalized = normalize_proxy_url(value)
        if normalized and normalized != value:
            os.environ[key] = normalized


# ─── URL Parsing Helpers ──────────────────────────────────────────────────────


def base_url_hostname(base_url: str) -> str:
    """Return the lowercased hostname for a base URL, or ``""`` if absent.

    Use exact-hostname comparisons against known provider hosts
    (``api.openai.com``, ``api.x.ai``, ``api.anthropic.com``) instead of
    substring matches on the raw URL. Substring checks treat attacker- or
    proxy-controlled paths/hosts like ``https://api.openai.com.example/v1``
    or ``https://proxy.test/api.openai.com/v1`` as native endpoints, which
    leads to wrong api_mode / auth routing.
    """
    raw = (base_url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else f"//{raw}")
    return (parsed.hostname or "").lower().rstrip(".")


def base_url_host_matches(base_url: str, domain: str) -> bool:
    """Return True when the base URL's hostname is ``domain`` or a subdomain.

    Safer counterpart to ``domain in base_url``, which is the substring
    false-positive class documented on ``base_url_hostname``. Accepts bare
    hosts, full URLs, and URLs with paths.

        base_url_host_matches("https://api.moonshot.ai/v1", "moonshot.ai") == True
        base_url_host_matches("https://moonshot.ai", "moonshot.ai")        == True
        base_url_host_matches("https://evil.com/moonshot.ai/v1", "moonshot.ai") == False
        base_url_host_matches("https://moonshot.ai.evil/v1", "moonshot.ai")     == False
    """
    hostname = base_url_hostname(base_url)
    if not hostname:
        return False
    domain = (domain or "").strip().lower().rstrip(".")
    if not domain:
        return False
    return hostname == domain or hostname.endswith("." + domain)


def secure_file_permissions(path: Union[str, Path]) -> None:
    """Restrict file permissions so only the owner can read/write.

    On Unix: ``chmod 0o600`` (owner rw, group/other nothing).
    On Windows: replaces the file's DACL with an entry granting full access
    to the current user only.  Falls back to setting the hidden + read-only
    attributes when the Windows ACL API is unavailable.
    """
    path = Path(path)
    if not path.exists():
        return

    if os.name == "nt":
        _secure_file_permissions_win32(path)
    else:
        try:
            path.chmod(stat.S_IRUSR | stat.S_IWUSR)
        except OSError as exc:
            logger.debug("chmod(%s, 0o600) failed: %s", path, exc)


def _secure_file_permissions_win32(path: Path) -> None:
    """Windows DACL replacement — grant current user full control, remove all
    other ACEs."""
    import ctypes
    from ctypes import wintypes

    advapi32 = ctypes.windll.advapi32
    kernel32 = ctypes.windll.kernel32

    GetNamedSecurityInfoW = advapi32.GetNamedSecurityInfoW
    SetNamedSecurityInfoW = advapi32.SetNamedSecurityInfoW
    GetCurrentProcess = kernel32.GetCurrentProcess
    OpenProcessToken = advapi32.OpenProcessToken
    GetTokenInformation = advapi32.GetTokenInformation
    GetLengthSid = advapi32.GetLengthSid

    SE_FILE_OBJECT = 1
    DACL_SECURITY_INFORMATION = 4
    OWNER_SECURITY_INFORMATION = 1
    TOKEN_QUERY = 0x0008
    TOKEN_READ = 0x20008
    TokenUser = 1

    # SECURITY_DESCRIPTOR fields (opaque byte blob from advapi32)
    class SID(ctypes.Structure):
        _fields_ = [("Revision", ctypes.c_ubyte),
                    ("SubAuthorityCount", ctypes.c_ubyte),
                    ("IdentifierAuthority", ctypes.c_ubyte * 6),
                    ("SubAuthority", ctypes.c_uint32 * 1)]

    try:
        # Retrieve the current user's SID from the process token
        token = wintypes.HANDLE()
        if not OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, ctypes.byref(token)):
            raise OSError("OpenProcessToken failed")
        size = wintypes.DWORD()
        GetTokenInformation(token, TokenUser, None, 0, ctypes.byref(size))
        buf = (ctypes.c_ubyte * size.value)()
        if not GetTokenInformation(token, TokenUser, buf, size, ctypes.byref(size)):
            raise OSError("GetTokenInformation failed")
        user_sid_ptr = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p)).contents
        sid_len = GetLengthSid(user_sid_ptr)

        # Get existing security descriptor
        sd = ctypes.c_void_p()
        result = GetNamedSecurityInfoW(
            str(path), SE_FILE_OBJECT,
            OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION,
            None, None, None, None, ctypes.byref(sd),
        )
        if result != 0:
            raise OSError(f"GetNamedSecurityInfoW returned {result}")

        # Build new DACL with a single ACE: current user, full control
        # EX plicit ACCESS structure
        EXPLICIT_ACCESS_LEN = 48
        ea = (ctypes.c_ubyte * EXPLICIT_ACCESS_LEN)()
        # Offset 0: grfAccessPermissions (DWORD) = GENERIC_ALL (0x10000000)
        ctypes.c_uint32.from_buffer(ea, 0).value = 0x10000000
        # Offset 4: grfAccessMode (DWORD) = SET_ACCESS (2)
        ctypes.c_uint32.from_buffer(ea, 4).value = 2
        # Offset 8-12: grfInheritance (DWORD) = NO_INHERITANCE (0)
        # Offset 12-20: TRUSTEE (multiple fields)
        #   pMultipleTrustee (pointer) = NULL
        #   MultipleTrusteeOperation = NO_MULTIPLE_TRUSTEE (0)
        #   TrusteeForm = TRUSTEE_IS_SID (0)
        #   TrusteeType = TRUSTEE_IS_USER (1)
        ctypes.c_uint32.from_buffer(ea, 16).value = 1  # TrusteeType = TRUSTEE_IS_USER
        #   ptstrName (pointer) = user SID
        ctypes.c_void_p.from_buffer(ea, 24).value = user_sid_ptr or 0

        new_dacl = ctypes.c_void_p()
        SetEntriesInAclW = advapi32.SetEntriesInAclW
        if SetEntriesInAclW(1, ctypes.byref(ea), None, ctypes.byref(new_dacl)) != 0:
            raise OSError("SetEntriesInAclW failed")

        SetNamedSecurityInfoW(
            str(path), SE_FILE_OBJECT,
            DACL_SECURITY_INFORMATION,
            None, None, new_dacl, None,
        )
        LocalFree = kernel32.LocalFree
        if new_dacl:
            LocalFree(new_dacl)
        if sd:
            LocalFree(sd)
    except Exception as exc:
        logger.debug(
            "Windows ACL hardening failed for %s (%s); falling back to attribute-only", path, exc,
        )
        try:
            import stat as _st
            path.chmod(_st.S_IREAD | _st.S_IWRITE)
        except OSError:
            pass
