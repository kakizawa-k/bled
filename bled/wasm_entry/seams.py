"""Pre-OSS extension seams for Bled: capability namespaces, ISA/GPU discovery,
GPU bounds-safety contract, and BSL2 multi-asset manifest format.

Pure Python standard library and pure ASCII only. Does not alter default
reject-by-default Wasm import policy or baseline x86-64+SSE2 execution.
"""
import ctypes
import hashlib
import os
import platform
import struct

RESERVED_PORT_NAMESPACES = ("bled_simd.", "bled_gpu.", "bled_tensor.")
STOP_GPU_OOB = 102
STOP_GPU_PORT_DENIED = 120
BSL2_MAGIC = b"BSL2"
BSL2_SIG_LEN = 64


def is_reserved_extension_port(name):
    """Return True if import name falls under a reserved Bled accelerator namespace."""
    return any(name.startswith(p) for p in RESERVED_PORT_NAMESPACES)


def validate_port_policy(declared_ports, granted_ports, allow_ext=False):
    """Verify every declared port is explicitly granted; reject reserved extensions unless allow_ext=True.

    Returns (ok, reason_code, detail).
    """
    granted = set(granted_ports)
    for name in declared_ports:
        if is_reserved_extension_port(name) and not allow_ext:
            return False, "import.ext_disabled", name
        if name not in granted:
            return False, "port.denied", name
    return True, "ok", ""


class GpuSafetyContract(object):
    """Safety contract mirrored across Bled CPU and GPU compute backends."""

    def __init__(self, max_threads=1 << 24, max_vram_bytes=1 << 30, require_bounds_guard=True):
        self.max_threads = int(max_threads)
        self.max_vram_bytes = int(max_vram_bytes)
        self.require_bounds_guard = bool(require_bounds_guard)

    def check_launch(self, total_threads, mem_bytes):
        if total_threads <= 0 or total_threads > self.max_threads:
            return False, STOP_GPU_OOB
        if mem_bytes < 0 or mem_bytes > self.max_vram_bytes:
            return False, STOP_GPU_OOB
        return True, 0


def cpu_isa():
    """Detect x86-64 SIMD/BMI extensions at runtime without external tools."""
    info = dict(arch=platform.machine().lower(), sse42=False, avx=False, avx2=False, fma3=False, bmi2=False, avx512f=False)
    if info["arch"] not in ("amd64", "x86_64"):
        return info
    code = bytes.fromhex("53 89 C8 89 D1 0F A2 41 89 00 41 89 58 04 41 89 48 08 41 89 50 0C 5B C3")
    if os.name == "nt":
        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        k32.VirtualAlloc.restype = ctypes.c_void_p
        k32.VirtualAlloc.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.c_uint32)
        k32.VirtualProtect.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32))
        k32.VirtualFree.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_uint32)
        p = k32.VirtualAlloc(None, 4096, 0x3000, 0x04)
        if not p:
            return info
        try:
            ctypes.memmove(p, code, len(code))
            old = ctypes.c_uint32()
            if not k32.VirtualProtect(p, 4096, 0x20, ctypes.byref(old)):
                return info
            fn = ctypes.CFUNCTYPE(None, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p)(p)
            out = (ctypes.c_uint32 * 4)()
            fn(1, 0, out)
            info["sse42"] = bool(out[2] & (1 << 20))
            info["avx"] = bool(out[2] & (1 << 28))
            info["fma3"] = bool(out[2] & (1 << 12))
            fn(7, 0, out)
            info["avx2"] = bool(out[1] & (1 << 5))
            info["bmi2"] = bool(out[1] & (1 << 8))
            info["avx512f"] = bool(out[1] & (1 << 16))
        finally:
            k32.VirtualFree(p, 0, 0x8000)
    return info


def gpu_backends():
    """Probe zero-SDK GPU driver APIs available on this host."""
    res = dict(cuda_driver=None, vulkan=None, directml=False, opencl=False)
    if os.name != "nt":
        return res
    for key, dll in (("directml", "DirectML.dll"), ("opencl", "OpenCL.dll")):
        try:
            ctypes.WinDLL(dll)
            res[key] = True
        except OSError:
            pass
    try:
        cu = ctypes.WinDLL("nvcuda.dll")
        if cu.cuInit(0) == 0:
            cnt = ctypes.c_int()
            if cu.cuDeviceGetCount(ctypes.byref(cnt)) == 0 and cnt.value > 0:
                dev = ctypes.c_int()
                cu.cuDeviceGet(ctypes.byref(dev), 0)
                nm = ctypes.create_string_buffer(256)
                cu.cuDeviceGetName(nm, 256, dev)
                maj, mn = ctypes.c_int(), ctypes.c_int()
                cu.cuDeviceGetAttribute(ctypes.byref(maj), 75, dev)
                cu.cuDeviceGetAttribute(ctypes.byref(mn), 76, dev)
                res["cuda_driver"] = dict(count=cnt.value, name=nm.value.decode("ascii", "replace"), sm="%d%d" % (maj.value, mn.value))
    except OSError:
        pass
    try:
        vk = ctypes.WinDLL("vulkan-1.dll")
        ver = ctypes.c_uint32()
        if hasattr(vk, "vkEnumerateInstanceVersion") and vk.vkEnumerateInstanceVersion(ctypes.byref(ver)) == 0:
            v = ver.value
            res["vulkan"] = "%d.%d.%d" % ((v >> 22) & 0x7F, (v >> 12) & 0x3FF, v & 0xFFF)
    except OSError:
        pass
    return res


