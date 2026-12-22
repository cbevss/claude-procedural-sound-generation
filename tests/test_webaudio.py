"""The JavaScript renderer: syntax and shared generator with Node, sample parity with Chrome."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import uispec
from conftest import ROOT

NODE = shutil.which("node")
EXAMPLE = ROOT / "examples" / "intermediate"
MODULE = ROOT / "scripts" / "webaudio" / "ui-sounds.mjs"


def node_at_least(major):
    if not NODE:
        return False
    version = subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout
    return int(version.strip().lstrip("v").split(".")[0]) >= major


@pytest.mark.skipif(not node_at_least(18), reason="Node.js 18 or newer not on PATH")
def test_javascript_noise_generator_matches_python():
    code = (f"import({json.dumps(MODULE.as_uri())}).then(m => "
            "console.log(JSON.stringify(Array.from(m.xorshift32(11, 64)))))")
    done = subprocess.run([NODE, "-e", code], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert np.allclose(json.loads(done.stdout), uispec.xorshift32(11, 64), atol=1e-7)


@pytest.mark.skipif(not node_at_least(18), reason="Node.js 18 or newer not on PATH")
@pytest.mark.parametrize("script", ["render_offline.mjs", "demo_check.mjs"])
def test_node_scripts_help(script):
    done = subprocess.run([NODE, str(EXAMPLE / script), "--help"], capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


@pytest.mark.skipif(not node_at_least(18) or not (EXAMPLE / "node_modules" / "playwright-core").is_dir(),
                    reason="run npm install in examples/intermediate (needs Node.js and Chrome)")
def test_offline_audio_context_matches_numpy(tmp_path):
    done = subprocess.run([NODE, str(EXAMPLE / "render_offline.mjs"), "--out", str(tmp_path)],
                          capture_output=True, text=True, timeout=180)
    if "Chromium distribution 'chrome' is not found" in done.stderr:
        pytest.skip("Google Chrome is not installed")
    assert done.returncode == 0, done.stderr
    import importlib.util
    spec = importlib.util.spec_from_file_location("compare", EXAMPLE / "compare.py")
    compare = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(compare)
    for row in compare.compare(uispec.load(ROOT / "templates" / "ui-sounds.json"), tmp_path):
        assert row["max_error_db_re_peak"] < -60, row
