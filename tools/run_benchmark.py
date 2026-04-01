import argparse
import subprocess
import os
import re
import sys
import time
from datetime import datetime
from enum import Enum
from pathlib import Path

BIN_DIR = Path("bin")
RESULTS_DIR = Path("results")
JSSP_SRC = Path("jssp/src")
PFSSP_SRC = Path("pfssp/src")
TSP_SRC = Path("TSP/src")
CVRPTW_SRC = Path("CVRPTW/src")

ALGO_MAP = {
    ("jssp", "unified"): {"src": "jssp/src", "bin": "bin/jssp_solver", "type": "unified"},
    ("pfssp", "unified"): {"src": "pfssp/src", "bin": "bin/pfssp_solver", "type": "unified"},
    
    ("jssp", "ortools"): {"script": "jssp/external_jssp/ortools/solver_ortools.py", "type": "python"},
    ("jssp", "kalinni_tabu"): {"script": "jssp/external_jssp/kalinni_tabu/adapter.py", "type": "python"},
    ("jssp", "yiheng_pso"): {"script": "jssp/external_jssp/yiheng_pso/adapter_pso.py", "type": "python"},
    ("jssp", "yiheng_ga"): {"script": "jssp/external_jssp/yiheng_pso/adapter_ga.py", "type": "python"},
    ("jssp", "yiheng_sa"): {"script": "jssp/external_jssp/yiheng_pso/adapter_sa.py", "type": "python"},
    ("jssp", "cair"): {"script": "jssp/external_jssp/cair_per_jsp/adapter.py", "type": "python"},

    ("jssp", "dawoz_seq2seq"): {"script": "jssp/external_jssp/dawoz_seq2seq/adapter.py", "type": "python"},
    ("jssp", "l2d"): {"script": "jssp/external_jssp/L2D/adapter.py", "type": "python"},
    ("jssp", "gnn_scheduler"): {"script": "jssp/external_jssp/gnn_scheduler/adapter.py", "type": "python"},

    ("pfssp", "ortools"): {"script": "pfssp/external_pfssp/ortools/solver_ortools.py", "type": "python"},
    
    ("pfssp", "proyag_ga"): {"script": "pfssp/external_pfssp/proyag_ga/adapter.py", "type": "python"},
    ("pfssp", "aguiar_ig"): {"script": "pfssp/external_pfssp/aguiar_ig/adapter.py", "type": "python"},
    ("pfssp", "omega_ga"): {"script": "pfssp/external_pfssp/omega_pfssp/adapter.py", "type": "python"},
    ("pfssp", "omega_sa"): {"script": "pfssp/external_pfssp/omega_pfssp/adapter.py", "type": "python"},
    ("pfssp", "longkangli_il"): {"script": "pfssp/external_pfssp/longkangli_il/adapter.py", "type": "python"},
    ("pfssp", "simosathan_aco"): {"script": "pfssp/external_pfssp/simosathan_aco/adapter.py", "type": "python"},
    ("pfssp", "wurmen_rl"): {"script": "pfssp/external_pfssp/wurmen_rl/adapter.py", "type": "python"},

    ("tsp", "ortools"): {"script": "TSP/src/sol_tsp.py", "type": "python"},
    ("tsp", "greedy"): {"src": "TSP/src/Zachlanny.cpp", "bin": "bin/tsp_zachlanny", "type": "standalone"},
    ("tsp", "grasp"): {"src": "TSP/src/Grasp-NN.cpp", "bin": "bin/tsp_grasp", "type": "standalone"},
    ("tsp", "tabu"): {"src": "TSP/src/Tabu.cpp", "bin": "bin/tsp_tabu", "type": "standalone"},
    ("tsp", "ga"): {"src": "TSP/src/genetyczny.cpp", "bin": "bin/tsp_ga", "type": "standalone"},

    ("cvrptw", "ortools"): {"script": "CVRPTW/src/solver_cvrptw.py", "type": "python"},
    ("cvrptw", "greedy"): {"src": "CVRPTW/src/zachlanny.cpp", "bin": "bin/cvrptw_greedy", "type": "standalone"},
    ("cvrptw", "grasp"): {"src": "CVRPTW/src/Grasp-CheapestInsertion.cpp", "bin": "bin/cvrptw_grasp", "type": "standalone"},
    ("cvrptw", "grasp_timeoriented"): {"src": "CVRPTW/src/Grasp-TimeOrientedNN.cpp", "bin": "bin/cvrptw_grasp_timeoriented", "type": "standalone"},
    ("cvrptw", "tabu"): {"src": "CVRPTW/src/Tabu.cpp", "bin": "bin/cvrptw_tabu", "type": "standalone"},
    ("cvrptw", "ga"): {"src": "CVRPTW/src/genetyczny.cpp", "bin": "bin/cvrptw_ga", "type": "standalone"},
    
    ("jssp", "hexaly"): {"script": "jssp/external_jssp/hexaly/hexaly_jssp.py", "type": "python"},
    ("pfssp", "hexaly"): {"script": "pfssp/external_pfssp/hexaly/hexaly_pfssp.py", "type": "python"},
}

