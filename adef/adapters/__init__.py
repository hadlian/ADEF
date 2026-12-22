"""Importing this package registers every adapter with adef.core.registry
(each submodule calls register() at import time). This is the only place
that names every adapter module; anything that wants generic dispatch
(adef.core.registry.for_path / adapters()) imports this package once and
never imports a specific adapter module itself - see run_slice.py.
"""
from __future__ import annotations

from adef.adapters import (  # noqa: F401  (imported for registration side effect)
    gm_e92_adapter,
    haltech_definition_adapter,
    haltech_nsp_adapter,
    haltech_nsp_listbox_adapter,
    haltech_nsp_scalar_adapter,
    hp_tuners_htt_adapter,
    maxxecu_adapter,
    motec_e35_adapter,
    motec_m1_adapter,
    motec_pdm_adapter,
    synthetic_adapter,
)
