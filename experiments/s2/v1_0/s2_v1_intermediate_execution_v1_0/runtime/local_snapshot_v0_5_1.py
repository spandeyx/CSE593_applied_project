"""Resolve the exact pinned local HF snapshot without requiring repository docs."""
import json
import re
from pathlib import Path

def local_snapshot(cache_dir, config):
    model_id, revision = config['model_id'], config['revision']
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise RuntimeError('Expected an exact 40-character commit revision')
    if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', model_id):
        raise RuntimeError('Unexpected model identifier')
    path = Path(cache_dir).expanduser().absolute() / ('models--' + model_id.replace('/', '--')) / 'snapshots' / revision
    if not path.is_dir():
        raise RuntimeError(f'Pinned snapshot directory not found: {path}')
    def check(name):
        f = path / name
        if not f.is_file() or f.stat().st_size == 0:
            raise RuntimeError(f'Missing, empty, or broken-link model file: {f}')
    for name in ('config.json', 'tokenizer_config.json'):
        check(name)
    index = path / 'model.safetensors.index.json'
    if index.exists() or index.is_symlink():
        check(index.name)
        weights = set(json.loads(index.read_text())['weight_map'].values())
        if not weights:
            raise RuntimeError('Empty model weight map')
        for name in sorted(weights):
            if Path(name).name != name or not name.endswith('.safetensors'):
                raise RuntimeError(f'Unexpected weight shard name: {name}')
            check(name)
    else:
        check('model.safetensors')
    return path