class SolverStatus(Enum):
    OK = "OK"
    TIMEOUT = "TIMEOUT"
    ERROR = "ERROR"
    NOT_FOUND = "NOT_FOUND"

def natural_key(text):
    return [int(c) if c.isdigit() else c.lower() for c in re.split(r'(\d+)', text)]

def parse_result(stdout_text):
    # Pattern: RESULT: <cost>; <time>
    match = re.search(r"RESULT:\s*([+\-]?\d+(?:\.\d+)?(?:[eE][+\-]?\d+)?);\s*([+\-]?\d+(?:\.\d+)?(?:[eE][+\-]?\d+)?)", stdout_text, re.IGNORECASE)
    if match: 
        return float(match.group(1)), float(match.group(2))
    return None, None

class BenchmarkRunner:
    def __init__(self, args):
        self.args = args
        self.timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.results_dir = Path(args.output) if args.output else RESULTS_DIR
        self.results_dir.mkdir(parents=True, exist_ok=True)
    
    def resolve_config(self, problem, algo_name):
        if (problem, algo_name) in ALGO_MAP:
            return ALGO_MAP[(problem, algo_name)]
        
        potential_keys = [k for (p, k) in ALGO_MAP.keys() if p == problem and k != "unified"]
        potential_keys.sort(key=len, reverse=True)
        
        algo_lower = algo_name.lower()
        for key in potential_keys:
            if algo_lower.startswith(key.lower()):
                 return ALGO_MAP[(problem, key)]

        if (problem, "unified") in ALGO_MAP:
            return ALGO_MAP[(problem, "unified")]
        
        if problem in ["tsp", "cvrptw"]:
            if "timeoriented" in algo_lower: 
                return ALGO_MAP.get((problem, "grasp_timeoriented"))
            elif "grasp" in algo_lower: return ALGO_MAP.get((problem, "grasp"))
            elif "tabu" in algo_lower: return ALGO_MAP.get((problem, "tabu"))
            elif "ga" in algo_lower: return ALGO_MAP.get((problem, "ga"))
            elif any(x in algo_lower for x in ["nn", "cheapest", "farthest", "regret", "greedy", "mst", "insertion"]): 
                return ALGO_MAP.get((problem, "greedy"))

        return None

    def prepare_solver(self, problem, algo_name):
        config = self.resolve_config(problem, algo_name)
        if not config:
            print(f"Error: No configuration found for [{problem}] {algo_name}")
            return None, None

        if config["type"] == "python":
            script_path = Path(config["script"])
            if not script_path.exists():
                print(f"Error: Script not found: {script_path}")
                return None, None
            return "python", script_path

        elif config["type"] in ["unified", "standalone"]:
            src_path = Path(config["src"])
            bin_path = Path(config["bin"])
            if os.name == 'nt' and not str(bin_path).endswith('.exe'):
                bin_path = bin_path.with_name(bin_path.name + ".exe")

            needs_compile = self.args.recompile or not bin_path.exists()
            if not needs_compile:
                if config["type"] == "unified":
                    src_mtime = max(p.stat().st_mtime for p in src_path.glob("*.cpp"))
                else: # standalone
                    src_mtime = src_path.stat().st_mtime
                
                bin_mtime = bin_path.stat().st_mtime
                if bin_mtime < src_mtime:
                    needs_compile = True
            
            if needs_compile:
                bin_path.parent.mkdir(parents=True, exist_ok=True)
                
                if config["type"] == "unified":
                    src_files = list(src_path.glob("*.cpp"))
                else:
                    src_files = [src_path]
                
                cmd = ["g++", "-O3", "-std=c++17"] + [str(p) for p in src_files] + ["-o", str(bin_path)]
                try:
                    subprocess.run(cmd, check=True)
                    print(f"Compilation successful: {bin_path}")
                except subprocess.CalledProcessError:
                    print("Compilation failed!")
                    return None, None
            
            return "native", bin_path
            
        return None, None

    def collect_instances(self, instances_dir):
        instances = []
        base = Path(instances_dir)
        for p in base.rglob("*"):
            if p.is_file() and not p.name.startswith("."):
                instances.append(p)
        instances.sort(key=lambda p: natural_key(str(p)))
        return instances

    def run_single_instance(self, runner_type, exe_path, instance_path, sol_path, log_path, algo_name):
        cmd = []
        if runner_type == "python":
            cmd = [
                sys.executable, str(exe_path),
                str(instance_path),
                str(sol_path),
                str(self.args.time),
                "--problem", self.args.problem,
                "--algo", algo_name,
                "--log", str(log_path)
            ]
            if self.args.problem not in ["jssp", "pfssp"]:
                cmd = [
                    sys.executable, str(exe_path),
                    str(instance_path),
                    str(sol_path),
                    algo_name,
                    str(self.args.time) 
                ]
            
            if self.args.seed and self.args.problem in ["jssp", "pfssp"]:
                 cmd.extend(["--seed", str(self.args.seed)])
                 
        elif runner_type == "native":
            cmd = [
                str(exe_path),
                str(instance_path),
                str(sol_path),
                algo_name.upper(),
                str(self.args.time)
            ]
            if self.args.seed is not None:
                cmd.append(str(self.args.seed))
            
        
        try:
            start_t = time.time()
            result = subprocess.run(
                cmd, 
                capture_output=True, 
                text=True, 
                timeout=self.args.time + 5.0,
                encoding='utf-8',
                errors='replace'
            )
            
            if runner_type == "python" and log_path:
                if not log_path.exists() or log_path.stat().st_size == 0:
                    with open(log_path, "w", encoding='utf-8') as f:
                        lines = result.stdout.splitlines()
                        for line in lines:
                            stripped = line.strip()
                            if not stripped: continue
                            parts = stripped.split()
                            if len(parts) == 2:
                                try:
                                    t_chk = float(parts[0])
                                    v_chk = float(parts[1])
                                    f.write(line + "\n")
                                except ValueError:
                                    pass              
        
            cost, t_raw = parse_result(result.stdout)
            if cost is not None:
                return SolverStatus.OK, cost, t_raw

            if result.returncode != 0:
                return SolverStatus.ERROR, None, None
            
            return SolverStatus.ERROR, None, None
            
        except subprocess.TimeoutExpired:
            return SolverStatus.TIMEOUT, None, None
        except Exception as e:
            return SolverStatus.ERROR, None, None

    def ensure_orlib_format(self, instance_path):
        return instance_path

    def process_task(self, alg, instance, runner_type, exe_path):
        current_results_dir = self.results_dir / f"{self.args.problem}_results" / alg.replace(" ", "_")
        current_results_dir.mkdir(parents=True, exist_ok=True)

        active_inst_path = self.ensure_orlib_format(instance)
        
        rel_path = instance.relative_to(self.args.instances)
        target_base = current_results_dir / rel_path.parent
        target_base.mkdir(parents=True, exist_ok=True)
        
        safe_algo = alg.replace(" ", "_")
        base_name = f"{instance.stem}_{safe_algo}_{self.args.time}"
        
        sol_path = target_base / f"{base_name}_sol.txt"
        log_path = target_base / f"{base_name}.log"
        
        status, cost, t_raw = self.run_single_instance(runner_type, exe_path, active_inst_path, sol_path, log_path, alg)
        
        indicator = "OK" if status == SolverStatus.OK else status.value
        
        t_ns = int(t_raw) if t_raw is not None else 0
        
        print(f"[{indicator:<7}] {alg:<20} {instance.name:<25} -> {cost if cost else '---':<10} ({t_ns:.0f}ns)")

    def execute(self):
        instances = self.collect_instances(self.args.instances)
        if self.args.filter:
            filtered = []
            for p in instances:
                p_str = str(p)
                for f in self.args.filter:
                    if (f.lower().endswith(".txt") or f.lower().endswith(".tsp")):
                        if p.name.lower() == f.lower():
                            filtered.append(p)
                    elif f.lower() in p_str.lower():
                        filtered.append(p)
            instances = sorted(list(set(filtered)), key=lambda p: natural_key(str(p)))
        print(f"Found {len(instances)} instances")

        for alg in self.args.algo:
            print(f"Running Algorithm: {alg}")
            runner_type, exe_path = self.prepare_solver(self.args.problem, alg)
            if not exe_path:
                continue
            for i, inst in enumerate(instances):
                self.process_task(alg, inst, runner_type, exe_path)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--problem", required=True, choices=["jssp", "pfssp", "tsp", "cvrptw"])
    parser.add_argument("--algo", required=True, nargs='+')
    parser.add_argument("--instances", required=True)
    parser.add_argument("--time", type=float, default=5.0)
    parser.add_argument("--recompile", action="store_true")
    parser.add_argument("--filter", nargs='+', help="Filter instances by name")
    parser.add_argument("--seed", type=int, help="Seed")
    parser.add_argument("--output", help="Custom output directory")

    args = parser.parse_args()
    runner = BenchmarkRunner(args)
    runner.execute()
