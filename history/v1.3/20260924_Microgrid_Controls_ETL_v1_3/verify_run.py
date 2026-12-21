from pathlib import Path
import argparse, json, sys

def main():
    p=argparse.ArgumentParser()
    p.add_argument("output_dir",type=Path)
    args=p.parse_args()
    f=args.output_dir/"03_audit"/"acceptance_summary.json"
    if not f.exists():
        print("FAIL: acceptance_summary.json not found.")
        raise SystemExit(2)
    d=json.loads(f.read_text(encoding="utf-8"))
    print(json.dumps(d,indent=2))
    raise SystemExit(0 if d.get("acceptance_status")=="PASS" else 2)

if __name__=="__main__":
    main()
