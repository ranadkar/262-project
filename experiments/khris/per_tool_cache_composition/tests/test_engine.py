import torch
from scripts.engine import compile_layout, link_layout, recompute_indices

def test_masks_use_indices_and_block_all_stale_copies():
    segments=[0,0,1,1,2,2,3,3]
    mask,pos=compile_layout(segments,'D',torch.float32,'cpu')
    assert pos.tolist()==[0,1,2,3,2,3]
    assert mask[0,0,4,1]==0 and torch.isneginf(mask[0,0,4,3])
    assert mask[0,0,5,4]==0 and torch.isneginf(mask[0,0,4,5])
    R=recompute_indices(segments,1)
    assert R==[4]
    m,blocked,new=link_layout(segments,R,torch.float32,'cpu')
    assert new==[4,6,7]
    assert blocked.tolist()==[False,False,False,False,True,False,False,False,False]
    assert torch.isneginf(m[0,0,:,4]).all()
    assert torch.isneginf(m[0,0,0,5])
    assert m[0,0,1,5]==0 and m[0,0,1,6]==0
    assert torch.isneginf(m[0,0,0,7])

def test_full_recompute_excludes_prefix():
    assert recompute_indices([0,0,1,1,2,2,3],None)==[2,3,4,5]
    assert recompute_indices([0,0,1,1,2,2,3],16)==[4,5]
