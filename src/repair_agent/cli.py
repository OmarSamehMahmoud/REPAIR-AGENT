import argparse, json
from .adapters import build_adapter
from .benchmark import run_benchmark
from .workflow import run_workflow_benchmark

def main():
    p=argparse.ArgumentParser(prog="repair-agent")
    sub=p.add_subparsers(dest="cmd",required=True)
    b=sub.add_parser("benchmark")
    b.add_argument("--runs",type=int,default=1)
    b.add_argument("--out",default="results")
    b.add_argument("--suite",choices=["pilot","research"],default="pilot")
    b.add_argument("--templates",type=int,default=200)
    b.add_argument("--seed",type=int,default=2026)
    b.add_argument("--policy",choices=["all","fail-fast","bounded-retry","reflection","repair-agent","compensating-agent","local-llm"],default="all")
    b.add_argument("--provider",choices=["ollama","openai-compatible"],default="ollama")
    b.add_argument("--model",default="qwen3.8:latest")
    b.add_argument("--base-url")
    c=sub.add_parser("local-check")
    c.add_argument("--provider",choices=["ollama","openai-compatible"],default="ollama")
    c.add_argument("--model",default="qwen3.8:latest")
    c.add_argument("--base-url")
    w=sub.add_parser("workflow-benchmark")
    w.add_argument("--count",type=int,default=30)
    w.add_argument("--seed",type=int,default=2026)
    w.add_argument("--out",default="results-workflows")
    f=sub.add_parser("figures")
    f.add_argument("--results",default="results")
    f.add_argument("--out",default="results/figures")
    f.add_argument("--candidate",default="repair-agent")
    t=sub.add_parser("tables")
    t.add_argument("--results",default="results")
    t.add_argument("--out",default="results/tables")
    args=p.parse_args()
    if args.cmd=="figures":
        from .figures import make_all
        print(json.dumps([str(path) for path in
                          make_all(args.results,args.out,candidate=args.candidate)],indent=2))
        return
    if args.cmd=="tables":
        from .reporting import write_tables
        print(json.dumps([str(path) for path in write_tables(args.results,args.out)],indent=2))
        return
    if args.cmd=="workflow-benchmark":
        print(json.dumps(run_workflow_benchmark(args.count,args.seed,args.out),indent=2))
        return
    if args.cmd=="local-check":
        reply=build_adapter(args.provider,args.model,args.base_url).complete("Return JSON only.",'{"ping":true}')
        print(json.dumps({"model":args.model,"reply":reply.text,"latency_ms":reply.latency_ms,
                          "prompt_tokens":reply.prompt_tokens,"completion_tokens":reply.completion_tokens},indent=2))
        return
    adapter=None
    if args.policy=="local-llm":
        adapter=build_adapter(args.provider,args.model,args.base_url)
        policies=["fail-fast","bounded-retry","reflection","repair-agent","compensating-agent"]
        use_llm=True
    elif args.policy=="all":
        policies=None
        use_llm=False
    else:
        policies=[args.policy]
        use_llm=False
    result=run_benchmark(args.runs,args.out,policies,adapter,use_llm,
                         suite=args.suite,templates=args.templates,seed=args.seed,
                         model=args.model if use_llm else None)
    print(json.dumps(result,indent=2))

if __name__=="__main__":
    main()
