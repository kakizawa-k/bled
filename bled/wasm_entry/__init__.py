"""Common entry for inherited code: binary module -> verified unit.

lower() translates a module of the accepted profile, pack()/unpack() write and
read the unit file, verify() checks a unit before execution, VM runs it for
reference.
"""
from .core import Reject, Unit, VM, check_profile, lower, pack, unpack, verify  # noqa: F401
