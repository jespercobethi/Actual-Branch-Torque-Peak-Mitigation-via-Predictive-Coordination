"""Store held requests and reproducible applied currents without duplicate samples."""
import hashlib
from pathlib import Path

import numpy as np

from g4_native_queue_runner_v3 import check_sources, source


def float64_digest(values):
    return hashlib.sha256(np.asarray(values, dtype="<f8", order="C").tobytes()).hexdigest()


def save_array(path, values):
    with Path(path).open("xb") as stream:
        np.save(stream, np.asarray(values, dtype="<f8"), allow_pickle=False)
    return source(path)


def held_requests(nodes, samples, updates):
    return np.repeat(nodes, updates, axis=0)[:samples]


def retain(folder, requested, applied, capacity, updates=10):
    folder = Path(folder)
    count = len(requested)
    assert requested.shape == applied.shape == (count,3)
    assert capacity.ndim == 2 and len(capacity) >= count and capacity.shape[1] == 3
    assert updates == 10 and np.all(np.isfinite(capacity[:count])) and np.all(capacity[:count] >= 0)
    truth = capacity[:count]
    blocks = requested[::updates]
    reconstructed = held_requests(blocks,count,updates)
    saturated = np.clip(reconstructed,-truth,truth)
    expected = dict(requested=float64_digest(requested), applied=float64_digest(applied),
                    capacity=float64_digest(truth))
    repeatable = float64_digest(reconstructed) == expected["requested"] and float64_digest(saturated) == expected["applied"]
    if repeatable:
        payload = {"requested_outer_hold":save_array(folder/"current_requested_1ms.npy",blocks)}
    else:
        payload = {"current_requested":save_array(folder/"current_requested.npy",requested),
                   "current_applied":save_array(folder/"current_applied.npy",applied)}
    binding = dict(schema="H22_F64_CURRENT_TRACE_V1", mode="hold_and_apply_original_capacity" if repeatable else "explicit",
                   samples=count, outer_ratio=updates, byte_digests=expected)
    return payload,binding


def recover(payload, binding, capacity):
    assert binding["schema"] == "H22_F64_CURRENT_TRACE_V1"
    samples = binding["samples"]
    ratio = binding["outer_ratio"]
    cap = capacity[:samples]
    expected = binding["byte_digests"]
    assert len(cap) == samples and float64_digest(cap) == expected["capacity"]
    compact = binding["mode"] == "hold_and_apply_original_capacity"
    keys = ("requested_outer_hold",) if compact else ("current_requested","current_applied")
    check_sources(payload[k] for k in keys)
    values = [np.load(payload[k]["path"], allow_pickle=False) for k in keys]
    if compact:
        q = held_requests(values[0],samples,ratio)
        i = np.clip(q,-cap,cap)
    else:
        q,i = values
    assert q.shape == i.shape == (samples,3)
    assert float64_digest(q) == expected["requested"] and float64_digest(i) == expected["applied"]
    return q,i
