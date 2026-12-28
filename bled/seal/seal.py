# -*- coding: utf-8 -*-
"""seal.py — 判 (seal)。載せる物の束 (bundle) と共有の部品 (lib) に、公開鍵の署名 (Ed25519・RFC 8032) で判を押す道具と、手元の独立の実装での確かめ。

判 (184 byte) = 中身 (120 byte) + 署名 (64 byte)
  中身 = 'BSL1' | 版 (u64 BE) | 床 (u64 BE) | 束の SHA-256 (32) | lib の SHA-256 (32) | 式の SQL の指紋 (32) | 口の数 (u32 BE)
床 = 「この版より古い判は載せない」。判の中に持つ。実行系は、さらに、実行 file の code の即値 (trust\\FLOOR から、build が入れる) とも比べる。環境変数は見ない。
署名の鍵 (秘密) = keys\\seal.priv (32 byte の種)。押す道具 (この file の sign_store) だけが読む。実行系・build の道具・store には置かない。
**押す道具は、store の中身から、検査の全部を流し直す** (build の報告を信用しない)。落ちる口が 1 つでも在れば、押さない。
公開鍵 (trust\\seal.pub) は、実行系に埋める。署名は、公開の標準 (Ed25519・RFC 8032) で作る・確かめる (参照の実装 ed25519_ref.py。`cryptography` が在れば、押す時にそれを使う)。
製品の語を持たない。
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.dont_write_bytecode = True
from bled import messages as M  # noqa: E402
from bled.i18n import t  # noqa: E402
from bled.chain import bundle as B  # noqa: E402
from bled.chain import chain as C  # noqa: E402
from bled.seal import ed25519_ref as ED  # noqa: E402

MAGIC = b"BSL1"
PAYLOAD_LEN = 120
SEAL_LEN = PAYLOAD_LEN + 64
KEYS = ROOT / "keys"
TRUST = ROOT / "trust"


def sha(b):
    return hashlib.sha256(b).digest()


def make_payload(version, floor, bundle_sha, lib_sha, expr_sha, nmouths):
    if not (0 <= floor <= version < 1 << 64):
        raise ValueError(t("the floor %s must be between 0 and the version %s", "床 %s は、0 以上で版 %s 以下でなければならない") % (floor, version))
    return MAGIC + struct.pack(">QQ", version, floor) + bundle_sha + lib_sha + expr_sha + struct.pack(">I", nmouths)


def parse_payload(p):
    if len(p) != PAYLOAD_LEN or p[:4] != MAGIC:
        return None
    version, floor = struct.unpack_from(">QQ", p, 4)
    return dict(version=version, floor=floor, bundle_sha=p[20:52], lib_sha=p[52:84], expr_sha=p[84:116], nmouths=struct.unpack_from(">I", p, 116)[0])


def gen_keypair(key_dir=KEYS, trust_dir=TRUST, *, temporary=False):
    """試験用の鍵を作る (秘密 = 種 32 byte)。key_dir・trust_dir に書く。標準出力には出さない。"""
    seed = os.urandom(32)
    pub = ED.publickey(seed)
    try:
        Path(key_dir).mkdir(parents=True, exist_ok=True)
        Path(trust_dir).mkdir(parents=True, exist_ok=True)
    except OSError:
        raise ValueError(t("cannot make the key directory %s (is it a file, or not writable?)", "鍵の dir %s を作れない (file か、書けない場所ではないか)") % key_dir) from None
    priv = Path(key_dir) / "seal.priv"
    public = Path(trust_dir) / "seal.pub"
    if public.exists() or public.is_symlink():
        raise ValueError(t("seal.pub already exists in %s. Choose a new directory.",
                           "%s に seal.pub が既にある。新しいディレクトリを選ぶ。") % trust_dir)
    try:                                                     # 最初から 0600 で作る (作ってから絞らない)。在る鍵は、黙って上書きしない
        fd = os.open(str(priv), os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0), 0o600)
    except FileExistsError:
        raise ValueError(t("seal.priv already exists in %s: not overwritten (move it away first if you really want a new key)", "seal.priv が %s に既に在る: 上書きしない (本当に新しい鍵が要るなら、先に退避する)") % key_dir) from None
    with os.fdopen(fd, "wb") as fh:
        fh.write(seed)
    with public.open("xb") as fh:
        fh.write(pub)
    if os.name == "nt" and not temporary:  # Windows: ACL は変えない。残す鍵は置き場で守る
        print(t("note: seal.priv is the secret key. On Windows its permissions are not narrowed: keep it in a folder other users cannot read, and out of any repository.",
                "注意: seal.priv は秘密の鍵。Windows では権限を絞らない: ほかの利用者が読めない場所に置き、repository には入れない。"), file=sys.stderr)
    return pub


def sign(payload, priv_path=None, seed=None):
    seed = seed if seed is not None else Path(priv_path or KEYS / "seal.priv").read_bytes()
    if not isinstance(seed, (bytes, bytearray)) or len(seed) != 32:      # checked here, for both signing paths: the reference implementation takes any length
        raise ValueError(t("the signing key must be exactly 32 bytes (this one is %d): make a new one with `bled seal keygen`",
                           "署名の鍵は丁度 32 byte (この鍵は %d byte): `bled seal keygen` で作り直す") % (len(seed) if isinstance(seed, (bytes, bytearray)) else -1))
    try:                                                      # 任意の依存 (cryptography) が在れば、それで押す。無ければ、参照の実装 (遅い)
        from cryptography.hazmat.primitives.asymmetric import ed25519
        return ed25519.Ed25519PrivateKey.from_private_bytes(seed).sign(payload)
    except ImportError:
        return ED.sign(seed, payload)


def _ed_verify(pub, msg, sig):
    if not isinstance(pub, (bytes, bytearray)) or len(pub) != 32 or not isinstance(sig, (bytes, bytearray)) or len(sig) != 64:
        return False
    try:
        from cryptography.hazmat.primitives.asymmetric import ed25519
        from cryptography.exceptions import InvalidSignature
        try:
            ed25519.Ed25519PublicKey.from_public_bytes(bytes(pub)).verify(bytes(sig), msg)
            return True
        except InvalidSignature:
            return False
    except ImportError:
        return ED.verify(pub, msg, sig)


def verify_py(seal, pub, bundle_b=None, lib_b=None, floor_min=0):
    """手元の独立の実装 (OpenSSL) での確かめ。戻り = (0 = 載せてよい / 31・33・34・35 = 実行系と同じ終了コード, 文)。"""
    if len(seal) != SEAL_LEN or seal[:4] != MAGIC:
        return 31, t("no seal, or the seal has the wrong shape", "判が無い・形が違う")
    if not isinstance(pub, (bytes, bytearray)) or len(pub) != 32:
        return 34, t("the public key is not a valid Ed25519 key (32 bytes)", "公開鍵が Ed25519 の鍵 (32 byte) として読めない")
    try:
        sig_ok = _ed_verify(pub, seal[:PAYLOAD_LEN], seal[PAYLOAD_LEN:])
    except (ValueError, TypeError, IndexError, AssertionError):          # a public key of the wrong length or shape
        return 34, t("the public key is not a valid Ed25519 key (32 bytes)", "公開鍵が Ed25519 の鍵 (32 byte) として読めない")
    if not sig_ok:
        return 34, t("the signature does not match", "署名が合わない")
    p = parse_payload(seal[:PAYLOAD_LEN])
    if p["version"] < p["floor"] or p["version"] < floor_min:
        return 35, t("version %d is older than the floor (in the seal %d, in the executable %d)", "版 %d が床 (判の中 %d・実行 file の中 %d) より古い") % (p["version"], p["floor"], floor_min)
    if bundle_b is not None and sha(bundle_b) != p["bundle_sha"]:
        return 33, t("the bundle's SHA-256 differs from the one in the seal", "束の SHA-256 が判と違う")
    if lib_b is not None and sha(lib_b) != p["lib_sha"]:
        return 33, t("the library's SHA-256 differs from the one in the seal", "lib の SHA-256 が判と違う")
    return 0, "ok"


# ------------------------------------------------------------------ store の全部の file を覆う記録 (束と lib は判が覆う。それ以外の file は、この記録が覆う)
MANIFEST_MAGIC = b"BMF1"
SEAL_FILES = ("SEAL.bin", "MANIFEST.json", "MANIFEST.sig")          # 記録に入れない file (判と記録そのもの)


def _raw_path(p):
    """OS が名前を丸めない形の path (Windows: `\\\\?\\` の接頭辞。末尾が「.」や空白の名前も、そのまま見える)。"""
    p = os.path.abspath(str(p))
    return p if os.name != "nt" or p.startswith("\\\\?\\") else "\\\\?\\" + p


def _extra_streams(path):
    """既定でない data の流れ (Windows の `file:name`) の名前の一覧。ほかの OS では空。"""
    if os.name != "nt":
        return []
    import ctypes
    from ctypes import wintypes

    class _FSD(ctypes.Structure):
        _fields_ = [("StreamSize", ctypes.c_longlong), ("cStreamName", ctypes.c_wchar * 296)]
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.FindFirstStreamW.restype = wintypes.HANDLE
    k.FindFirstStreamW.argtypes = [wintypes.LPCWSTR, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.FindNextStreamW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
    k.FindNextStreamW.restype = wintypes.BOOL
    k.FindClose.argtypes = [wintypes.HANDLE]
    d = _FSD()
    h = k.FindFirstStreamW(path, 0, ctypes.byref(d), 0)
    if h is None or h == wintypes.HANDLE(-1).value:
        return []
    out = []
    try:
        while True:
            if d.cStreamName != "::$DATA":
                out.append(d.cStreamName)
            if not k.FindNextStreamW(h, ctypes.byref(d)):
                break
    finally:
        k.FindClose(h)
    return out


def store_files(store, snap=None):
    """store の下の物の全部 {相対 path: SHA-256 の 16 進}。file でない物は、「(…)」で始まる印のまま。snap = store_read の戻り (渡せば、置き場を読み直さない)。"""
    snap = store_read(store) if snap is None else snap
    return {k: (v if isinstance(v, str) else sha(v).hex()) for k, v in snap.items()}


def store_read(store, *, include_seal=False):
    """store の下の物の全部を、1 回だけ読む: {相対 path: 中身の bytes}。既定では判と記録そのものは除く。
    置き場の列挙は、OS の丸めを受けない形で行う (末尾が「.」の名前も載る)。file でない物は、「(…)」で始まる印で載せる:
    空の dir・link (symbolic link・junction)・hard link の file・既定でない data の流れ。印の付いた物が 1 つでも在る store には、判を押さず、封の確かめも通さない。"""
    out = {}

    def walk(d, rel):
        try:
            with os.scandir(d) as it_:
                ents = sorted(it_, key=lambda e: e.name)
        except OSError:
            out[(rel or ".") + "/"] = "(unreadable directory)"
            return
        for s in _extra_streams(d):
            out["%s/%s" % (rel or ".", s)] = "(extra data stream)"
        if not ents and rel:
            out[rel + "/"] = "(empty directory)"
        for e in ents:
            r = (rel + "/" + e.name) if rel else e.name
            try:
                st_ = e.stat(follow_symlinks=False)
                link = e.is_symlink() or bool(getattr(st_, "st_file_attributes", 0) & 0x400)      # 0x400 = reparse point (symbolic link・junction)
            except OSError:
                out[r] = "(unreadable)"
                continue
            if link:
                out[r] = "(link)"
            elif e.is_dir(follow_symlinks=False):
                walk(e.path, r)
            else:
                for s in _extra_streams(e.path):
                    out["%s%s" % (r, s)] = "(extra data stream)"
                if not stat.S_ISREG(st_.st_mode):
                    out[r] = "(not a regular file)"
                elif getattr(st_, "st_nlink", 1) > 1 or os.stat(e.path).st_nlink > 1:
                    out[r] = "(hard link)"
                elif r in SEAL_FILES and not include_seal:
                    continue
                else:
                    with open(e.path, "rb") as fh:
                        out[r] = fh.read()
    walk(_raw_path(store), "")
    return out


def store_odd(files):
    """store_files の戻りのうち、file でない物 (判を押さない・封の確かめを通さない物) の名前。"""
    return sorted(k for k, v in files.items() if isinstance(v, str) and v.startswith("("))


def manifest_bytes(store):
    return json.dumps(dict(files=store_files(store)), sort_keys=True, separators=(",", ":")).encode("utf-8")


VERIFY_FAULT = set()               # 試験用の誤り: "sig" = 記録の署名を見ない・"changed" / "missing" / "extra" = その差を見ない・"manifest" = 記録が無くても通す


def bundle_allow_off(bundle):
    """Where the allow table starts, read from the bundle itself (the part the seal covers), never from BUNDLE.json (which the seal does not cover).
    The table follows the last mouth binary (8-byte aligned) and ends with an all-zero row at the very end of the bundle. Raises ValueError when the bundle does not have that shape."""
    try:
        rows = B.parse_bundle(bundle)
    except (struct.error, IndexError):
        raise ValueError(t("the bundle has no valid route table", "束に、正しい経路の表が無い")) from None
    end = max([r[4] + r[3] for r in rows] + [32 * (len(rows) + 1)])
    off = (end + 7) // 8 * 8
    tail = bundle[off:]
    if len(tail) < 8 or len(tail) % 8 or tail[-8:] != bytes(8) or any(tail[i:i + 8] == bytes(8) for i in range(0, len(tail) - 8, 8)):
        raise ValueError(t("the bundle's allow table is not where the route table says it is", "束の許可の表が、経路の表の言う所に無い"))
    return off


def verify_store(store, pub, floor_min=0):
    """store の全部を確かめる。判 (束・lib) + 記録の署名 + store の全部の file が、封の時と同じ (書き換え・足した file・消した file を見つける)。
    戻り = (0 = 合う / 31・33・34・35 = verify_py と同じ / 36 = store の file が封の後で変わった, 文)。"""
    return read_verified_store(store, pub, floor_min)[:2]


def read_verified_store(store, pub, floor_min=0):
    """Return (code, reason, snapshot). Only a successful check returns bytes for execution."""
    try:
        snap = store_read(store, include_seal=True)
    except (OSError, RecursionError):
        return 36, t("cannot read the store", "store が読めない"), None
    odd = store_odd(snap)
    if odd:
        return 36, t("the store contains an unreadable or unsupported entry: %s",
                     "store に読めない物か扱えない物が在る: %s") % odd[:3], None
    seal = snap.pop("SEAL.bin", None)
    manifest = snap.pop("MANIFEST.json", None)
    signature = snap.pop("MANIFEST.sig", None)
    code, why = _verify_snapshot(store, pub, floor_min, snap, seal, manifest, signature)
    return code, why, snap if not code else None


def _verify_snapshot(st, pub, floor_min, snap, seal, mj, sig):
    missing = [k for k in ("BUNDLE.bin", "lib.blex") if k not in snap]
    if seal is None or missing:
        return 31, t("the store is not sealed or is incomplete (cannot read %s): run `bled seal sign` on a store that `bled chain build` finished without NG lines",
                     "store に封が無いか、揃っていない (%s が読めない): `bled chain build` が NG 無しで終わった store に `bled seal sign` を流す") % ("SEAL.bin" if seal is None else missing[0])
    code, why = verify_py(seal, pub, snap["BUNDLE.bin"], snap["lib.blex"], floor_min)
    if code:
        return code, why
    if mj is None or sig is None:
        return (0, "ok") if "manifest" in VERIFY_FAULT else (36, t("the seal manifest is missing: seal again", "封の記録 (MANIFEST) が無い (押し直す)"))
    if "sig" not in VERIFY_FAULT and (len(sig) != 64 or not _ed_verify(pub, MANIFEST_MAGIC + sha(seal) + mj, sig)):
        return 34, t("the signature of the seal manifest does not match", "封の記録の署名が合わない")
    try:
        want = json.loads(mj.decode("utf-8"))["files"]
        have = store_files(st, snap)
    except (ValueError, KeyError, TypeError, OSError):
        return 36, t("the seal manifest cannot be read", "封の記録が読めない")
    changed = [] if "changed" in VERIFY_FAULT else sorted(k for k in want if k in have and have[k] != want[k])
    missing = [] if "missing" in VERIFY_FAULT else sorted(k for k in want if k not in have)
    extra = [] if "extra" in VERIFY_FAULT else sorted(k for k in have if k not in want)
    if changed or missing or extra:
        return 36, t("store files changed after the seal: changed %s, missing %s, added %s", "store の file が封の後で変わった: 書き換え %s・消えた %s・足された %s") % (changed[:3], missing[:3], extra[:3])
    # (束と store の口の 1 対 1 は、判を押す時に、1 対 1 の表と、束の読み戻しが見た。判の後は、束は判が・store.pack は記録が覆うので、ここでは見直さない)
    try:                                                      # 判の中の、式の SQL の指紋 (expr_sha) は、置き場の契約から計算し直した物と同じ事 (判そのものが、式の文を覆う)
        items, _sh, _lb = read_store(st, snap)
        same = expr_fingerprint(items) == parse_payload(seal[:PAYLOAD_LEN])["expr_sha"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError):
        same = False
    if not same:
        return 36, t("the expressions (SQL) of the contracts in the store are not the ones the seal was made for: seal again", "store の契約の式 (SQL) が、判を押した時の物と違う (押し直す)")
    return 0, "ok"


# ------------------------------------------------------------------ store → 束 (押す道具と build が、同じ関数を使う)
def _read_snap(snap):
    """read_store と同じ物を、store_read の戻り (置き場を 1 回だけ読んだ byte) から作る。"""
    def get(rel):
        v = snap.get(rel)
        return v if isinstance(v, (bytes, bytearray)) else None

    def js(rel):
        return json.loads(snap[rel].decode("utf-8"))
    items = []
    if get("store.pack.json") is not None:
        d = js("store.pack.json")
        for m in d["mouths"]:
            items.append(dict(op=m["name"], contract=m["contract"], figure=m["figure"], raw=bytes.fromhex(m["raw"]), names=d["names"][m["names"]], exprno=m["exprno"]))
    for rel in sorted(k for k in snap if k.startswith("mouths/") and k.endswith(".blex") and k.count("/") == 1 and get(k) is not None):       # 前の形 (口ごとの file)
        name = rel[len("mouths/"):-len(".blex")]
        items.append(dict(op=name, contract=js("contracts/%s.contract.json" % name), figure=js("contracts/%s.figure.json" % name),
                          raw=bytes(snap[rel]), names=js("contracts/%s.names.json" % name), exprno=js("contracts/%s.exprno.json" % name)))
    shared = [(k[len("shared/"):-len(".blex")], bytes(snap[k])) for k in sorted(snap) if k.startswith("shared/") and k.endswith(".blex") and k.count("/") == 1 and get(k) is not None]
    return items, shared, bytes(snap["lib.blex"])


def read_store(store, snap=None):
    if snap is not None:
        return _read_snap(snap)
    store = Path(store)
    items = []
    pk = store / "store.pack.json"
    if pk.exists():
        d = json.loads(pk.read_text(encoding="utf-8"))
        for m in d["mouths"]:
            items.append(dict(op=m["name"], contract=m["contract"], figure=m["figure"], raw=bytes.fromhex(m["raw"]), names=d["names"][m["names"]], exprno=m["exprno"]))
    for f in sorted((store / "mouths").glob("*.blex")) if (store / "mouths").exists() else []:        # 前の形 (口ごとの file)
        name = f.stem
        c = json.loads((store / "contracts" / ("%s.contract.json" % name)).read_text(encoding="utf-8"))
        items.append(dict(op=name, contract=c, figure=json.loads((store / "contracts" / ("%s.figure.json" % name)).read_text(encoding="utf-8")),
                          raw=f.read_bytes(), names=json.loads((store / "contracts" / ("%s.names.json" % name)).read_text(encoding="utf-8")),
                          exprno=json.loads((store / "contracts" / ("%s.exprno.json" % name)).read_text(encoding="utf-8"))))
    shared = [(f.stem, f.read_bytes()) for f in sorted((store / "shared").glob("*.blex"))] if (store / "shared").exists() else []
    lib = (store / "lib.blex").read_bytes()
    return items, shared, lib


def store_to_bundle(items, shared, ctx):
    """items = 検査を通った口。契約から、経路の表と許可の表を作り、束にする。戻り = (束, 情報)。共有の口の式は、共通の式だけ。"""
    from bled.chain import onemap as ONEMAP
    if shared and C.gate_on("shared"):
        # 契約を持たない binary (store\shared の物) は、束に入れない: 今の正本から出し直して比べる事が出来ない
        raise ValueError(t("a binary without a contract (shared mouth %s) cannot enter a bundle: nothing can re-emit it from a source [fix: remove the store's shared directory; every mouth needs a contract and a flow]",
                           "契約を持たない binary (共有の口 %s) は、束に入らない: 正本から出し直して比べられない [直し方: store の shared の dir を消す。口は、どれも契約と流れが要る]") % (shared[0][0],))
    cl = ONEMAP.clashes(items) if C.gate_on("seal_onemap") else {}   # 束に入る口は、必ず、1 対 1 の対応の表を通る (束を作る時と同じ関数。ここを通らずに束は出来ない)
    if cl:
        raise ValueError(sorted(cl.items())[0][1][0])
    blobs, entries, allow = {}, [], b""
    for it in sorted(items, key=lambda x: C.mouth_id(x["raw"])):
        mid = C.mouth_id(it["raw"])
        nm = "m%08x" % mid
        blobs[nm] = (mid, it["raw"])
        entries.append((it["contract"], nm))
        allow += C.allow_rows(mid, C.derive_allow(it["contract"], it["exprno"], ctx.common))
    rows = B.route_rows(entries)
    bund, info = B.make_bundle(blobs, rows, allow)
    info["nmouths"] = len(items)
    return bund, info


def expr_fingerprint(items):
    """DB に入れる式の SQL (契約の式の sql・並びは key 順) の指紋。DB に入れる道具が、同じ計算をして確かめる。"""
    h = hashlib.sha256()
    for it in sorted(items, key=lambda x: C.mouth_id(x["raw"])):
        for e in sorted(it["contract"]["exprs"], key=lambda x: x["key"]):
            h.update(json.dumps([it["contract"]["id"], e["key"], e["sql"], [a.get("name") for a in e["args"]]], ensure_ascii=False, sort_keys=True).encode("utf-8"))
    return h.digest()


def sign_store(store, version, floor, priv_path=None, ctx=None, admit_fn=None, budget=None):
    """(下の本体を呼ぶ。読めない・形が違う store は、例外でなく、押さない理由にする)"""
    try:
        return _sign_store(store, version, floor, priv_path, ctx, admit_fn, budget)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as exc:
        return dict(ok=False, why=t("cannot read the store or the key (%s): check the paths, and that `bled chain build` finished and `bled seal keygen` made the key", "store か鍵が読めない・形が違う (%s): path と、`bled chain build` が終わっている事・`bled seal keygen` で鍵が出来ている事を確かめる") % type(exc).__name__)


def sign_trial_store(store, ctx):
    """Sign a local trial with a fresh key. Only the public key leaves this function."""
    seed = os.urandom(32)
    result = _sign_store(store, 1, 1, ctx=ctx, seed=seed)
    if not result["ok"]:
        raise ValueError(result["why"])
    return ED.publickey(seed)


def _sign_store(store, version, floor, priv_path=None, ctx=None, admit_fn=None, budget=None, *, seed=None):
    """store の中身を読み、**検査の全部を流し直して**、全部通った時だけ判を押す。戻り = dict(ok, why, seal, bundle)。
    押した時は store\\SEAL.bin・store\\BUNDLE.bin を書く。"""
    ctx = ctx or C.Ctx()
    adm = admit_fn or C.admit
    if not (isinstance(version, int) and isinstance(floor, int) and 0 <= floor <= version < 1 << 64):
        return dict(ok=False, why=t("the floor (%s) must be between 0 and the version (%s): a seal is never older than its own floor", "床 (%s) は、0 以上で版 (%s) 以下でなければならない: 判は、自分の床より古くならない") % (floor, version))
    st0 = Path(store)
    need = [n for n in ("store.pack.json", "lib.blex") if not (st0 / n).is_file() and not (n == "store.pack.json" and (st0 / "mouths").is_dir())]
    if need:                                                  # `chain build` stopped before it wrote the store (a refused mouth or figure): say so, not a file error
        return dict(ok=False, why=t("there is no built bundle in %s (missing: %s): `bled chain build` has not finished; run it until it prints no NG line, then seal",
                                    "%s に、組み上がった束が無い (無い file: %s): `bled chain build` が終わっていない。NG の行が出なくなるまで流してから、封をする") % (st0, ", ".join(need)))
    snap = C.timed("seal_read_store", lambda: store_read(store))     # 置き場の全部の file を、ここで 1 回だけ読む。下の検査・束・封の記録の hash は、全部、この同じ byte から作る (file を 2 回読まない)
    odd = store_odd(snap) if C.gate_on("store_odd") else []
    if odd:                                                   # 封が覆わない物 (空の dir・link・hard link・既定でない data の流れ) が在る置き場には、判を押さない
        return dict(ok=False, why=t("the store holds things a seal does not cover (empty directory, link, hard link, extra data stream): %s [fix: remove them, or build the store again into a new directory]",
                                    "store に、封が覆わない物が在る (空の dir・link・hard link・既定でない data の流れ): %s [直し方: それを消すか、新しい dir に束を作り直す]") % odd[:3])
    items, shared, lib = read_store(store, snap)
    lst, lmsg = C.lib_check(lib) if C.gate_on("seal_lib") else (C.OK, "")      # 共有の部品も、今の package から作り直した物と 1 byte も違わない時だけ、判を押す (口の出し直しの一致と同じ作り)
    if lst != C.OK:
        return dict(ok=False, why=lmsg)
    from bled.chain import onemap as ONEMAP                  # (1 対 1 の対応の表は、store_to_bundle の中で、必ず通る)
    bad = []
    from bled.figures import whole                          # 全体の図が無い束には、封をしない: store の中の図 (build が写す) を、契約の全部に当て直す
    wst, wlines = whole.check_dir(Path(store) / "figures", [it["contract"] for it in items], files={k[len("figures/"):]: v for k, v in snap.items() if k.startswith("figures/") and not isinstance(v, str)})
    if wst != "ok":
        ng = [x for x in wlines if not x.startswith("OK")]
        why = t("the whole-figure check does not pass for the contracts in this store (figures missing, broken, or not fitting): ", "全体の図の検査が通らない (図が無い・形が違う・契約と合わない): ") + " | ".join(M.say(x) for x in ng[:2]) + ((" (+%d more)" % (len(ng) - 2)) if len(ng) > 2 else "")
        if any("R1_op_has_contract" in x for x in ng):          # a mouth that `chain build` refused is not in the store: its operation then has no contract here
            why += t(" -- if `bled chain build` refused a mouth, fix that first: a refused mouth is not in the store", " -- `bled chain build` が口を断っていたら、先にそれを直す (断られた口は store に入らない)")
        return dict(ok=False, why=why)

    def recheck():
        for it in items:
            r = adm(it, ctx, budget=budget)
            if not r["ok"]:
                bad.append((it["op"], [(n, st, M.localize_stage(m)[:120]) for n, st, m in r["stages"] if st != C.OK]))
    if C.gate_on("seal_recheck"):
        C.timed("seal_recheck_total", recheck)
    if bad:
        return dict(ok=False, why=t("a mouth does not pass the checks: %s", "検査を通らない口が在る: %s") % bad[:3])
    try:
        bund, info = C.timed("seal_bundle", lambda: store_to_bundle(items, shared, ctx))
    except ValueError as exc:
        return dict(ok=False, why=str(exc))
    be = ONEMAP.bundle_errors(bund, items) if C.gate_on("readback") else []      # 束から読み戻した表 (行と blob) が、通った口の集まりと同じ時だけ、判を押す
    if be:
        return dict(ok=False, why=t("the bundle read back is not the set of admitted mouths: %s", "束から読み戻した表が、通った口の集まりと違う: %s") % "; ".join(be[:3]))
    # 終わりに: 置き場の今の中身が、最初に読んだ byte と同じ事。検査の最中に書き換えられた置き場には、判を押さない (検査した物と、封の記録が覆う物が、同じ byte である事)
    if C.gate_on("seal_snapshot") and store_read(store) != snap:
        return dict(ok=False, why=t("the store changed while it was being sealed (a file was written, added or removed after the sealing tool read it): nothing is sealed [fix: make sure nothing else writes to the store, then seal again]",
                                    "封を押している最中に、store が変わった (読んだ後で、file が書かれた・足された・消えた): 判を押さない [直し方: ほかの物が store に書かない様にして、押し直す]"))
    bund_sha = sha(bund)
    priv_seed = seed if seed is not None else Path(priv_path or KEYS / "seal.priv").read_bytes()
    payload = C.timed("seal_payload", lambda: make_payload(version, floor, bund_sha, sha(lib), expr_fingerprint(items), info["nmouths"]))
    seal = payload + C.timed("seal_sign", lambda: sign(payload, seed=priv_seed))
    store = Path(store)
    bj = json.dumps(dict(allow_off=info["allow_off"], nmouths=info["nmouths"], nroutes=info["nroutes"], blob_off=info["blob_off"], bundle_sha256=bund_sha.hex(), version=version, floor=floor)).encode("utf-8")
    (store / "BUNDLE.bin").write_bytes(bund)
    (store / "BUNDLE.json").write_bytes(bj)
    (store / "SEAL.bin").write_bytes(seal)
    files = store_files(store, snap)                        # 封の記録: 最初に読んだ byte の hash (置き場を読み直さない) + 今ここで書いた束の 2 file
    files["BUNDLE.bin"], files["BUNDLE.json"] = bund_sha.hex(), sha(bj).hex()
    mj = json.dumps(dict(files=files), sort_keys=True, separators=(",", ":")).encode("utf-8")      # store の他の file (契約・流れ・路の表・許可の表 …) を、同じ鍵の署名で覆う
    (store / "MANIFEST.json").write_bytes(mj)
    (store / "MANIFEST.sig").write_bytes(sign(MANIFEST_MAGIC + sha(seal) + mj, seed=priv_seed))
    info["declared_not_enforced"] = whole.not_enforced(store / "figures", files={k[len("figures/"):]: v for k, v in snap.items() if k.startswith("figures/") and not isinstance(v, str)})
    return dict(ok=True, why="", seal=seal, bundle=bund, info=info)


def sign_bsl2(version, floor, assets, priv_path=None, seed=None):
    """BSL2 multi-asset Ed25519 seal (units, AI model weights, GPU PTX/SPIR-V kernels, manifests).

    assets: iterable of (kind_ascii, name_ascii, bytes_or_32B_sha256).
    """
    from bled.wasm_entry import seams as _S
    norm = [(k, n, d if isinstance(d, bytes) and len(d) == 32 else sha(d)) for k, n, d in assets]
    return _S.seal_bsl2(version, floor, norm, lambda p: sign(p, priv_path=priv_path, seed=seed))


def verify_bsl2_py(sealed, pub, expected_assets=None, floor_min=0):
    """Verify a BSL2 multi-asset Ed25519 seal. Returns (code, info_or_reason) with 0/31/33/34/35."""
    from bled.wasm_entry import seams as _S
    def _ver(payload, sig):
        try:
            return _ed_verify(pub, payload, sig)
        except (ValueError, TypeError, IndexError, AssertionError):
            return False
    return _S.verify_bsl2(sealed, _ver, expected_assets=expected_assets, floor_min=floor_min)
