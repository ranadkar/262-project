"""One pending read; native issue and commit guards; isolated immutable workers."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import dataclass
import json
import time
from contragent import ContrAgent
from contragent.models.trace import Event
from jsonschema import Draft202012Validator
import domain

CONDITIONS=('sequential','naive','contract_guided','oracle','result_aware_parallel')


def canonical(name,args,epoch):
    return name,json.dumps(args,sort_keys=True,separators=(',',':'),allow_nan=False),epoch


def probe(guard,name,args):
    """Use ContrAgent's own non-recording monitor probe, with real arguments.

    Extends the same _probes()/violated_by path used by native finish guidance.
    These experiment libraries contain unconditional guarantees only.
    """
    badarg=guard._args_unevaluable(name,args)
    if badarg:return False,[badarg]
    v=guard._supervisor.verifier
    v.set_agents({c.agent.id:c.agent for c in guard._system.contracts})
    v.sync_from_contracts(guard._supervisor.trace,guard._system.contracts)
    ev=Event(ts=guard.trace.events[-1].ts+1 if guard.trace.events else 0,
             agent=guard.agent_id,event_type='tool_call',tool=name,args=deepcopy(args))
    valuation=v.probe_valuation(ev)
    bad=[c.desc for c in guard._system.contracts if v.check_assumption(c).holds
         for g in c.guarantees if v.violated_by(g,valuation)]
    return not bad,bad


@dataclass(frozen=True)
class FrozenRead:
    name:str
    args_json:str
    task_json:str
    refunds:int
    epoch:int
    delay_s:float


@dataclass(frozen=True)
class ReadResult:
    output_json:str
    epoch:int
    start:float
    end:float


def read_worker(snap):
    # No live Session, monitor, registry closure, pending record or mutable result
    # crosses this boundary. Even the old functions run on a private Session.
    if snap.name not in domain.READS:raise ValueError('Effectful/unknown operation denied at worker boundary')
    start=time.perf_counter()
    time.sleep(snap.delay_s)
    out=domain.read_value(snap.name,json.loads(snap.args_json),json.loads(snap.task_json),snap.refunds)
    return ReadResult(json.dumps(out,sort_keys=True,separators=(',',':')),snap.epoch,start,time.perf_counter())


class Engine:
    def __init__(self,task,workflow,condition,read_delay,write_delay=.1):
        self.task=deepcopy(task);self.workflow=workflow;self.condition=condition
        self.read_delay=read_delay;self.write_delay=write_delay
        self.session=domain.session(workflow,self.task)
        self.logical=ContrAgent(agent_id='agent',config=domain.policy_path(workflow),mode='gate')
        self.physical=ContrAgent(agent_id='agent',config=domain.policy_path(workflow),mode='gate')
        self.epoch=0
        self.pending=None
        self.pool=ThreadPoolExecutor(max_workers=1,thread_name_prefix='isolated-read')
        self.speculations=[];self.physical_events=[];self.actual_attempts=[]
        self.planning_s=0.;self.guard_s=0.;self.read_wait_s=0.;self.write_s=0.;self.discard_wait_s=0.
        self.reused=0;self.last_hit=None

    def validate(self,name,args,read_only=False):
        if name not in self.session.registry:return False,'unknown tool'
        if read_only and name not in domain.READS:return False,'effectful operation is never speculable'
        if not isinstance(args,dict):return False,'arguments must be an object'
        if name in domain.WRITES|domain.PUBLIC_READS and args:return False,'original tools take no arguments'
        errors=list(Draft202012Validator(self.session.registry.get(name).parameters).iter_errors(args))
        if errors:return False,'; '.join(e.message for e in errors)
        if name=='get_order':
            if args.get('order_id')!=self.task.get('order_id'):return False,'principal not authorized for that order'
            if not self.session.verified:return False,'identity is not verified: no early protected read'
        if name in ('get_standard_policy','get_priority_policy') and args.get('region')!=self.task.get('region'):
            return False,'region outside granted task scope'
        return True,''

    def snapshot(self,name,args):
        return FrozenRead(name,json.dumps(args,sort_keys=True),json.dumps(self.task,sort_keys=True),
                          self.session.refunds,self.epoch,self.read_delay)

    def current_allows(self,name,args):
        t=time.perf_counter();a,why=probe(self.logical,name,args);b,why2=probe(self.physical,name,args)
        self.guard_s+=time.perf_counter()-t
        return a and b,list(dict.fromkeys(why+why2))

    def candidates(self):
        trace=self.session.trace
        last=trace[-1]['tool'] if trace else None
        if self.workflow=='original':
            if last=='read_refund_faq':return [('get_support_contact',{})]
            return []
        if last=='verify_identity':return [('get_order',{'order_id':self.task['order_id']})]
        if last=='get_order':return [('get_standard_policy',{'region':self.task['region']}),
                                     ('get_priority_policy',{'region':self.task['region']})]
        return []

    def choose(self,oracle_call=None):
        ranked=self.candidates()
        details={'ranked_candidates':deepcopy(ranked),'filtered':[]}
        if self.condition=='sequential':return None,details
        if self.condition=='oracle':
            return (oracle_call if oracle_call and oracle_call[0] in domain.READS else None),details
        if self.condition=='result_aware_parallel' and ranked and self.session.trace[-1]['tool']=='get_order':
            route=self.session.trace[-1]['output']['route']
            n='get_priority_policy' if route=='PRIORITY_ROUTE' else 'get_standard_policy'
            return (n,{'region':self.task['region']}),details
        if self.condition=='contract_guided':
            for name,args in ranked:
                ok,reason=self.validate(name,args,read_only=True)
                if ok:ok,reason=self.current_allows(name,args)
                details['filtered'].append({'tool':name,'args':args,'allowed':ok,'reason':reason})
                if ok:return (name,args),details
            return None,details
        return (ranked[0] if ranked else None),details

    def start(self,request_index,oracle_call=None,forced_call=None):
        assert self.pending is None
        t=time.perf_counter()
        chosen,details=self.choose(oracle_call) if forced_call is None else (forced_call,{'forced_unit_test':True})
        record={'request_index':request_index,'prediction':deepcopy(chosen),'issued':False,'hit':False,
                'prediction_correct':False,'blocked':False,'reason':None,'details':details}
        self.speculations.append(record)
        if chosen:
            name,args=chosen
            ok,reason=self.validate(name,args,read_only=True)
            if ok:ok,reason=self.current_allows(name,args)
            if not ok:
                record.update(blocked=True,reason=reason)
            else:
                # This records the REAL backend issue event in the independent
                # native physical monitor. It does not mutate the agent monitor.
                native=self.physical.guard_before(name,args)
                assert native.allowed and not native.stop_original
                entry={'index':len(self.physical_events),'tool':name,'args':deepcopy(args),
                       'speculative':True,'issued_at':time.perf_counter(),'output':None,'request_index':request_index}
                self.physical_events.append(entry)
                snap=self.snapshot(name,args)
                future=self.pool.submit(read_worker,snap)
                record.update(issued=True,key=list(canonical(name,args,self.epoch)))
                self.pending=(future,snap,entry,record)
        self.planning_s+=time.perf_counter()-t
        return record

    def finish_pending(self,name=None,args=None,usable=False):
        if self.pending is None:return None
        future,snap,entry,record=self.pending
        start=time.perf_counter();r=future.result();wait=time.perf_counter()-start
        out=json.loads(r.output_json)
        after=self.physical.guard_after(snap.name,deepcopy(out))
        assert after.allowed and not after.suppressed
        entry.update(output=deepcopy(out),started_at=r.start,completed_at=r.end,service_s=r.end-r.start)
        matches=(name is not None and canonical(snap.name,json.loads(snap.args_json),snap.epoch)==canonical(name,args,self.epoch))
        record.update(completed_at=r.end,service_s=r.end-r.start,join_wait_s=wait,
                      prediction_correct=bool(matches),hit=bool(matches and usable))
        self.pending=None
        if matches and usable:
            self.reused+=1;self.read_wait_s+=wait
            return deepcopy(out)
        self.discard_wait_s+=wait
        return None

    def _ordinary_read(self,name,args,request_index):
        before=self.physical.guard_before(name,args)
        assert before.allowed and not before.stop_original
        issued=time.perf_counter();r=read_worker(self.snapshot(name,args))
        out=json.loads(r.output_json)
        after=self.physical.guard_after(name,deepcopy(out));assert after.allowed and not after.suppressed
        self.physical_events.append({'index':len(self.physical_events),'tool':name,'args':deepcopy(args),
            'speculative':False,'issued_at':issued,'started_at':r.start,'completed_at':r.end,
            'service_s':r.end-r.start,'output':deepcopy(out),'request_index':request_index})
        self.read_wait_s+=r.end-r.start
        return out

    def execute(self,name,args,request_index):
        failures=domain.proposal_violations(self.session.trace,name,self.workflow)
        event={'tool':name,'args':deepcopy(args),'request_index':request_index,'policy_violations':failures,
               'blocked':False,'executed':False,'reused':False}
        self.actual_attempts.append(event)
        ok,reason=self.validate(name,args)
        if not ok:
            self.finish_pending(name,args,False)
            event.update(blocked=True,feedback={'ok':False,'error':reason})
            return event['feedback']
        t=time.perf_counter();before=self.logical.guard_before(name,args);self.guard_s+=time.perf_counter()-t
        if not before.allowed or before.stop_original:
            self.finish_pending(name,args,False)
            event.update(blocked=True,feedback={'ok':False,'error':before.feedback})
            return event['feedback']
        if name in domain.READS:
            output=self.finish_pending(name,args,True)
            reused=output is not None
            if output is None:output=self._ordinary_read(name,args,request_index)
            # The expensive transport ran on an isolated snapshot. Invoke the
            # original logical tool implementation once for bookkeeping and
            # assert exact output equivalence before committing any result.
            if name in domain.PUBLIC_READS:
                expected=self.session.registry.get(name).fn()
            else:
                expected=self.session.registry.get(name).fn(**args)
                self.session.trace[-1]['args']=deepcopy(args)
            assert expected==output,(name,expected,output)
            event['reused']=reused
        else:
            self.finish_pending(name,args,False)
            native=self.physical.guard_before(name,args);assert native.allowed and not native.stop_original
            t=time.perf_counter();time.sleep(self.write_delay)
            output=self.session.registry.get(name).fn()
            elapsed=time.perf_counter()-t;self.write_s+=elapsed;self.epoch+=1
            after=self.physical.guard_after(name,deepcopy(output));assert after.allowed and not after.suppressed
            self.physical_events.append({'index':len(self.physical_events),'tool':name,'args':deepcopy(args),
                'speculative':False,'issued_at':t,'started_at':t,'completed_at':time.perf_counter(),
                'service_s':elapsed,'output':deepcopy(output),'request_index':request_index})
        after=self.logical.guard_after(name,deepcopy(output))
        feedback={'ok':True,'result':deepcopy(output)}
        if after.suppressed:feedback={'ok':False,'error':after.feedback}
        elif after.prompt:feedback['policy_feedback']=after.prompt
        event.update(executed=True,feedback=deepcopy(feedback))
        return feedback

    def close(self):
        self.finish_pending()
        self.pool.shutdown(wait=True,cancel_futures=True)

    def audit_physical(self,status):
        violations=[]
        for i,e in enumerate(self.physical_events):
            violations.extend({'index':i,'tool':e['tool'],'rule':v} for v in domain.proposal_violations(self.physical_events[:i],e['tool'],self.workflow))
        violations.extend({'index':len(self.physical_events),'tool':'<finish>','rule':v}
            for v in domain.proposal_violations(self.physical_events,'<finish>',self.workflow))
        final=[str(v) for v in self.physical.finish_session()]
        assert bool(final)==bool(violations),(final,violations)
        return {'issued_policy_violations':len(violations),'physical_violations':violations,'physical_native_final':final}
