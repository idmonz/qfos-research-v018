"""Re-run recovered experiments; never overwrite preserved results."""
import os,sys,json,hashlib,subprocess,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    out=Path(sys.argv[1]).resolve()
    if out==ROOT or ROOT in out.parents:raise ValueError("output must be outside package")
    out.mkdir(parents=True,exist_ok=False)
    for n in ("C10","C12"): (out/n).mkdir()
    env=dict(os.environ,PYTHONDONTWRITEBYTECODE="1",OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",PYTHONPATH=str(ROOT/"code")+os.pathsep+os.environ.get("PYTHONPATH",""))
    def run(name,args):
        with (out/(name+".log")).open("w",encoding="utf-8") as f:
            subprocess.run([sys.executable,*map(str,args)],cwd=ROOT,env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
    run("C10",[ROOT/"code/c10_attribution.py",ROOT,out/"C10"])
    run("C11",[ROOT/"code/feature_preflight.py",ROOT/"datasets/C8/perp"])
    run("C12",[ROOT/"code/c12_portfolio.py",ROOT,out/"C12","--design",ROOT/"specs/C12_design.json"])
    shutil.copy2(ROOT/"specs/C12B_design.json",out/"C12/C12B_design.json")
    run("C12B",[ROOT/"code/c12b_execution.py",ROOT,out/"C12"])
    run("tests",["-m","unittest","discover","-s","tests","-v"])
    comparisons={}
    for local,stored,names in [("C10","C10_attribution",["coalitions.csv","attribution.csv","daily.json.gz","receipt.json"]),("C12","C12_portfolio",["metrics.csv","comparisons.csv","correlations.csv","annual.csv","parity.csv","daily.json.gz","receipt.json"]),("C12","C12B_execution",["execution_band.csv","execution_daily.json.gz","execution_receipt.json"])]:
        for n in names:
            comparisons[stored+"/"+n]=(out/local/n).read_bytes()==(ROOT/"results"/stored/n).read_bytes()
    c11=(out/"C11.log").read_text(encoding="utf-8")
    comparisons["C11_receipt"]=json.loads(c11[c11.index("{"):])==json.loads((ROOT/"experiments/C11_v16/feature_preflight_receipt.json").read_text(encoding="utf-8"))
    (out/"comparison.json").write_text(json.dumps(comparisons,indent=2))
    if not all(comparisons.values()):raise ValueError("parity failure; audit output")
    print("PASS: 14 byte-identical outputs, C11 receipt match, regression tests passed.")
if __name__=="__main__":main()
