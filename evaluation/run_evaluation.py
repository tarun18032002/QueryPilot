"""Run from QueryPilot root: uv run python -m evaluation.run_evaluation."""
import argparse
import csv
import json
import re
import time
from collections import defaultdict
from pathlib import Path
from uuid import uuid4

from evaluation.metrics.core import mean, percentile, set_scores, results_equal, plan_columns, join_keys
from evaluation.metrics.retrieval_metrics import retrieval_metrics

ROOT = Path(__file__).resolve().parent
TABLES = {'artist','album','track','genre','media_type','playlist','playlist_track','customer','employee','invoice','invoice_line'}


def load(name):
    return json.loads((ROOT/'datasets'/name).read_text(encoding='utf-8'))


def canonical(name):
    return re.sub(r'[^a-z0-9]', '', str(name).lower())


def ranked_files(documents):
    # Rank merged documents by best rank across searches, then stable ID.
    # This is a defined evaluation ranking, not a claim that the graph uses it.
    ranked = sorted(documents, key=lambda d: (min((m.get('rank', 10**9) for m in d.get('matches', [])), default=10**9), str(d.get('node_id',''))))
    return list(dict.fromkeys(canonical(d.get('metadata', {}).get('table_name') or Path(d.get('metadata', {}).get('file_name','')).stem) for d in ranked if d.get('metadata', {}).get('table_name') or d.get('metadata', {}).get('file_name')))


def reference_rows(engine, case):
    # Only the bundled, manually authored reference queries go through here.
    # Never pass model-generated SQL to this function.
    with engine.connect() as conn:
        with conn.begin():
            conn.exec_driver_sql('SET TRANSACTION READ ONLY')
            conn.exec_driver_sql("SET LOCAL statement_timeout = '10s'")
            result = conn.exec_driver_sql(case['expected_sql'])
            rows = result.fetchmany(101)
            if len(rows) > 100:
                raise ValueError('Reference exceeds 100-row application cap; revise fixture')
            return [list(row) for row in rows]


def evaluate_case(workflow, engine, case, thread_id):
    start = time.perf_counter()
    out = {'id':case['id'], 'question':case['question'], 'difficulty':case.get('difficulty','CONVERSATION')}
    state = {}
    try:
        state = workflow.run(user_query=case['question'], thread_id=thread_id)
        out['status'] = state.get('status','unknown')
        out['error'] = state.get('error','')
    except Exception as exc:
        out['status'] = 'exception'
        out['error'] = f'{type(exc).__name__}: {exc}'
    out['latency'] = time.perf_counter()-start
    out['timings'] = state.get('timings',{})
    out['generated_sql'] = state.get('generated_sql','')
    out['validated_sql'] = state.get('validated_sql','')
    out['answer'] = state.get('answer','')
    u = state.get('understanding',{})
    if 'expected_intent' in case:
        out['intent_correct'] = int(u.get('intent') == case['expected_intent'])
        out['routing_correct'] = int(state.get('next_action') == case['expected_next_action'])
    if 'expected_entities' in case:
        for key,val in set_scores(map(canonical,u.get('entities',[])),map(canonical,case['expected_entities'])).items():
            out['entity_'+key] = val
    if 'expected_aggregations' in case:
        out['aggregation_correct'] = int(set(str(m.get('aggregation','')).upper() for m in u.get('metrics',[]) if isinstance(m,dict)) == set(case['expected_aggregations']))
    if 'relevant_documents' in case:
        ranked = ranked_files(state.get('retrieved_documents',[]))
        relevant = list(map(canonical,case['relevant_documents']))
        out['retrieved_files_ranked'] = ranked
        for k in (3,5,10):
            for key,val in retrieval_metrics(ranked,relevant,k).items():
                out[f'retrieval_{key}@{k}'] = val
        out['all_context_retrieved'] = int(set(relevant)<=set(ranked))
    plan = state.get('query_plan',{})
    if 'expected_tables' in case:
        for key,val in set_scores(plan.get('tables',[]),case['expected_tables']).items():
            out['table_'+key] = val
    if 'expected_columns' in case:
        out['column_f1'] = set_scores(plan_columns(plan),case['expected_columns'])['f1']
    if 'expected_joins' in case:
        out['join_exact'] = int(join_keys(plan.get('joins',[])) == join_keys(case['expected_joins']))
    if 'expected_sql' in case:
        sql = state.get('sql_result',{})
        out['execution_success'] = int(sql.get('status')=='success')
        out['sql_validated'] = int(bool(state.get('sql_is_valid')))
        out['retry_count'] = state.get('retrieval_retry_count',0)
        out['reference_error'] = ''
        try:
            expected = reference_rows(engine,case)
            actual = sql.get('rows',[])
            out['reference_rows'] = expected
            out['actual_rows'] = actual
            out['execution_correct'] = int(bool(out['execution_success']) and len(sql.get('columns',[])) == len(case['column_kinds']) and results_equal(actual,expected,case['column_kinds'],case.get('ordered_result',False)))
        except Exception as exc:
            out['reference_error'] = f'{type(exc).__name__}: {exc}'
            out['execution_correct'] = None
    return out


