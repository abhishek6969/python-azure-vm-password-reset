# Reset VM Password

Bulk Azure VM local-admin password reset tool. Reads a list of VMs from a CSV file, validates each VM is running with a healthy guest agent, then resets the local administrator password using Azure CLI (`az vm user update`). Results are logged to a CSV report.

> **Note:** This script has been tested and verified in a live production environment and works as expected. The data included in this repository (`vms.csv`, `results.csv`) is simulated for demonstration and privacy purposes.

---

## Overview

This project automates password rotation for a local admin account across many Azure VMs in one run. It is designed for operations teams that need to periodically reset credentials on large VM fleets spanning multiple subscriptions and resource groups.

### Flow

```
vms.csv  ──►  reset_vm_password.py  ──►  results.csv
               │
               ├─ For each VM:
               │   1. Query instance view (power state + agent status)
               │   2. Skip if VM is not running or agent is not ready
               │   3. Run `az vm user update` to reset the password
               │   4. Record Success / Failed / Skipped with timestamp
               │
               └─ Write all results to results.csv
```

### Outputs

| File | Description |
|------|-------------|
| `results.csv` | One row per VM with columns: `name`, `rg`, `subscription`, `status`, `error`, `timestamp` |

Status values: **Success**, **Failed**, **Skipped**.

---

## Data Simulation

The `vms.csv` and `results.csv` files included in this repository contain **simulated data**. The VM names, subscription IDs, and resource groups have been replaced with anonymized, generated values (e.g., `vm-1`, `sub-1`, `rg-1`).

This has been done to protect sensitive information while still providing a realistic example of the script's input and output formats. The relationships and structure of the original data are preserved.

---

## Prerequisites

| Requirement | Details |
|-------------|---------|
| Python | 3.8+ |
| Azure CLI | Installed and available on `PATH` (`az --version`) |
| Azure Login | Authenticated session (`az login`) with access to all target subscriptions |
| OS | Windows (script uses `shell=True` for `az.cmd` resolution) |

---

## Setup

1. **Clone / copy** this folder to your machine.
2. **Install Python 3.8+** if not already present.
3. **Install Azure CLI** — https://learn.microsoft.com/en-us/cli/azure/install-azure-cli
4. **Authenticate** — run `az login` and ensure your account has the required RBAC role (e.g., *Virtual Machine Contributor*) on each target subscription.
5. **Populate `vms.csv`** with the VMs to process (see format below).
6. **Run the script** — you will be prompted to enter the new password (input is hidden):
   ```powershell
   python reset_vm_password.py
   ```
7. **Review** `results.csv` for the outcome of each VM.

### `vms.csv` Format

```csv
name,subscription,rg
vm.appsrv.prod,BA.PT.EM.CPT.Automation.Prod,rg.t1.appsrv.prod
```

- `name` — Azure VM resource name
- `subscription` — Subscription name or ID
- `rg` — Resource group name

---

## File Inventory

| File | Purpose |
|------|---------|
| `reset_vm_password.py` | Main script — reads VMs, validates state, resets passwords, writes results |
| `vms.csv` | Input — list of target VMs with subscription and resource group |
| `results.csv` | Output — per-VM result log with status and timestamps |
| `requirements.txt` | Python dependencies (stdlib only — no third-party packages) |
| `.gitignore` | Git ignore rules for Python, IDE, and OS artifacts |
| `README.md` | This file — high-level project overview |
| `README_TECHNICAL.md` | Detailed technical documentation of the script internals |

---

## Security Note

> The script uses `getpass.getpass()` to prompt for the password at runtime — no credentials are stored in source code. For fully unattended operation, consider integrating with Azure Key Vault instead.
