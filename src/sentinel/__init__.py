"""SENTINEL: local-first toolkit for evaluating and defending LLM agents."""

import os

__version__ = "1.0.0rc1"

if os.getenv("SENTINEL_SYSTEM_TRUST") == "1":
    # Behind a TLS-inspecting corporate proxy, trust the OS certificate store (keeps
    # verification on; it does not disable it). Requires `pip install .[truststore]`.
    try:
        import truststore

        truststore.inject_into_ssl()
    except ImportError:  # optional extra not installed
        pass