def pack_bsl2_payload(version, floor, assets):
    """Pack canonical BSL2 multi-asset manifest payload.

    assets: iterable of (kind_ascii, name_ascii, sha256_bytes_32).
    Sorted deterministically by (kind, name) before serialization.
    """
    if not (0 <= floor <= version < (1 << 64)):
        raise ValueError("floor must satisfy 0 <= floor <= version < 2^64")
    items = []
    for kind, name, digest in assets:
        kb = kind.encode("ascii")
        nb = name.encode("ascii")
        if len(digest) != 32:
            raise ValueError("asset digest must be 32-byte SHA-256")
        if len(kb) > 255 or len(nb) > 65535:
            raise ValueError("asset kind/name too long")
        items.append((kb, nb, bytes(digest)))
    items.sort(key=lambda x: (x[0], x[1]))
    out = bytearray(BSL2_MAGIC + struct.pack(">QQI", version, floor, len(items)))
    for kb, nb, digest in items:
        out += struct.pack(">BH", len(kb), len(nb)) + kb + nb + digest
    return bytes(out)


def parse_bsl2_payload(payload):
    """Parse canonical BSL2 payload -> dict(version, floor, assets=[(kind, name, sha256)]) or None."""
    if len(payload) < 24 or payload[:4] != BSL2_MAGIC:
        return None
    version, floor, count = struct.unpack_from(">QQI", payload, 4)
    pos = 24
    assets = []
    for _ in range(count):
        if pos + 3 > len(payload):
            return None
        kl, nl = struct.unpack_from(">BH", payload, pos)
        pos += 3
        if pos + kl + nl + 32 > len(payload):
            return None
        kind = payload[pos:pos + kl].decode("ascii")
        pos += kl
        name = payload[pos:pos + nl].decode("ascii")
        pos += nl
        digest = bytes(payload[pos:pos + 32])
        pos += 32
        assets.append((kind, name, digest))
    if pos != len(payload):
        return None
    return dict(version=version, floor=floor, assets=assets)


def seal_bsl2(version, floor, assets, sign_fn):
    """Create signed BSL2 seal: payload + 64-byte signature from sign_fn(payload)."""
    payload = pack_bsl2_payload(version, floor, assets)
    sig = bytes(sign_fn(payload))
    if len(sig) != BSL2_SIG_LEN:
        raise ValueError("signature must be 64 bytes")
    return payload + sig


def verify_bsl2(sealed, verify_fn, expected_assets=None, floor_min=0):
    """Verify BSL2 seal signature, anti-rollback floor, and optional expected asset blobs/digests.

    Returns (code, info_or_reason): 0 on success; 31 bad format, 33 digest mismatch, 34 bad sig, 35 floor rollback.
    """
    if len(sealed) < 24 + BSL2_SIG_LEN or sealed[:4] != BSL2_MAGIC:
        return 31, "invalid BSL2 seal shape"
    payload, sig = sealed[:-BSL2_SIG_LEN], sealed[-BSL2_SIG_LEN:]
    if not verify_fn(payload, sig):
        return 34, "signature verification failed"
    parsed = parse_bsl2_payload(payload)
    if parsed is None:
        return 31, "corrupted BSL2 payload"
    if parsed["version"] < parsed["floor"] or parsed["version"] < floor_min:
        return 35, "version %d below floor (%d / %d)" % (parsed["version"], parsed["floor"], floor_min)
    if expected_assets is not None:
        amap = {(k, n): d for k, n, d in parsed["assets"]}
        for kind, name, data_or_sha in expected_assets:
            want = data_or_sha if isinstance(data_or_sha, bytes) and len(data_or_sha) == 32 else hashlib.sha256(data_or_sha).digest()
            if amap.get((kind, name)) != want:
                return 33, "asset digest mismatch: %s:%s" % (kind, name)
    return 0, parsed
