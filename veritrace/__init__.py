"""VeriTrace — auditable multi-agent retrieval for infrastructure decisions.

Every answer carries citations. Every agent decision is written to a
SHA-256 hash-chained audit log, so any run can be replayed and verified
after the fact. Zero third-party dependencies: Python 3.10+ standard
library only.
"""

__version__ = "1.0.0"
__all__ = ["__version__"]
