"""G2 agent v2: validate EACH native time axis before the frozen metric extractor.

The existing extractor is reused without modification. Native arrays must have
identical complete axes, so its interpolation cannot conceal a missing tail.
Each (setup, stop) export gets a new directory and is never overwritten.
"""
from g2_common import *
from g2_transient_post import extract
import hashlib
import numpy as np
from types import SimpleNamespace


class CheckedPost:
    def __init__(self, post, stop):
        self.post, self.stop = post, stop
        self.axes = []
        self.reference = None

    def __getattr__(self, name):
        return getattr(self.post, name)

    def get_solution_data(self, *args, **kwargs):
        result = self.post.get_solution_data(*args, **kwargs)
        if not result:
            return result
        quantity = kwargs.get('expressions', args[0] if args else None)
        assert isinstance(quantity, str), quantity
        xx, yy = result.get_expression_data(quantity, convert_to_SI=True)
        xx, yy = np.asarray(xx).ravel(), np.asarray(yy).ravel()
        assert len(xx) == len(yy) > 4 and np.isfinite(xx).all() and np.isfinite(yy).all(), quantity
        assert np.all(np.diff(xx) > 0), quantity
        assert xx[0] <= 1e-9 and abs(xx[-1] - self.stop) < 1e-8, (quantity, xx[[0, -1]], self.stop)
        if self.reference is None:
            self.reference = xx
        assert len(xx) == len(self.reference) and np.max(np.abs(xx - self.reference)) < 1e-12, quantity
        self.axes.append(dict(quantity=quantity, first_s=float(xx[0]), last_s=float(xx[-1]), count=len(xx),
                              complete_analysis_window=True, same_complete_axis=True,
                              time_array_sha256=hashlib.sha256(np.asarray(xx, dtype='<f8').tobytes()).hexdigest(),
                              value_array_sha256=hashlib.sha256(np.asarray(yy, dtype='<f8').tobytes()).hexdigest()))
        return result


def extract_checked(app, setup, temperature, current, stop, folder, logical_name=None):
    folder = Path(folder)
    unique = folder / f'{logical_name or setup}_stop_{round(stop * 1000000):09d}us'
    unique.mkdir(parents=True, exist_ok=False)
    post = CheckedPost(app.post, stop)
    row = extract(SimpleNamespace(post=post), setup, temperature, current, stop, unique)
    waveform = unique / (setup + '_waveforms.csv')
    assert waveform.is_file()
    axes_path = unique / 'native_quantity_axes.json'
    write(axes_path, dict(utc=utc(), setup=setup, stop_s=stop, all_pass=True,
                          each_quantity_original_axis_checked=True, no_incomplete_axis_interpolation=True,
                          axes=post.axes, waveform_csv=str(waveform), waveform_sha256=sha(waveform)))
    row.update(name=logical_name or setup, setup=setup, waveform_csv=str(waveform),
               waveform_sha256=sha(waveform), native_axes_file=str(axes_path),
               native_axes_sha256=sha(axes_path), native_axes_complete=True,
               original_time_axes_all_identical=True, quantity_axis_checks=post.axes)
    return row
