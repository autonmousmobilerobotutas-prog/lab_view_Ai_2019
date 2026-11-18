"""Read allowlisted, packaged project resources without network access."""
import json
from importlib.resources import files


def load_json(name):
    if name not in ('vi-spec.v1.schema.json', 'add-two-numbers.v1.json', 'robot-layout-concept.v1.schema.json', 'layout_concept.v1.json'):
        raise ValueError('Unknown project resource')
    return json.loads(files(__package__).joinpath(name).read_text(encoding='utf-8'))
