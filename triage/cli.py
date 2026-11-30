"""Command line: python -m triage run|serve"""
import argparse
import warnings

warnings.filterwarnings("ignore", message=".*OpenSSL.*")


def _triage(config):
    from .agents import build_agents
    from .config import load_settings
    from .pipeline import Triage
    s = load_settings(config)
    clf, drafter = build_agents(s)
    return Triage(s, clf, drafter)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="triage", description="Request Triage")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run a batch and print a summary")
    r.add_argument("--batch")
    r.add_argument("--config")
    r.add_argument("--port", type=int, default=8000, help="port used in the printed report URL")
    sv = sub.add_parser("serve", help="start the web UI")
    sv.add_argument("--config")
    sv.add_argument("--host", default="127.0.0.1")
    sv.add_argument("--port", type=int, default=8000)
    a = ap.parse_args(argv)

    import os
    from . import config  # noqa: F401  (loads .env before the key check)
    if not os.getenv("ANTHROPIC_API_KEY"):
        raise SystemExit("ANTHROPIC_API_KEY is not set. Copy .env.example to .env and put your key in it.")
    t = _triage(a.config)
    if a.cmd == "run":
        run_id = t.run_batch(a.batch)
        print(f"{'id':9} {'group':15} {'type':11} {'cls':>4} {'path':17} {'reply':>5}  status")
        for q in t.store.list_records(run_id):
            print(f"{q['request_id']:9} {q['group']:15} {q['type'] or '-':11} {str(q['cls_score']):>4} "
                  f"{q['path']:17} {str(q['reply_score'] if q['reply_score'] is not None else '-'):>5}  {q['status']}"
                  + (f"  ({q['hold_reason']})" if q["hold_reason"] else ""))
        print(f"\nRun #{run_id} stored in {t.settings.db_path}")
        print(f"Report: http://127.0.0.1:{a.port}/runs/{run_id}/report  (start the UI with: python -m triage serve)")
    else:
        import uvicorn
        from .web import create_app
        uvicorn.run(create_app(t), host=a.host, port=a.port)


if __name__ == "__main__":
    main()
