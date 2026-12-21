from pathlib import Path
import argparse, sys
from mcs_etl.runner import run

def main():
    p=argparse.ArgumentParser(description="Microgrid Controls ETL v1.1")
    p.add_argument("--input",required=True,type=Path,help="Path to v12.7 .xlsx source workbook")
    p.add_argument("--config",default=Path("config/pilot_30_v1_1.json"),type=Path)
    p.add_argument("--output",default=Path("output/pilot_30_v1_1"),type=Path)
    args=p.parse_args()
    rc=run(args.input,args.config,args.output)
    if rc==0:
        print(f"PASS: ETL completed. Review {args.output/'RUN_REPORT.md'}")
    else:
        print(f"FAIL: ETL did not meet acceptance criteria. Review {args.output/'RUN_REPORT.md'} and 03_audit/issues.csv")
    raise SystemExit(rc)

if __name__=="__main__":
    main()
