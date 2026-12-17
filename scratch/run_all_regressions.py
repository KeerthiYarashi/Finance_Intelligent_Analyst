import subprocess
import sys
import os

def run_script(script_path):
    print(f"Running {script_path}...")
    try:
        # Use sys.executable to ensure we use the same Python environment
        result = subprocess.run([sys.executable, "-u", script_path], check=True, capture_output=True, text=True)
        print(f"PASS: {script_path}")
        return True
    except subprocess.CalledProcessError as e:
        print(f"FAIL: {script_path}")
        print(f"Return code: {e.returncode}")
        print("--- STDOUT ---")
        print(e.stdout)
        print("--- STDERR ---")
        print(e.stderr)
        return False

def main():
    scripts_to_run = [
        "scratch/test_parser.py",         # Phase 4/5
        "scratch/verify_phase_6.py",      # Phase 6
        "scratch/test_phase7.py",         # Phase 7
        "scratch/test_phase8.py",         # Phase 8
        "scratch/test_phase9.py",         # Phase 9
        "scratch/test_phase10.py"         # Phase 10
    ]
    
    all_passed = True
    results = {}
    
    for script in scripts_to_run:
        if not os.path.exists(script):
            print(f"WARNING: Script {script} not found, skipping.")
            results[script] = "SKIPPED (Not found)"
            continue
            
        passed = run_script(script)
        if passed:
            results[script] = "PASS"
        else:
            results[script] = "FAIL"
            all_passed = False
            break # Stop on first failure as requested

    print("\n" + "="*50)
    print("REGRESSION TEST SUMMARY")
    print("="*50)
    for script, status in results.items():
        print(f"{script}: {status}")

    if all_passed:
        print("\nALL REGRESSIONS PASSED.")
    else:
        print("\nREGRESSION(S) FAILED. STOPPING.")
        sys.exit(1)

if __name__ == "__main__":
    main()
