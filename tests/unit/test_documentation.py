"""
Keep documented arguments aligned with the public module interfaces.
"""

import ast
from pathlib import Path
import runpy

import pytest
import yaml
from ansible.module_utils import basic
from ansible_collections.netauto.fortiportal.plugins.doc_fragments.connection import (
    ModuleDocFragment,
)

ROOT = Path(__file__).resolve().parents[2]


class CapturedSpec(BaseException):
    def __init__(self, spec):
        self.spec = spec


@pytest.mark.parametrize(
    "path", sorted((ROOT / "plugins/modules").glob("*.py")), ids=lambda p: p.stem
)
def test_documentation_matches_argument_spec(monkeypatch, path):
    def capture(*, argument_spec, **kwargs):
        raise CapturedSpec(argument_spec)

    monkeypatch.setattr(basic, "AnsibleModule", capture)
    with pytest.raises(CapturedSpec) as captured:
        runpy.run_path(str(path), run_name="__main__")
    tree = ast.parse(path.read_text())
    doc = next(
        ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id == "DOCUMENTATION"
    )
    options = dict(
        yaml.safe_load(ModuleDocFragment.DOCUMENTATION)["options"],
        **(yaml.safe_load(doc).get("options") or {})
    )
    spec = captured.value.spec
    assert set(spec) == set(options)
    for name, argument in spec.items():
        documented = options[name]
        for field in ("type", "default", "choices", "elements"):
            if field in argument:
                assert documented.get(field) == argument[field], (name, field)
        assert documented.get("required", False) == argument.get(
            "required", False
        ), name
    assert "fortiportal_bearer_token" not in spec
    assert spec["fortiportal_password"]["no_log"]
