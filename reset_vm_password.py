# =============================================================================
# Reset VM Password Script
# =============================================================================
# This script reads a list of Azure VMs from a CSV file (vms.csv) and resets
# the local admin password on each VM using the Azure CLI command
# 'az vm user update'. It logs the results (success/failure) for each VM
# into a results CSV file (results.csv).
# =============================================================================

# csv          - Used to read the input CSV (vms.csv) and write the output CSV (results.csv)
# subprocess   - Used to run Azure CLI commands as child processes from Python
# getpass      - Used to securely prompt for the new password without echoing it on screen
# os           - Used to build file paths relative to the script's directory
# datetime     - Used to timestamp each password reset attempt in the results
# json         - Used to parse the instance view JSON from Azure CLI
import csv
import subprocess
import getpass
import os
import json
from datetime import datetime

# Build the full path to vms.csv in the same directory as this script.
# os.path.dirname(__file__) returns the folder where this .py file lives,
# so the CSV files are always located relative to the script, not the working directory.
CSV_FILE = os.path.join(os.path.dirname(__file__), "vms.csv")
RESULTS_FILE = os.path.join(os.path.dirname(__file__), "results.csv")

# The local admin username on the VMs whose password will be reset.
username = "tkinfyazadmin"

# getpass.getpass() prompts for a password without displaying it in the terminal,
# preventing shoulder surfing or accidental exposure in logs.
password = getpass.getpass("Enter new password for VMs: ")

# This list will collect a dict for each VM with the result of the password reset.
# After processing all VMs, it gets written out to results.csv.
results = []

# Open vms.csv and read it as a dictionary reader.
# Each row becomes a dict with keys matching the CSV header: name, rg, subscription.
# newline="" is required on Windows to prevent extra blank rows when reading CSVs.
with open(CSV_FILE, newline="") as f:
    reader = csv.DictReader(f)
    for row in reader:
        # Extract and strip whitespace from each field to avoid issues with
        # trailing spaces or newlines in the CSV data.
        vm_name = row["name"].strip()
        rg = row["rg"].strip()
        subscription = row["subscription"].strip()

        # Check if the VM is running and the agent is ready before attempting
        # the password reset. This avoids errors on stopped/deallocated VMs
        # or VMs where the guest agent isn't responsive.
        check_cmd = [
            "az", "vm", "get-instance-view",
            "--resource-group", rg,
            "--name", vm_name,
            "--subscription", subscription,
            "--query", "{powerState: instanceView.statuses[?starts_with(code, 'PowerState/')].displayStatus | [0], agentStatus: instanceView.vmAgent.statuses[0].displayStatus}",
            "-o", "json"
        ]

        check_result = subprocess.run(check_cmd, capture_output=True, text=True, shell=True)

        if check_result.returncode != 0:
            results.append({
                "name": vm_name,
                "rg": rg,
                "subscription": subscription,
                "status": "Skipped",
                "error": f"Failed to get instance view: {check_result.stderr.strip()}",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            print(f"Skipped {vm_name}: could not retrieve instance view")
            continue

        instance_info = json.loads(check_result.stdout)
        power_state = instance_info.get("powerState", "")
        agent_status = instance_info.get("agentStatus", "")

        if power_state != "VM running" or agent_status != "Ready":
            results.append({
                "name": vm_name,
                "rg": rg,
                "subscription": subscription,
                "status": "Skipped",
                "error": f"VM not eligible: powerState={power_state}, agentStatus={agent_status}",
                "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            })
            print(f"Skipped {vm_name}: powerState={power_state}, agentStatus={agent_status}")
            continue

        # Build the Azure CLI command as a list of arguments.
        # 'az vm user update' resets or updates a user credential on the VM
        # using the VMAccess extension behind the scenes.
        cmd = [
            "az", "vm", "user", "update",
            "--resource-group", rg,
            "--name", vm_name,
            "--username", username,
            "--password", password,
            "--subscription", subscription
        ]

        # subprocess.run() executes the az CLI command and waits for the process to finish.
        # capture_output=True : captures both stdout and stderr so we can inspect them
        # text=True           : returns output as strings instead of bytes
        # shell=True          : required on Windows because 'az' is actually 'az.cmd',
        #                       a batch file that needs the shell to resolve and execute
        result = subprocess.run(cmd, capture_output=True, text=True, shell=True)

        # Check the return code of the az command.
        # returncode == 0 means the command was accepted successfully.
        # Non-zero means something went wrong (e.g., VM not found, permission denied).
        if result.returncode == 0:
            status = "Success"
            error = ""
        else:
            status = "Failed"
            # Capture the error message from stderr for logging in the results CSV.
            error = result.stderr.strip()

        # Append this VM's result as a dict. Each dict becomes one row in results.csv.
        results.append({
            "name": vm_name,
            "rg": rg,
            "subscription": subscription,
            "status": status,
            "error": error,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        })

# Write all results to results.csv.
# "w" mode overwrites any previous results file.
# newline="" prevents Windows from adding extra blank lines between rows.
with open(RESULTS_FILE, "w", newline="") as f:
    # DictWriter maps dict keys to CSV columns using the fieldnames list.
    writer = csv.DictWriter(f, fieldnames=["name", "rg", "subscription", "status", "error", "timestamp"])
    # writeheader() writes the column names as the first row.
    writer.writeheader()
    # writerows() writes all result dicts as CSV rows.
    writer.writerows(results)

# Print the path to the results file so the user knows where to find the output.
print(f"Done. Results saved to {RESULTS_FILE}")
