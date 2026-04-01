import argparse
import subprocess
import os
import sys
from pathlib import Path

VERIFIERS = {
    "jssp": {
        "src": "jssp/tools_src/verifier.cpp",
        "bin": "bin/jssp_verifier.exe",
        "type": "cpp"
    },
    "pfssp": {
        "src": "pfssp/tools_src/verifier.cpp",
        "bin": "bin/pfssp_verifier.exe",
        "type": "cpp"
    },
    "tsp": {
        "script": "TSP/tools_src/TSP-sprawdzarka.py",
        "type": "python"
    },
    "cvrptw": {
        "script": "CVRPTW/src_tools/CVRPTW-sprawdzarka.py",
        "type": "python"
    }
}

def compile_verifier(problem):
    config = VERIFIERS.get(problem)
    if not config or config["type"] != "cpp":
        return None

    src_path = Path(config["src"])
    bin_path = Path(config["bin"])
    
    if not src_path.exists():
        print(f"Error: Source file {src_path} not found.")
        sys.exit(1)

    needs_compile = not bin_path.exists()
    if not needs_compile:
        if src_path.stat().st_mtime > bin_path.stat().st_mtime:
            needs_compile = True
            
    if needs_compile:
        print(f"Compiling verifier for {problem}")
        bin_path.parent.mkdir(parents=True, exist_ok=True)
        cmd = ["g++", "-O3", "-std=c++17", str(src_path), "-o", str(bin_path)]
        try:
            subprocess.run(cmd, check=True)
            print(f"Compilation successful: {bin_path}")
        except subprocess.CalledProcessError:
            print("Compilation failed")
            sys.exit(1)

    return bin_path

def verify_solution(verifier_cmd, instance_path, solution_path, problem_type):
    cmd = verifier_cmd + [str(instance_path), str(solution_path)]
    
    try:
        result = subprocess.run(cmd, capture_output=True, text=True)
        output = result.stdout
        is_ok = False
        
        if result.returncode != 0:
            return False, output

        if problem_type == "tsp":
            is_ok = "OK" in output
        elif problem_type == "cvrptw":
            is_ok = "OK" in output
        else:
            is_ok = result.returncode == 0
            
        return is_ok, output

    except Exception as e:
        return False, str(e)

def main():
    parser = argparse.ArgumentParser(description="Unified Solution Verifier")
    parser.add_argument("--problem", required=True, choices=["jssp", "pfssp", "tsp", "cvrptw"])
    parser.add_argument("--instances", required=True, help="Directory containing instance files")
    parser.add_argument("--output", required=True, help="Directory containing result files")
    parser.add_argument("--filter", help="Filter by instance name")
    parser.add_argument("--verbose", "-v", action="store_true", help="Show full verification logs")
    args = parser.parse_args()

    problem = args.problem
    
    verifier_cmd = []
    config = VERIFIERS[problem]
    
    if config["type"] == "cpp":
        bin_path = compile_verifier(problem)
        verifier_cmd = [str(bin_path)]
    else:
        script_path = Path(config["script"])
        if not script_path.exists():
            print(f"Error: Verifier script {script_path} not found.")
            sys.exit(1)
        verifier_cmd = ["python", str(script_path)]

    results_dir = Path(args.output)
    solution_files = list(results_dir.rglob("*_sol.txt"))
    
    if args.filter:
        solution_files = [f for f in solution_files if args.filter in f.name]
        
    print(f"Found {len(solution_files)} solutions to verify")
    if not solution_files:
        return

    passed = 0
    failed = 0
    
    print(f"{'Status':<10} | {'Instance':<20} | {'Algorithm':<20}")
    all_instances = [f for f in Path(args.instances).rglob("*") if f.is_file()]
    
    for sol_path in solution_files:
        matched_instance = None
        
        for inst_path in sorted(all_instances, key=lambda x: len(x.stem), reverse=True):
             if sol_path.name.startswith(inst_path.stem + "_"):
                 matched_instance = inst_path
                 break
        if not matched_instance:
             for inst_path in all_instances:
                 if inst_path.stem in sol_path.name:
                     matched_instance = inst_path
                     break

        if not matched_instance:
            print(f"{'SKIP':<10} | {'?':<20} | {sol_path.name} (Instance not found)")
            continue

        algo_name = sol_path.parent.name
        
        is_ok, output = verify_solution(verifier_cmd, matched_instance, sol_path, problem)
        
        status_str = "PASS" if is_ok else "FAIL"
        print(f"{status_str:<10} | {matched_instance.stem:<20} | {algo_name:<20}")
        
        if not is_ok or args.verbose:
            print(f"\nVerification Log for {sol_path.name}:    {output}\n")
            
        if is_ok:
            passed += 1
        else:
            failed += 1
            try:
                new_name = sol_path.stem + "_FAILED" + sol_path.suffix
                new_path = sol_path.with_name(new_name)
                sol_path.rename(new_path)
                print(f"Renamed failed file to: {new_path.name}")
            except OSError as e:
                print(f"Error renaming file {sol_path.name}: {e}")

    print(f"Verification Complete, Passed: {passed}, Failed: {failed}")

if __name__ == "__main__":
    main()
