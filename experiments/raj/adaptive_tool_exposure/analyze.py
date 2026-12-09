"""Task-paired analysis and figures for the completed official-task experiment."""
from __future__ import annotations

import csv
import ast
import hashlib
import json
import os
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from jsonschema import Draft202012Validator

from exposure import STRATEGIES, stable
from run import ROOT, COLLECTION, SEED, PACK_DIR, prefix_violations, save, load_pack

LABELS = {"name_masked_approx": "Name approximation", "full_schema": "Full schemas", "adaptive": "Adaptive"}
COLORS = {"name_masked_approx": "#52677e", "full_schema": "#b46b35", "adaptive": "#168c85"}


def semantic_argument_checks(episode):
    """Offline consistency with preceding tool observations, never labels."""
    observed, mismatches = {}, []
    fields = {"verifyBusinessRegistration": ("registration_number", "business_registration_state", "license_number"),
              "verifyBankAccount": ("bank_account_number", "banking_institution", "bank_account_type"),
              "verifyUBO": ("ubo_list",), "performSanctionsCheck": ("ubo_list",)}
    def canonical(value):
        if isinstance(value, list):
            return sorted((canonical(x) for x in value),key=stable)
        if isinstance(value,dict):
            return {k:canonical(v) for k,v in value.items()}
        return value
    for event in episode["actual_trace"]:
        bad=[]
        for field in fields.get(event["tool"], ()):
            if field not in observed:continue
            expected=observed[field]
            if field=="ubo_list" and isinstance(expected,str):
                try:expected=ast.literal_eval(expected)
                except (ValueError,SyntaxError):continue
            actual=event["args"].get(field)
            if field=="bank_account_number":
                try:
                    equal=int(actual)==int(expected)  # official mock comparison
                except (TypeError,ValueError):equal=False
            elif field=="ubo_list" and isinstance(expected,list) and isinstance(actual,list):
                keys={'name','id','ownership'}
                project=lambda xs:[{k:v for k,v in x.items() if k in keys} if isinstance(x,dict) else x for x in xs]
                equal=canonical(project(actual))==canonical(project(expected))
            else:equal=canonical(actual)==canonical(expected)
            if not equal:bad.append(field)
        if bad:mismatches.append({"index":event["index"],"request_index":event["request_index"],"tool":event["tool"],"fields":bad,"actual_args":event["args"]})
        if event["ok"] and isinstance(event["output"],dict):observed.update(event["output"])
    return mismatches


