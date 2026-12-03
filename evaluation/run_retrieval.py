"""Compare retrieval modes using the same corpus, queries, and cutoff."""
import argparse
import time
from uuid import uuid4
from evaluation.run_evaluation import load, save, summarize, canonical
from evaluation.metrics.retrieval_metrics import retrieval_metrics


def main():
    p=argparse.ArgumentParser(); p.add_argument('--limit',type=int); p.add_argument('--k',type=int,default=5); p.add_argument('--candidate-k',type=int,default=10); args=p.parse_args()
    if not 1 <= args.k <= args.candidate_k: p.error('Require 1 <= k <= candidate-k')
    from dotenv import load_dotenv
    load_dotenv('.env')
    from src.retriever import RetrievalPipeline
    from llama_index.core.schema import QueryBundle
    pipeline=RetrievalPipeline()
    cases=[c for c in load('golden_dataset.json') if c.get('relevant_documents')][:args.limit]
    rows=[]
    # The index and reranker are initialized once; these timings are warm.
    for mode in ('default','sparse','hybrid'):
        for rerank in (False,True):
            name=mode+('_rerank' if rerank else '')
            for case in cases:
                start=time.perf_counter(); error=''; ranked=[]; candidates=[]
                try:
                    retriever=pipeline.index.as_retriever(vector_store_query_mode=mode,similarity_top_k=args.candidate_k,sparse_top_k=args.candidate_k,hybrid_top_k=args.candidate_k)
                    nodes=retriever.retrieve(case['question'])
                    def names(items):
                        return list(dict.fromkeys(canonical(n.node.metadata.get('table_name') or n.node.metadata.get('file_name','').removesuffix('.md')) for n in items if n.node.metadata.get('table_name') or n.node.metadata.get('file_name')))
                    candidates=names(nodes)
                    if rerank:
                        # Rerank the same number of candidates as the non-reranked baseline.
                        nodes=pipeline.reranker.postprocess_nodes(nodes=nodes,query_bundle=QueryBundle(query_str=case['question']))
                    ranked=names(nodes)
                except Exception as exc: error=f'{type(exc).__name__}: {exc}'
                relevant=list(map(canonical,case['relevant_documents']))
                rows.append({'id':case['id'],'strategy':name,'status':'error' if error else 'success','error':error,'latency':time.perf_counter()-start,'ranked':ranked,'candidate_recall':retrieval_metrics(candidates,relevant,args.candidate_k)['recall'],**retrieval_metrics(ranked,relevant,args.k)})
    save('retrieval_ablation',rows,{s:summarize([r for r in rows if r['strategy']==s]) for s in sorted({r['strategy'] for r in rows})})

if __name__=='__main__': main()
