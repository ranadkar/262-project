import inspect
import torch
from scripts.engine import Engine

def test_revised_default_precision_and_deadline():
    args=inspect.signature(Engine.__init__).parameters
    assert args['dtype'].default==torch.float32
    assert args['timeout'].default==90

def test_near_tie_rule_is_strict_and_only_one_is_allowed():
    from scripts.gates import pair_passes
    assert pair_passes(True,0.001,None,0,True)
    assert not pair_passes(True,0.0101,None,0,True)
    assert pair_passes(False,0.001,0.009,0,True)
    assert not pair_passes(False,0.001,0.010,0,True)
    assert not pair_passes(False,0.001,0.009,1,True)
    assert not pair_passes(False,0.001,0.02,0,True)
    assert not pair_passes(False,0.0,0.0,0,True)