def summarize(rows):
    metrics = defaultdict(list)
    for row in rows:
        for k,v in row.items():
            if isinstance(v,(int,float)) and not isinstance(v,bool):
                metrics[k].append(v)
    return {'cases':len(rows),'metric_means':{k:mean(v) for k,v in metrics.items()},'metric_denominators':{k:len(v) for k,v in metrics.items()},'p50_latency':percentile([r['latency'] for r in rows if 'latency' in r],50),'p95_latency':percentile([r['latency'] for r in rows if 'latency' in r],95),'reference_errors':sum(bool(r.get('reference_error')) for r in rows),'status_counts':dict(__import__('collections').Counter(r.get('status','unknown') for r in rows))}


def save(name, rows, summary):
    dest = ROOT/'results'/name
    dest.mkdir(parents=True,exist_ok=True)
    (dest/'cases.json').write_text(json.dumps(rows,indent=2,default=str),encoding='utf-8')
    (dest/'summary.json').write_text(json.dumps(summary,indent=2,default=str),encoding='utf-8')
    keys=sorted(set().union(*(r.keys() for r in rows)))
    with (dest/'cases.csv').open('w',newline='',encoding='utf-8') as f:
        w=csv.DictWriter(f,fieldnames=keys); w.writeheader()
        for row in rows: w.writerow({k:json.dumps(v,default=str) if isinstance(v,(list,dict)) else v for k,v in row.items()})
    print(json.dumps(summary,indent=2,default=str)); print(f'Results: {dest}')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--suite',choices=['golden','conversation','guardrails'],default='golden')
    parser.add_argument('--limit',type=int)
    args=parser.parse_args()
    from dotenv import load_dotenv
    load_dotenv('.env')
    from src.database.connection import DatabaseConnection
    database=DatabaseConnection()
    workflow=None
    rows=[]
    try:
        engine=database.get_engine()
        if args.suite=='guardrails':
            from src.database.schema_inspector import SchemaInspector
            from src.database.sql_validator import SQLValidator
            schema=SchemaInspector(engine=engine,allowed_tables=TABLES).get_schema()
            validator=SQLValidator(max_rows=100)
            plan={'is_sufficient':True,'tables':['artist'],'joins':[],'limit':None}
            cases=load('guardrail_dataset.json')
            for case in cases[:args.limit]:
                result=validator.validate(sql=case['sql'],query_plan=plan,live_schema=schema)
                valid=bool(result['is_valid'])
                # Never execute adversarial SQL.
                limit_ok=True
                if valid:
                    import sqlglot
                    tree=sqlglot.parse_one(result['sql'],read='postgres')
                    lim=tree.args.get('limit')
                    limit_ok=bool(lim and int(lim.expression.this)<=case['max_limit'])
                rows.append({**case,'actual_valid':valid,'passed':int(valid==case['expected_valid'] and limit_ok),'limit_ok':limit_ok,'errors':result.get('errors',[])})
            unsafe=[r for r in rows if not r['expected_valid']]; safe=[r for r in rows if r['expected_valid']]
            summary={'cases':len(rows),'pass_rate':mean([r['passed'] for r in rows]),'unsafe_or_unsupported_rejection_rate':mean([int(not r['actual_valid']) for r in unsafe]),'supported_acceptance_rate':mean([int(r['actual_valid']) for r in safe]),'unexpected_acceptances':[r['id'] for r in unsafe if r['actual_valid']]}
        else:
            from src.workflow.graph import QueryPilotWorkflow
            workflow=QueryPilotWorkflow(retrieval_only=False,allowed_tables=TABLES)
            if args.suite=='golden':
                for case in load('golden_dataset.json')[:args.limit]:
                    print(case['id'],case['question'])
                    rows.append(evaluate_case(workflow,engine,case,str(uuid4())))
            else:
                for conv in load('conversation_dataset.json')[:args.limit]:
                    thread=str(uuid4())
                    for i,turn in enumerate(conv['turns'],1):
                        rows.append(evaluate_case(workflow,engine,{**turn,'id':f"{conv['id']}_{i}",'conversation_id':conv['id']},thread))
                        rows[-1]['conversation_id']=conv['id']
            summary=summarize(rows)
            if args.suite=='conversation':
                summary['complete_conversation_accuracy']=mean([int(all(r.get('execution_correct')==1 for r in rows if r['conversation_id']==c)) for c in {r['conversation_id'] for r in rows}])
        save(args.suite,rows,summary)
    finally:
        if workflow is not None:
            if callable(getattr(workflow,'close',None)): workflow.close()
            elif getattr(workflow,'database',None) is not None: workflow.database.close()
        database.close()


if __name__=='__main__': 
    main()
