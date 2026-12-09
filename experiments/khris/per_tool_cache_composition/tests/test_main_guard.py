import pytest
from scripts.runner import authorize_main

def test_main_refuses_incomplete_or_stale_gates():
    hashes={'items_sha256':'i','spec_sha256':'s','engine_sha256':'e','environment_sha256':'v'}
    suite={'status':'passed','gates':{f'I{i}':'passed' for i in range(6)},**hashes}
    authorize_main(suite,hashes)
    for key in hashes:
        changed={**hashes,key:'changed'}
        with pytest.raises(RuntimeError): authorize_main(suite,changed)
    for gate in suite['gates']:
        changed={**suite,'gates':{**suite['gates'],gate:'pending'}}
        with pytest.raises(RuntimeError): authorize_main(changed,hashes)

def test_analysis_refuses_mixed_or_stale_result_provenance():
    from scripts.runner import authorize_results
    hashes={'items_sha256':'i','source_sha256':'code'}
    suite={'status':'passed','gates':{f'I{i}':'passed' for i in range(6)},**hashes}
    authorize_results([{'provenance':hashes}],suite,hashes)
    with pytest.raises(RuntimeError): authorize_results([{'provenance':{**hashes,'source_sha256':'old_scorer'}}],suite,hashes)
