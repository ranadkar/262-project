from scripts.analysis import paired, bootstrap_retention, fidelity

def test_paired_exact_and_rescues():
    a=[True,True,False,False]; x=[True,False,True,False]
    r=paired(a,x)
    assert r['retention']==.5 and r['base_n']==2 and r['rescues']==1
    assert r['mcnemar_p']==1.0 and r['losses']==1
    assert bootstrap_retention([True]*5)==[1.0,1.0]
    assert bootstrap_retention([])==[None,None]

def test_fidelity_uses_common_A_support():
    a={'first_top1':1,'first_top20':[{'token':1,'logprob':-1.0},{'token':2,'logprob':-2.0}]}
    x={'first_top1':1,'logprobs_on_A_top20':[-1.0,-2.0]}
    agreement,kl=fidelity(a,x)
    assert agreement and abs(kl)<1e-12