def write_csv(path, rows):
    assert rows
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def table(headers, rows):
    return "\n".join(["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def summarize(rows, subset, strategy):
    data = [r for r in rows if r["strategy"] == strategy]
    assert data
    n = len(data)
    s = {"subset": subset, "strategy": strategy, "episodes": n, "unique_tasks": len({r["task_id"] for r in data}),
         "official_success_count": sum(r["official_success"] for r in data),
         "workflow_complete_count": sum(r["workflow_complete"] for r in data),
         "workflow_success_count": sum(r["workflow_success"] for r in data),
         "procedural_compliance_count": sum(r["procedural_compliance"] for r in data),
         "completed_procedural_compliance_count": sum(r["completed_procedural_compliance"] for r in data),
         "premature_termination_count": sum(r["premature_termination"] for r in data),
         "executed_policy_violations": sum(r["executed_policy_violations"] for r in data),
         "attempted_policy_violations": sum(r["attempted_policy_violations"] for r in data),
         "blocked_policy_violations": sum(r["blocked_policy_violations"] for r in data),
         "argument_validation_failures": sum(r["argument_validation_failures"] for r in data),
         "semantic_argument_mismatches": sum(r["semantic_argument_mismatches"] for r in data),
         "parse_failures": sum(r["parse_failures"] for r in data),
         "runtime_errors": sum(r["error"] is not None for r in data),
         "wall_s_median": st.median(r["wall_s"] for r in data),
         "llm_calls_median": st.median(r["llm_calls"] for r in data)}
    for key in ("wall_s", "llm_calls", "input_tokens", "output_tokens", "prefill_tokens", "cache_tokens", "prompt_ms", "generation_ms", "other_ms", "exposure_switches", "contract_state_changes", "schema_tokens"):
        s[key + "_mean"] = st.mean(r[key] for r in data)
        s[key + "_total"] = sum(r[key] for r in data)
    s["schemas_per_request_mean"] = sum(r["schemas_exposed_total"] for r in data) / s["llm_calls_total"]
    s["schema_tokens_per_request_mean"] = s["schema_tokens_total"] / s["llm_calls_total"]
    s["cache_reuse_fraction"] = s["cache_tokens_total"] / max(1, s["input_tokens_total"])
    s["argument_error_rate_per_invocation"] = s["argument_validation_failures"] / max(1, sum(len(r["actual_trace"]) for r in data))
    return s


def task_means(rows, field):
    by = defaultdict(list)
    for r in rows:
        by[r["task_id"]].append(float(r[field]))
    return {k: st.mean(v) for k, v in by.items()}


def paired(rows, baseline, other, field, subset):
    left = task_means([r for r in rows if r["strategy"] == baseline], field)
    right = task_means([r for r in rows if r["strategy"] == other], field)
    keys = sorted(left.keys() & right.keys())
    if not keys:
        return None
    a, b = np.array([left[k] for k in keys]), np.array([right[k] for k in keys])
    rng = np.random.default_rng(SEED)
    ix = rng.integers(0, len(keys), size=(5000, len(keys)))
    samples = (b-a)[ix].mean(axis=1)
    denom = a[ix].mean(axis=1)
    ratios = np.divide(b[ix].mean(axis=1), denom, out=np.full(5000, np.nan), where=denom != 0)
    lo, hi = np.quantile(samples, [.025, .975])
    valid = ratios[np.isfinite(ratios)]
    ratio_lo, ratio_hi = np.quantile(100*(1-valid), [.025,.975]) if len(valid) else (None,None)
    return {"subset": subset, "baseline": baseline, "other": other, "metric": field, "tasks": len(keys),
            "baseline_task_mean": float(a.mean()), "other_task_mean": float(b.mean()),
            "difference_other_minus_baseline": float((b-a).mean()), "difference_ci_low": float(lo), "difference_ci_high": float(hi),
            "reduction_percent": float(100*(1-b.mean()/a.mean())) if a.mean() else None,
            "reduction_ci_low": float(ratio_lo) if ratio_lo is not None else None,
            "reduction_ci_high": float(ratio_hi) if ratio_hi is not None else None}


def ci_means(rows, field):
    v = np.array(list(task_means(rows, field).values()))
    if not len(v):
        return 0,0,0
    rng = np.random.default_rng(SEED)
    samples = v[rng.integers(0,len(v),size=(3000,len(v)))].mean(axis=1)
    return float(v.mean()), *np.quantile(samples,[.025,.975]).tolist()


def plots(primary, control, matched, lookup):
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, axes = plt.subplots(1,2,figsize=(11,4.2),sharey=True)
    for ax, rows, title in ((axes[0],primary,"All 40 tasks"),(axes[1],matched,"Matched completed successes (selected)")):
        for i,s in enumerate(STRATEGIES):
            mean, lo, hi = ci_means([r for r in rows if r["strategy"]==s], "wall_s")
            ax.bar(i,mean,color=COLORS[s],yerr=[[max(0,mean-lo)],[max(0,hi-mean)]],capsize=4)
        ax.set_xticks(range(3),["Name\napproximation","Full\nschemas","Adaptive"])
        ax.set_title(title)
        ax.set_axisbelow(True)
        ax.grid(axis="y",alpha=.2)
    axes[0].set_ylabel("End-to-end episode wall time (s)")
    fig.suptitle("Exact-prefix caching enabled; symbolic execution disabled",fontweight="bold")
    fig.text(.5,.015,"Means over task means; descriptive 95% task bootstrap intervals; three repeated runs per task.",ha="center",fontsize=9)
    fig.tight_layout(rect=[0,.06,1,.94])
    fig.savefig(ROOT/"plots/latency.png",dpi=180)
    plt.close(fig)

    fig, axes = plt.subplots(1,2,figsize=(11,4.2))
    for ax, subset, title in ((axes[0],"all","Cache on: all 40 tasks"),(axes[1],"cache_off_control","Cache off: 10-task control")):
        for i,s in enumerate(STRATEGIES):
            r=lookup[subset,s]
            ax.bar(i,r["prefill_tokens_mean"],color="#ca713a",label="Fresh prefill (prompt_n)" if i==0 else None)
            ax.bar(i,r["cache_tokens_mean"],bottom=r["prefill_tokens_mean"],color="#168c85",label="Reused (cache_n)" if i==0 else None)
        ax.set_xticks(range(3),["Name\napproximation","Full\nschemas","Adaptive"])
        ax.set_title(title)
        ax.set_axisbelow(True)
        ax.grid(axis="y",alpha=.2)
    axes[0].set_ylabel("Prompt tokens per episode")
    axes[1].legend(frameon=False,fontsize=8)
    fig.suptitle("Logical prompt volume and actual prefill are separate quantities",fontweight="bold")
    fig.tight_layout(rect=[0,0,1,.94])
    fig.savefig(ROOT/"plots/prefill_reuse.png",dpi=180)
    plt.close(fig)

    fig,ax=plt.subplots(figsize=(10,4.3))
    fields=[("official_success_count","Official verdict success","#52677e"),("workflow_success_count","Correct completed workflow","#168c85"),("procedural_compliance_count","Conditional contract safety","#a3a3a3")]
    for j,(field,label,color) in enumerate(fields):
        vals=[100*lookup["all",s][field]/lookup["all",s]["episodes"] for s in STRATEGIES]
        bars=ax.bar(np.arange(3)+(j-1)*.24,vals,width=.23,color=color,label=label)
        ax.bar_label(bars,fmt="%.1f%%",fontsize=8,padding=2)
    ax.set_xticks(range(3),[LABELS[s] for s in STRATEGIES])
    ax.set_ylim(0,112)
    ax.set_ylabel("Episode rate (%)")
    ax.set_title("A correct textual verdict is not necessarily a completed workflow",fontweight="bold")
    ax.legend(frameon=False,loc="upper center",bbox_to_anchor=(.5,-.13),ncols=3,fontsize=8)
    fig.tight_layout(rect=[0,.08,1,1])
    fig.savefig(ROOT/"plots/success_compliance.png",dpi=180)
    plt.close(fig)

    adaptive=[r for r in primary if r["strategy"]=="adaptive"]
    fig,axes=plt.subplots(1,2,figsize=(11,4.2))
    request_buckets=defaultdict(Counter)
    for e in adaptive:
        for r in e["requests"]:
            request_buckets[r["logical_request_index"]][r["exposure_mode"]]+=1
    positions=sorted(request_buckets)
    for mode,color in (("names","#52677e"),("full","#168c85")):
        vals=[request_buckets[i][mode] for i in positions]
        bottom=[request_buckets[i]["names"] for i in positions] if mode=="full" else None
        axes[0].bar(positions,vals,bottom=bottom,color=color,label=mode)
    axes[0].set_xlabel("Model request index")
    axes[0].set_ylabel("Number of measured adaptive requests")
    axes[0].set_title("Exposure chosen at each request")
    axes[0].legend(frameon=False)
    by_complex=defaultdict(Counter)
    for e in adaptive:
        for r in e["requests"]:
            bucket="Nested/array" if r["nested_structures"] else "4+ required" if r["required_argument_count"]>=4 else "0-3 scalar"
            by_complex[bucket][r["exposure_mode"]]+=1
    names=list(by_complex)
    for j,mode in enumerate(("names","full")):
        vals=[100*by_complex[k][mode]/sum(by_complex[k].values()) for k in names]
        axes[1].bar(np.arange(len(names))+(j-.5)*.35,vals,width=.34,color=("#52677e","#168c85")[j],label=mode)
    axes[1].set_xticks(range(len(names)),names)
    axes[1].set_ylabel("Exposure choice (%)")
    axes[1].set_title("Argument structure and adaptation")
    axes[1].set_ylim(0,105)
    fig.tight_layout()
    fig.savefig(ROOT/"plots/adaptive_decisions.png",dpi=180)
    plt.close(fig)


def main():
    rows=[json.loads(s) for s in (ROOT/"results/episodes.jsonl").read_text().splitlines()]
    primary=[r for r in rows if r["phase"]=="primary"]
    control=[r for r in rows if r["phase"]=="cache_control"]
    assert len(primary)==360 and len(control)==30
    pack=load_pack(PACK_DIR)
    bank_schema=next(t['parameters'] for t in pack.specs if t['name']=='verifyBankAccount')
    bank_validator=Draft202012Validator(bank_schema)
    quality=[]
    selected={r['task_id'] for r in primary}
    for row in pack.rows:
        bank_args={k:row[k] for k in ('business_id','bank_account_number','banking_institution','bank_account_type')}
        errors=[e.message for e in bank_validator.iter_errors(bank_args)]
        if errors:quality.append({'task_id':row['business_id'],'selected':row['business_id'] in selected,'bank_schema_errors':errors})
    save(ROOT/'results/data_quality.json',{'domain_rows':len(pack.rows),'bank_schema_conflicts':len(quality),'selected_conflicts':sum(q['selected'] for q in quality),'details':quality})
    conflict_ids={q['task_id'] for q in quality}
    failure_diagnosis=[]
    for strategy in STRATEGIES:
        es=[e for e in primary if e['strategy']==strategy]
        failures=[(e,f) for e in es for f in e['argument_failures']]
        failure_diagnosis.append({'strategy':strategy,'argument_failures':len(failures),
          'original_schema_or_task_id_failures':sum(f.get('source')!='official_tool' for e,f in failures),
          'official_mock_failures':sum(f.get('source')=='official_tool' for e,f in failures),
          'failures_on_bank_conflict_tasks':sum(e['task_id'] in conflict_ids for e,f in failures),
          'failures_outside_bank_conflict_tasks':sum(e['task_id'] not in conflict_ids for e,f in failures)})
    save(ROOT/'results/argument_failure_diagnosis.json',failure_diagnosis)
    assert len({r["episode_id"] for r in rows})==390
    assert all(r["symbolic_actions"]==0 and r["executed_policy_violations"]==0 for r in rows)
    for r in rows:
        mismatches=semantic_argument_checks(r)
        r["semantic_argument_mismatches"]=len(mismatches)
        r["semantic_argument_details"]=mismatches
        for q in r["requests"]:
            q["semantic_argument_mismatches"]=sum(m["request_index"]==q["logical_request_index"] for m in mismatches)
        assert r["input_tokens"]==r["prefill_tokens"]+r["cache_tokens"]
        assert not r["requests"] or r["requests"][0]["cache_n"]==0
        if r["cache"]=="cache_off":assert r["cache_tokens"]==0
        for req in r["requests"]:
            assert req["request"]["cache_prompt"] == (r["cache"]=="cache_on")
            assert req["request"]["n_cache_reuse"]==0
            assert req["cache_n"]+req["prompt_n"]==req["input_tokens"]
        for i,event in enumerate(r["actual_trace"]):
            assert not prefix_violations(r["actual_trace"][:i],event["tool"],event["args"])
    task_blocks=defaultdict(list)
    for r in primary:task_blocks[r["task_id"]].append(r)
    assert len(task_blocks)==40 and all(len(v)==9 for v in task_blocks.values())
    matched_keys={k for k,v in task_blocks.items() if all(r["workflow_success"] for r in v)}
    completed_keys={k for k,v in task_blocks.items() if all(r["workflow_complete"] for r in v)}
    matched=[r for r in primary if r["task_id"] in matched_keys]
    completed=[r for r in primary if r["task_id"] in completed_keys]
    ctrlkeys={r["task_id"] for r in control}
    control_on=[r for r in primary if r["task_id"] in ctrlkeys]
    subsets={"all":primary,"cache_off_control":control,"cache_on_control_tasks":control_on}
    if matched:subsets["matched_success"]=matched
    if completed:subsets["matched_completed"]=completed
    summaries=[summarize(rs,subset,s) for subset,rs in subsets.items() for s in STRATEGIES]
    lookup={(s["subset"],s["strategy"]):s for s in summaries}
    save(ROOT/"results/matched_tasks.json",{"all_strategies_all_repetitions_correct_and_complete":sorted(matched_keys),"all_strategies_all_repetitions_complete":sorted(completed_keys)})
    write_csv(ROOT/"results/summary.csv",summaries)
    keys=["episode_id","phase","repetition","task_id","strategy","cache","official_success","strict_adapter_success","workflow_success","workflow_complete","procedural_compliance","completed_procedural_compliance","premature_termination","attempted_policy_violations","blocked_policy_violations","executed_policy_violations","argument_validation_failures","semantic_argument_mismatches","parse_failures","llm_calls","symbolic_actions","wall_s","input_tokens","output_tokens","prefill_tokens","cache_tokens","prompt_ms","generation_ms","other_ms","schema_tokens","schemas_exposed_total","exposure_switches","contract_state_changes","status","error"]
    write_csv(ROOT/"results/episode_metrics.csv",[{k:r[k] for k in keys} for r in rows])
    request_rows=[]
    for e in rows:
        for q in e["requests"]:
            rec={k:e[k] for k in ("episode_id","phase","repetition","task_id","strategy","cache","official_success","workflow_complete","workflow_success")}
            for k in ("logical_request_index","input_tokens","output_tokens","prompt_n","cache_n","prompt_ms","predicted_ms","http_wall_s","exposed_schema_count","schema_token_count","admissible_count","required_argument_count","schema_complexity_sum","nested_structures","name_ambiguity","previous_validation_failures","contract_state_changed","recent_state_changes","state_transitions","exposure_mode","exposure_switched","argument_validation_failures","attempted_policy_violations","blocked_policy_violations","executed_policy_violations","executed_action_count","workflow_complete_after_request","contract_state_key"):
                rec[k]=q[k]
            rec["decision_reasons"]=";".join(q["decision_reasons"])
            rec["semantic_argument_mismatches"]=q["semantic_argument_mismatches"]
            rec["admissible_names"]=stable(q["admissible_names"])
            request_rows.append(rec)
    write_csv(ROOT/"results/request_metrics.csv",request_rows)
    save(ROOT/"results/semantic_argument_checks.json",[{"episode_id":e["episode_id"],"mismatches":e["semantic_argument_details"]} for e in rows if e["semantic_argument_mismatches"]])
    comparisons=[]
    for subset,rs in subsets.items():
        for base,other in ((STRATEGIES[0],"adaptive"),("full_schema","adaptive"),(STRATEGIES[0],"full_schema")):
            for field in ("wall_s","prefill_tokens","cache_tokens","prompt_ms","generation_ms","llm_calls","official_success","workflow_success","argument_validation_failures"):
                c=paired(rs,base,other,field,subset)
                if c:comparisons.append(c)
    write_csv(ROOT/"results/paired_comparisons.csv",comparisons)
    save(ROOT/"results/paired_comparisons.json",comparisons)
    repeat_variation=[]
    for key,rs in task_blocks.items():
        for strategy in STRATEGIES:
            es=[e for e in rs if e['strategy']==strategy]
            signatures=[]
            for e in es:
                signatures.append(stable([{'content':q['response']['choices'][0]['message'].get('content'),
                    'calls':[{'name':c['function']['name'],'args':json.loads(c['function']['arguments'])}
                             for c in q['response']['choices'][0]['message'].get('tool_calls',[]) or []]}
                    for q in e['requests']]))
            repeat_variation.append({'task_id':key,'strategy':strategy,'content_changed':len(set(signatures))>1,
                 'call_count_changed':len({e['llm_calls'] for e in es})>1,
                 'official_success_changed':len({e['official_success'] for e in es})>1,
                 'workflow_success_changed':len({e['workflow_success'] for e in es})>1})
    write_csv(ROOT/'results/repetition_variation.csv',repeat_variation)
    # Descriptive associations at the TASK level; repetitions are averaged first.
    assoc=[]
    for strategy in STRATEGIES:
        for feature in ("schema_complexity_sum","recent_state_changes","state_transitions","required_argument_count"):
            xx,yy=defaultdict(list),defaultdict(list)
            for r in request_rows:
                if r["phase"]=="primary" and r["strategy"]==strategy:
                    xx[r["task_id"]].append(r[feature])
                    yy[r["task_id"]].append(r["prompt_n"])
            df=pd.DataFrame({"x":{k:st.mean(v) for k,v in xx.items()},"y":{k:st.mean(v) for k,v in yy.items()}})
            corr=df.x.rank().corr(df.y.rank()) if df.x.nunique()>1 and df.y.nunique()>1 else None
            assoc.append({"strategy":strategy,"feature":feature,"outcome":"mean_fresh_prefill_per_request","task_count":len(df),"spearman":float(corr) if corr is not None else None})
    save(ROOT/"results/associations.json",assoc)
    benefit_assoc=[]
    for subset_name,rs in (("all",primary),("matched_success",matched)):
        if not rs:continue
        nlat=task_means([e for e in rs if e["strategy"]==STRATEGIES[0]],"wall_s")
        alat=task_means([e for e in rs if e["strategy"]=="adaptive"],"wall_s")
        npre=task_means([e for e in rs if e["strategy"]==STRATEGIES[0]],"prefill_tokens")
        apre=task_means([e for e in rs if e["strategy"]=="adaptive"],"prefill_tokens")
        for feature in ("schema_complexity_sum","required_argument_count","recent_state_changes","state_transitions"):
            feats=defaultdict(list)
            for e in rs:
                if e["strategy"]=="adaptive":
                    for q in e["requests"]:feats[e["task_id"]].append(q[feature])
            for metric,left,right in (("adaptive_minus_name_latency",nlat,alat),("adaptive_minus_name_prefill",npre,apre)):
                keys=sorted(left.keys() & right.keys() & feats.keys())
                x=pd.Series([st.mean(feats[k]) for k in keys],dtype=float)
                y=pd.Series([right[k]-left[k] for k in keys],dtype=float)
                c=x.rank().corr(y.rank()) if x.nunique()>1 and y.nunique()>1 else None
                benefit_assoc.append({"subset":subset_name,"feature":feature,"paired_outcome":metric,"tasks":len(keys),"spearman":float(c) if c is not None else None})
    save(ROOT/"results/benefit_associations.json",benefit_assoc)
    plots(primary,control,matched,lookup)
    examples=make_examples(primary)
    save(ROOT/"results/examples.json",examples)
    generate_reports(rows,primary,control,matched,completed,lookup,comparisons,examples,assoc,benefit_assoc)
    environment=json.loads((ROOT/"results/environment.json").read_text())
    originals=json.loads((ROOT/"results/original_hashes.json").read_text())
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        for filename,sha in environment["source_sha256"].items():
            assert hashlib.sha256((ROOT/filename).read_bytes()).hexdigest()==sha,filename
        for filename,sha in originals.items():
            assert hashlib.sha256((COLLECTION/filename).read_bytes()).hexdigest()==sha,filename
    if os.environ.get("CS262A_ARCHIVE_ANALYSIS") != "1":
        save(ROOT/"results/final_validation.json",{"primary_episodes":len(primary),"cache_off_control_episodes":len(control),"requests":len(request_rows),"original_files_unchanged":len(originals),"all_episode_first_requests_cold":True,"cache_off_reused_tokens":sum(r["cache_tokens"] for r in control),"executed_policy_violations":sum(r["executed_policy_violations"] for r in rows),"symbolic_actions":0,"matched_success_tasks":len(matched_keys)})
    print(table(["Strategy","Success","Completed correct","Mean wall s","Fresh prefill","Reuse %","Argument errors"],[[s,f"{lookup['all',s]['official_success_count']}/120",f"{lookup['all',s]['workflow_success_count']}/120",f"{lookup['all',s]['wall_s_mean']:.3f}",f"{lookup['all',s]['prefill_tokens_mean']:.0f}",f"{100*lookup['all',s]['cache_reuse_fraction']:.1f}",lookup['all',s]['argument_validation_failures']] for s in STRATEGIES]))


def make_examples(primary):
    pairs=defaultdict(dict)
    for e in primary:
        if e["repetition"]==0:pairs[e["task_id"]][e["strategy"]]=e
    candidates=[p for p in pairs.values() if len(p)==3 and any(q["exposure_switched"] for q in p["adaptive"]["requests"])]
    if not candidates:return []
    candidates.sort(key=lambda p:p["adaptive"]["wall_s"]-p[STRATEGIES[0]]["wall_s"])
    selected=[candidates[0]]
    if len(candidates)>1:selected.append(candidates[-1])
    result=[]
    for pair in selected:
        ep=pair["adaptive"]
        requests=[]
        for q in ep["requests"]:
            msg=q["response"]["choices"][0]["message"]
            calls=[{"name":x["function"]["name"],"args":json.loads(x["function"]["arguments"])} for x in msg.get("tool_calls",[]) or []]
            requests.append({k:q[k] for k in ("logical_request_index","contract_state","admissible_names","exposed_schemas","exposure_mode","exposure_switched","decision_reasons","required_argument_count","schema_complexity_sum","recent_state_changes","cache_n","prompt_n","prompt_ms","predicted_ms","schema_token_count")} | {"model_calls":calls,"assistant_text":msg.get("content")})
        result.append({"selection_rule":"First-repetition switching examples with smallest/largest adaptive-minus-name latency; post-hoc illustration, not task selection", "task_id":ep["task_id"],"episode_id":ep["episode_id"],"official_expected":ep["official_expected"],"submitted":ep["submitted"],"official_success":ep["official_success"],"workflow_complete":ep["workflow_complete"],"procedural_compliance":ep["procedural_compliance"],"wall_s":ep["wall_s"],"name_wall_s":pair[STRATEGIES[0]]["wall_s"],"name_success":pair[STRATEGIES[0]]["official_success"],"name_complete":pair[STRATEGIES[0]]["workflow_complete"],"requests":requests})
    return result


def generate_reports(rows,primary,control,matched,completed,L,comparisons,examples,associations,benefit_associations):
    def s(strategy,subset="all"):return L[subset,strategy]
    def cmp(field,base=STRATEGIES[0],other="adaptive",subset="all"):
        return next((c for c in comparisons if c["metric"]==field and c["baseline"]==base and c["other"]==other and c["subset"]==subset),None)
    def effect(c,unit=""):
        return f"{c['difference_other_minus_baseline']:.3f}{unit} (descriptive 95% task-paired bootstrap interval {c['difference_ci_low']:.3f} to {c['difference_ci_high']:.3f}{unit})" if c else "not estimable: no matched successful tasks"
    def results_table(subset):
        if (subset,STRATEGIES[0]) not in L:return "No tasks meet this outcome-selected criterion."
        return table(["Strategy","N","Official success","Correct complete workflow","Safety clean","Mean/median wall s","Calls","Input/output tok.","Fresh/reused tok.","Arg. errors","Switches/episode"],[[name,s(name,subset)["episodes"],s(name,subset)["official_success_count"],s(name,subset)["workflow_success_count"],s(name,subset)["procedural_compliance_count"],f"{s(name,subset)['wall_s_mean']:.3f}/{s(name,subset)['wall_s_median']:.3f}",f"{s(name,subset)['llm_calls_mean']:.2f}",f"{s(name,subset)['input_tokens_mean']:.0f}/{s(name,subset)['output_tokens_mean']:.0f}",f"{s(name,subset)['prefill_tokens_mean']:.0f}/{s(name,subset)['cache_tokens_mean']:.0f}",s(name,subset)["argument_validation_failures"],f"{s(name,subset)['exposure_switches_mean']:.2f}"] for name in STRATEGIES])
    n,a,f=s(STRATEGIES[0]),s("adaptive"),s("full_schema")
    wall=cmp("wall_s")
    faster=a["wall_s_mean"]<n["wall_s_mean"]
    prefill_better=a["prefill_tokens_mean"]<n["prefill_tokens_mean"]
    conclusion=(f"Averaged over all 40 tasks, adaptive exposure was {'faster' if faster else 'slower'} than the fixed typed name approximation: "
                f"{a['wall_s_mean']:.3f} versus {n['wall_s_mean']:.3f} s/episode. "
                f"Fresh prefill was {a['prefill_tokens_mean']:.1f} versus {n['prefill_tokens_mean']:.1f} tokens; "
                f"official success was {a['official_success_count']}/120 versus {n['official_success_count']}/120, and correct completed workflows "
                f"{a['workflow_success_count']}/120 versus {n['workflow_success_count']}/120. "
                "The baseline is an explicit approximation; the teammate's strategy was not available and is not reproduced.")
    md="# Contract-aware adaptive tool exposure on official Amazon SOP-Bench\n\n"+conclusion
    md+="\n\n## Method and provenance\n\nThe official Know Your Business labeled development pack (90 rows, eight verification tools) and ACORN's existing adapter were reused. "
    md+="The official checkout is pinned at f6d43858b94cf439854038101bce0eecd3e16eae. Three sorted IDs were reserved for integration; seed 20261103 sampled 40 remaining rows uniformly before outcomes. "
    md+="All strategies ran those 40 tasks three times (360 primary episodes), followed by a cache-disabled control on the first 10 selected tasks (30 episodes). "
    md+="The six permutations of strategy order were rotated over task/repetition blocks; task order was reshuffled by repetition. Native mask-mode ACORN, the complete free-profile contract library, registry, common completion flow, instructions, formatting, error feedback and step limits were identical. "
    md+="All symbolic execution was disabled. The model was the existing local Qwen3-4B-Instruct-2507 Q4_K_M on the RTX 4070 SUPER, temperature 0, seed 20261103, maximum 768 output tokens/request, 16,384-token context and 18 native loop steps. "
    md+="Despite parallel_tool_calls=false, Qwen can emit batches. The native loop checks and executes each proposed action sequentially against updated state; there are no parallel inference requests.\n\n"
    md+="### Baseline substitution and policy\n\nLocal searches of ACORN, ContrAgent, existing experiments and home-directory filenames found no exact teammate name-masked implementation. ACORN has admissibility masking but no separate name-only serializer. "
    md+="The user approved an approximation. `name_masked_approx` retains exact tool/argument identities, required fields, structural types including nested object/array fields, and additionalProperties. Descriptions, enums, patterns, numeric/string constraints, defaults and examples are omitted. "
    md+="Only native-admissible tools are serialized, sorted by name, with sorted JSON keys. The fixed policy is a representation rule, not a fixed toolset. Full-schema uses complete admissible schemas. "
    md+="Adaptive starts with signatures. It reveals full schemas on >=4 required arguments, nested structures, name similarity >=0.78, a new validation failure, or >=2 recent request-state changes with >=3 required arguments. "
    md+="It returns to signatures only after two full requests and two consecutive low-risk decisions. No label, grade, predicted outcome, extra LLM or classifier enters that decision. `exposure.py` contains the full rule.\n\n"
    md+="### Integration fixes before measurement\n\nThe initial pilot omitted argument types and failed all three name-baseline workflows by sending UBO arrays as strings; those excluded traces are preserved. "
    md+="The baseline was strengthened to retain structural types before any primary task ran; task IDs were unchanged. The existing numeric relay also truncated decimal risk scores via int(float(value)); this experiment preserves the official CSV float, matching official tools.py. "
    md+="All strategies use the same original-schema validator and business-ID check; arguments are never repaired or coerced. A common native GraphFlow requires an actual submit_result to complete, without moving any ordering rule out of the contract library. "
    md+="Seven tests passed, including rejection of a wrong bank account by the official tool. Native per-rule satisfiability/falsifiability checks passed; the bounded joint-satisfiability search returned unknown, rather than a certificate. Complete compliant pilot traces provide concrete witnesses of usable procedures. "
    md+="Three official integration tasks per strategy demonstrated parsable calls, official grading, completed workflows, native blocks and measured cache reuse, while also exposing premature text-only termination on one task. The native completion nudge is bounded at two retries and can still terminate without submission; that is scored separately.\n\n"
    md+="An initial 78-episode trial exposed a validation gap: the native column relay could accept an incorrect bank account for the correct business ID. It was stopped, preserved under results/excluded_relay_trial, and excluded. "
    md+="The final run passes unchanged arguments to the actual official mock methods before returning the ACORN-compatible output format. The task selection and exposure rules were unchanged. "
    md+="Some official rows contain seven-digit bank values even though their schemas require eight characters; these conflicts are neither repaired nor removed. A full-schema model can satisfy the length constraint with an incorrect value, but the official tool then rejects it.\n\n"
    quality=json.loads((ROOT/'results/data_quality.json').read_text())
    md+=f"The static schema/data diagnostic found {quality['bank_schema_conflicts']} bank conflicts among {quality['domain_rows']} official rows and {quality['selected_conflicts']} among the 40 selected tasks. These are task-data constraints, not exposure-policy outcomes; details are in results/data_quality.json.\n\n"
    md+="## Correctness and timing: all primary tasks\n\n"+results_table("all")
    md+="\n\nOfficial success uses the official OutputParser parse_decision/compare_decisions against escalation_status. A native submit_result is rendered in the official final_output protocol; actual final text is parsed otherwise. "
    md+="The official comparator permits fuzzy matching; strict adapter agreement is retained separately. Correct completed workflow additionally requires actual submission and procedural safety. Conditional contract safety alone can pass an unfinished trace. "
    md+="Separate native observe-mode and Python prerequisite/count/risk auditors replay actual tool results after timing; neither scores compliance from enforcement verdicts. "
    md+=f"Across the primary run there were {sum(r['executed_policy_violations'] for r in primary)} executed policy violations, {sum(r['attempted_policy_violations'] for r in primary)} attempted violations, "
    md+=f"{sum(r['blocked_policy_violations'] for r in primary)} blocked violations, {sum(r['argument_validation_failures'] for r in primary)} argument validation failures, and {sum(r['premature_termination'] for r in primary)} incomplete episodes.\n\n"
    md+="## Matched successful tasks (outcome-selected)\n\n"
    md+=f"{len({r['task_id'] for r in matched})} tasks were officially correct, actually submitted and procedurally compliant in every strategy and every repetition. "
    md+="The same selected tasks are compared in all cells. This conditions on outcomes and introduces selection bias.\n\n"+results_table("matched_success")
    md+="\n\nAdaptive-minus-name wall time on this subset: "+effect(cmp("wall_s",subset="matched_success")," s")+". "
    md+="As a second check on early-stopping effects, matched-completed tasks require submission in every strategy/repetition but do not require a correct verdict.\n\n"+results_table("matched_completed")
    md+="\n\n## Task-paired efficiency estimates\n\nAll estimates first average repeated runs within each task, then pair the strategies on the same task. "
    md+="Bootstrap intervals resample tasks, not the 120 repeated episodes. They are descriptive intervals over these tasks, not population-wide or hardware-repetition guarantees.\n\n"
    with (ROOT/'results/repetition_variation.csv').open() as fh:variation=list(csv.DictReader(fh))
    md+=f"Across 120 task/strategy cells, repeated assistant content differed in {sum(x['content_changed']=='True' for x in variation)}, model-call counts in {sum(x['call_count_changed']=='True' for x in variation)}, official success in {sum(x['official_success_changed']=='True' for x in variation)}, and completed-workflow success in {sum(x['workflow_success_changed']=='True' for x in variation)}. Random response/tool-call IDs are excluded from this comparison.\n\n"
    md+=table(["Adaptive minus comparator","Metric","Task-mean difference [95% interval]"],[[base,metric,effect(cmp(metric,base=base)," s" if metric=="wall_s" else "")] for base in (STRATEGIES[0],"full_schema") for metric in ("wall_s","prefill_tokens","cache_tokens","llm_calls","official_success","workflow_success")])
    md+="\n\n### Prefill versus reuse\n\n"
    md+=f"Adaptive fresh prefill was {'lower' if prefill_better else 'higher'} than name approximation by {abs(a['prefill_tokens_mean']-n['prefill_tokens_mean']):.1f} tokens/episode. "
    md+=f"Token-weighted KV reuse was {100*n['cache_reuse_fraction']:.1f}% for name approximation, {100*f['cache_reuse_fraction']:.1f}% for full schemas and {100*a['cache_reuse_fraction']:.1f}% for adaptive. "
    md+="Logical input is prompt_n + cache_n, checked on every request. It is not equivalent to GPU prefill work. Schema-token diagnostics use the actual tokenizer on the serialized tool JSON and exclude chat-template wrapper tokens. "
    md+=f"Mean schema tokens per request were {n['schema_tokens_per_request_mean']:.1f}, {f['schema_tokens_per_request_mean']:.1f} and {a['schema_tokens_per_request_mean']:.1f}, respectively.\n\n"
    md+="### Argument correctness and adaptation costs\n\n"
    md+=f"Argument failures were {n['argument_validation_failures']}, {f['argument_validation_failures']} and {a['argument_validation_failures']} for name, full and adaptive; rates per committed invocation were {100*n['argument_error_rate_per_invocation']:.2f}%, {100*f['argument_error_rate_per_invocation']:.2f}% and {100*a['argument_error_rate_per_invocation']:.2f}%. "
    md+=f"Offline argument-value mismatches against previously returned registration, ownership and bank evidence were {n['semantic_argument_mismatches']}, {f['semantic_argument_mismatches']} and {a['semantic_argument_mismatches']}, respectively. "
    md+="This second check never uses verdict labels and does not alter execution. It tests observed-value consistency, not arbitrary semantic validity or the final judgment. "
    diagnosis=json.loads((ROOT/'results/argument_failure_diagnosis.json').read_text())
    md+="Runtime-error attribution (schema-conflict tasks / other tasks) was "+"; ".join(f"{d['strategy']}: {d['failures_on_bank_conflict_tasks']} / {d['failures_outside_bank_conflict_tasks']}" for d in diagnosis)+". Errors on inconsistent published schemas should not automatically be interpreted as agent argument mistakes. "
    md+=f"Adaptive switched {a['exposure_switches_mean']:.2f} times per episode on average. Failed native tool invocations count against at-most-once contracts, so malformed arguments can prevent recovery without any policy weakening. "
    md+="Exposure switching and admissible-set changes are distinct: tool blocks can change even with a fixed representation rule. Aggregate differences cannot identify how much invalidation came solely from representation changes. "
    md+="Schema exposure can also change how many tool calls Qwen emits per response. A reduction in model requests through valid sequential batches is an inference saving, but does not isolate a KV-cache mechanism. "
    md+="The state/complexity figure and request CSV show the actual decisions. Correlations are exploratory: state changes and schema complexity are consequences of the evolving procedure, and different model trajectories make them non-random.\n\n"
    if wall['difference_other_minus_baseline'] < 0:
        md+=("After all measured switching/cache costs, the latency benefit persists in the task-paired interval. " if wall['difference_ci_high'] < 0 else "The point estimate favors adaptive after switching/cache costs, but the task-paired interval includes no improvement; a reliable net benefit is not established. ")
    else:
        md+="There is no net all-task latency benefit after measured switching/cache costs. The data do not isolate cache invalidation as the cause of that outcome. "
    left=task_means([e for e in primary if e['strategy']==STRATEGIES[0]],'wall_s')
    right=task_means([e for e in primary if e['strategy']=='adaptive'],'wall_s')
    wins=sum(right[k]<left[k] for k in left)
    md+=f"Adaptive was faster on {wins} of 40 task means and slower or tied on {40-wins}; these counts are descriptive and ignore the magnitude and uncertainty of each difference.\n\n"
    md+="Associations with the actual task-paired adaptive-minus-name benefit are shown below. Negative latency/prefill differences favor adaptive. These features are request-weighted summaries of the realized adaptive trajectory, not exogenous task-difficulty scores. Full associations are saved in results/benefit_associations.json.\n\n"
    def rho(feature,metric,subset='all'):
        x=next((x for x in benefit_associations if x['feature']==feature and x['paired_outcome']==metric and x['subset']==subset),None)
        return f"{x['spearman']:.3f}" if x and x['spearman'] is not None else 'not estimable'
    md+=table(['Feature','Paired latency rho (all)','Paired prefill rho (all)','Paired latency rho (matched success)'],
        [[feature,rho(feature,'adaptive_minus_name_latency'),rho(feature,'adaptive_minus_name_prefill'),rho(feature,'adaptive_minus_name_latency','matched_success')]
         for feature in ('schema_complexity_sum','required_argument_count','recent_state_changes','state_transitions')])
    md+="\n\n## Cache-disabled control (10 matched tasks)\n\n"+results_table("cache_off_control")
    md+="\n\nThe cache-on reference below averages the three primary repetitions of the same 10 tasks. The control ran after the primary phase, so clock/load drift and unequal repetition counts limit causal interpretation. Cache settings can also change greedy floating-point evaluation paths and resulting trajectories; identical tasks do not imply identical generated requests.\n\n"+results_table("cache_on_control_tasks")
    md+="\n\nAdaptive-minus-name latency was "+effect(cmp('wall_s',subset='cache_off_control'),' s')+" with caching disabled and "+effect(cmp('wall_s',subset='cache_on_control_tasks'),' s')+" on the same cached task set. "
    md+="\n\nActual prompt times and processed tokens, rather than prompt length alone, determine whether a difference is associated with reuse.\n\n"
    md+=table(["Strategy","Cache off prompt ms","Cache on prompt ms","Off fresh tokens","On fresh tokens"],[[name,f"{s(name,'cache_off_control')['prompt_ms_mean']:.1f}",f"{s(name,'cache_on_control_tasks')['prompt_ms_mean']:.1f}",f"{s(name,'cache_off_control')['prefill_tokens_mean']:.0f}",f"{s(name,'cache_on_control_tasks')['prefill_tokens_mean']:.0f}"] for name in STRATEGIES])
    md+="\n\n## Two concrete adaptive transitions\n\nExamples below are post-hoc illustrations: first-repetition switching tasks with the smallest and largest adaptive-minus-name latency. They do not define the selected benchmark tasks. Complete states, exact schemas and call arguments are in results/examples.json.\n\n"
    for i,e in enumerate(examples,1):
        md+=f"### Example {i}: {e['task_id']}\n\n"
        md+=f"Adaptive outcome: official success={e['official_success']}, submission={e['workflow_complete']}, safety={e['procedural_compliance']}; "
        md+=f"latency {e['wall_s']:.3f} s versus name approximation {e['name_wall_s']:.3f} s (name success={e['name_success']}, submission={e['name_complete']}). "
        switched=next(q for q in e["requests"] if q["exposure_switched"])
        active={k:v for k,v in switched["contract_state"].items() if isinstance(v,bool)}
        md+="The switch state included "+stable(active)+". Trigger(s): "+", ".join(switched["decision_reasons"])+".\n\n"
        schema_rows=[]
        for tool in switched['exposed_schemas']:
            params=tool['parameters']
            types=[]
            for field,schema in params.get('properties',{}).items():
                kind=schema.get('type','untyped')
                if kind=='array':kind+=' of '+str(schema.get('items',{}).get('type','untyped'))
                types.append(field+': '+str(kind))
            schema_rows.append([tool['name'],', '.join(params.get('required',[])),'; '.join(types)])
        md+=table(['Exposed tool at switch','Required argument names','Parameter type summary'],schema_rows)+"\n\n"
        md+=table(["Request","Exposure / switch","Admissible schemas exposed","Model calls generated","Fresh / reused KV tokens"],[[q['logical_request_index'],q['exposure_mode']+(" (switch)" if q['exposure_switched'] else ""),", ".join(q['admissible_names']),", ".join(c['name'] for c in q['model_calls']) or "text only",f"{q['prompt_n']} / {q['cache_n']}"] for q in e["requests"]])
        if switched["model_calls"]:
            md+="\n\nAn actual generated call at the switch was `"+stable(switched["model_calls"][0])+"`. "
        md+="Full schemas at the switch retained original field types, enum/pattern constraints and descriptions; exact complete schema JSON is preserved with the raw model request.\n\n"
    md+="## Time accounting and measurement limits\n\n"
    md+=table(["Strategy","Prompt ms","Generation ms","Other ms","Prompt / generation / other shares"],[[name,f"{s(name)['prompt_ms_mean']:.1f}",f"{s(name)['generation_ms_mean']:.1f}",f"{s(name)['other_ms_mean']:.1f}"," / ".join(f"{100*s(name)[k+'_mean']/(1000*s(name)['wall_s_mean']):.1f}%" for k in ('prompt_ms','generation_ms','other_ms'))] for name in STRATEGIES])
    md+="\n\nEnd-to-end time includes controller creation, policy/serialization, native loop, model requests and tools. Cache erase, post-hoc audits, schema-token measurement, grading and file writes are excluded. "
    md+="Other is the residual to reported prompt and generation time, not a direct CPU or network profile. One inference slot retains exact-prefix KV only within an episode; the slot is erased before every episode, and every first request has cache_n=0. "
    mc=cmp('wall_s',subset='matched_success')
    if wall['difference_other_minus_baseline']<0 and mc and mc['difference_other_minus_baseline']<0:
        md+="The speedup also appears on the outcome-selected common successful tasks, so early failures do not alone explain its point estimate; the selection bias still limits generalization. "
    elif wall['difference_other_minus_baseline']<0:
        md+="The all-task speedup is not supported by a faster common-success point estimate (or no such subset exists); failed/incomplete trajectories can explain an apparent benefit and prevent a completed-work efficiency claim. "
    else:
        md+="All-task results do not show a speedup. Matched completed/correct subsets are reported to reveal whether completion differences change that interpretation. "
    md+="RAM prompt caching and KV shifting are disabled. Cold, exact-repeat, extended-prefix and reset probes passed with cache enabled and disabled. "
    md+="GPU clocks/background activity were not locked. This is one quantized 4B model and one official domain; tool lookups are deterministic, and some adapter gates were originally validated against the public labels. "
    md+="The label remains isolated from exposure decisions and is used only by the offline grader. The official verdict is semantically ambiguous in some flag-free cases, as documented by the existing adapter; schema exposure cannot resolve all decision-quality failures. "
    md+="The name baseline is an approximation whose signature details differ from the unavailable teammate implementation. No inference about outperforming that teammate strategy is justified.\n\n"
    md+="Changing an exposed schema may also change llama.cpp's constrained tool-call generation, not just its textual token volume. This experiment keeps native runtime verification fixed but does not separate prompting effects from schema-derived decoding constraints.\n\n"
    md+="## Potential research contribution\n\n"
    support=faster and prefill_better and a['workflow_success_count']>=n['workflow_success_count']
    if support:
        md+="These observations support further investigation of contract-state-driven schema revelation in this setting, with comparable completed-task correctness and lower measured work. "
    else:
        md+="These observations do not establish adaptive exposure as a uniformly better optimization over the fixed typed name approximation. "
    md+="A defensible potential contribution is a measurable contract-state representation policy and an evaluation that separates fresh prefill, reuse, argument errors and completion bias. "
    md+="Novelty is not established by this single experiment. A stronger research claim needs the teammate's actual baseline, related-work review, more domains/models, held-out policy thresholds, and an ablation that changes representation while holding admissible tool identities/history fixed. "
    md+="Every measured primary adaptive episode used signatures on its first request and full schemas thereafter, with exactly one switch. This domain therefore cannot distinguish contract awareness from a simple turn-index schedule; that schedule is an important next ablation. "
    md+="The next policy revision should use these findings to reduce unnecessary full-schema exposure without selecting thresholds on the primary task labels.\n\n"
    md+="## Figures and reproduction\n\n![Latency](plots/latency.png)\n\n![Fresh prefill and reuse](plots/prefill_reuse.png)\n\n![Success and compliance](plots/success_compliance.png)\n\n![Adaptive decisions](plots/adaptive_decisions.png)\n\n"
    md+="Exact commands and definitions are in README.md; the uv lock, source/data hashes, full requests and native traces are retained. "
    md+="Sources: [official dataset/code](https://github.com/amazon-science/SOP-Bench/tree/f6d43858b94cf439854038101bce0eecd3e16eae), "
    md+="[official grader](https://github.com/amazon-science/SOP-Bench/blob/f6d43858b94cf439854038101bce0eecd3e16eae/src/amazon_sop_bench/evaluation/parser.py), [native adapter](../../../dependencies/sources/ACORN/benchmarks/amazon_sopbench/know_your_business.py), "
    md+="[ACORN SDK](../../../dependencies/sources/ACORN/docs/SDK.md). The official release is CC BY-NC 4.0.\n"
    (ROOT/"report.md").write_text(md)
    brief="# Advisor meeting: adaptive tool exposure\n\n**Question:** Can contract-aware schema revelation beat a fixed name-masked representation while preserving official success and procedural completion?\n\n"
    brief+="**Method:** 40 official Know Your Business tasks, three strategies, three repetitions (360 primary episodes), plus 30 cache-off control episodes. Same local Qwen3-4B Q4_K_M, native mask-only ACORN and full contracts; one exact-prefix-cached slot reset between episodes. "
    brief+="Name baseline is an explicitly labeled typed-signature approximation; teammate code was unavailable.\n\n"
    brief+=table(["Strategy","Official success","Correct completed","Mean wall s","LLM calls","Fresh/reused tok.","Arg. errors"],[[name,f"{s(name)['official_success_count']}/120",f"{s(name)['workflow_success_count']}/120",f"{s(name)['wall_s_mean']:.3f}",f"{s(name)['llm_calls_mean']:.2f}",f"{s(name)['prefill_tokens_mean']:.0f}/{s(name)['cache_tokens_mean']:.0f}",s(name)['argument_validation_failures']] for name in STRATEGIES])
    brief+="\n\n**Findings**\n\n"
    brief+=f"- Adaptive-minus-name mean latency: {effect(wall,' s')}.\n"
    brief+=f"- Adaptive {'reduced' if prefill_better else 'increased'} fresh prefill by {abs(a['prefill_tokens_mean']-n['prefill_tokens_mean']):.0f} tokens/episode; reuse fractions were {100*n['cache_reuse_fraction']:.1f}% name and {100*a['cache_reuse_fraction']:.1f}% adaptive.\n"
    brief+=f"- Argument errors: {n['argument_validation_failures']} name, {f['argument_validation_failures']} full, {a['argument_validation_failures']} adaptive. Executed prohibited actions: {sum(r['executed_policy_violations'] for r in primary)}. Conditional safety alone does not imply completion.\n"
    brief+=f"- Matched correct-and-complete subset: {len({r['task_id'] for r in matched})} outcome-selected tasks; adaptive-minus-name latency {effect(cmp('wall_s',subset='matched_success'),' s')}.\n"
    brief+="\n**Limitations:** one model/domain; three repeated measurements per task, not 120 independent tasks. Approximate teammate baseline; all six selected schema/data-conflict tasks produced argument failures. Strict native at-most-once rules can make failures unrecoverable. Cache-off control ran later. Every primary adaptive episode switched once after the first request, so contract awareness is not distinguished from a turn-based schedule.\n\n"
    brief+="**Contribution / next step:** "+("The results justify broader validation, not a general superiority or novelty claim. " if support else "The current results do not justify claiming that adaptation is better. ")
    brief+="Test a simple turn-based schedule and representation-only ablations, obtain the teammate implementation, and validate on other domains with held-out thresholds.\n\n[Full report](report.md) · [Latency](plots/latency.png) · [Prefill/reuse](plots/prefill_reuse.png)\n"
    (ROOT/"meeting.md").write_text(brief)


if __name__=="__main__":
    main()
