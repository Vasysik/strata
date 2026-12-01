from pathlib import Path
root = Path(__file__).resolve().parents[1] / 'prototype'
for name in ['index.html','game.js','standalone.html','core/Cargo.toml','core/src/lib.rs','README.md']:
    path = root / name
    assert path.is_file() and path.stat().st_size > 0, name
js = (root/'game.js').read_text()
html = (root/'index.html').read_text()
assert 'game.js' in html
assert 'RTCPeerConnection' in js
assert 'BroadcastChannel' in js
assert 'ground_height' in js
print('Baseline files and expected entrypoints present; not a runtime test.')
