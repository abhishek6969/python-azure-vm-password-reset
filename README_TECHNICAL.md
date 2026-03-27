# Reset VM Password — Technical Documentation

Detailed technical reference for `reset_vm_password.py`. For a high-level overview, see [README.md](README.md).

---

## Script: `reset_vm_password.py`

### Purpose

Iterates over every VM listed in `vms.csv`, checks whether the VM is in a state that supports credential updates, and if so, resets the local admin password via Azure CLI's VMAccess extension.

---

### Imports

| Module | Standard Library | Usage |
|--------|:---:|-------|
| `csv` | Yes | Read `vms.csv` (DictReader) and write `results.csv` (DictWriter) |
| `subprocess` | Yes | Execute Azure CLI commands (`az vm get-instance-view`, `az vm user update`) |
| `getpass` | Yes | Securely prompt the operator for the new password at runtime (input not echoed) |
| `os` | Yes | Construct file paths relative to the script directory (`os.path.dirname(__file__)`) |
| `json` | Yes | Parse JSON output from `az vm get-instance-view` |
| `datetime` | Yes | Timestamp each operation in `results.csv` |

---

### Constants & Variables

| Name | Type | Description |
|------|------|-------------|
| `CSV_FILE` | `str` | Absolute path to `vms.csv`, resolved relative to the script location |
| `RESULTS_FILE` | `str` | Absolute path to `results.csv`, resolved relative to the script location |
| `username` | `str` | Local admin account name to update (`tkinfyazadmin`) |
| `password` | `str` | New password value — prompted securely at runtime via `getpass.getpass()` |
| `results` | `list[dict]` | Accumulates one dict per VM; written to CSV at the end |

---

### Execution Flow

#### 1. Read Input CSV

```python
with open(CSV_FILE, newline="") as f:
    reader = csv.DictReader(f)
```

Opens `vms.csv` with `newline=""` (required on Windows to prevent double line breaks). `DictReader` maps each row to a dict using the header (`name`, `subscription`, `rg`).

#### 2. Per-VM Processing Loop

For each row in `vms.csv`:

##### 2a. Validate VM State

```
az vm get-instance-view
    --resource-group <rg>
    --name <vm_name>
    --subscription <subscription>
    --query "{powerState: ..., agentStatus: ...}"
    -o json
```

The `--query` JMESPath extracts:
- `powerState` — from `instanceView.statuses` where `code` starts with `PowerState/`
- `agentStatus` — from `instanceView.vmAgent.statuses[0].displayStatus`

**Skip conditions** (status = `Skipped`):
- `az` command returns non-zero (e.g., VM not found, auth failure)
- `powerState` ≠ `"VM running"`
- `agentStatus` ≠ `"Ready"`

This pre-check prevents wasted time and misleading errors on deallocated or agent-less VMs.

##### 2b. Reset Password

```
az vm user update
    --resource-group <rg>
    --name <vm_name>
    --username <username>
    --password <password>
    --subscription <subscription>
```

Uses the **VMAccess extension** under the hood. `subprocess.run()` is called with:
- `capture_output=True` — captures stdout/stderr
- `text=True` — returns strings not bytes
- `shell=True` — required on Windows because `az` resolves to `az.cmd`

##### 2c. Record Result

Each VM is appended to the `results` list as a dict:

```python
{
    "name": vm_name,
    "rg": rg,
    "subscription": subscription,
    "status": "Success" | "Failed" | "Skipped",
    "error": "",          # or stderr / skip reason
    "timestamp": "YYYY-MM-DD HH:MM:SS"
}
```

#### 3. Write Results CSV

```python
with open(RESULTS_FILE, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=[...])
    writer.writeheader()
    writer.writerows(results)
```

Overwrites `results.csv` with the complete result set. Columns: `name`, `rg`, `subscription`, `status`, `error`, `timestamp`.

---

### Data Flow Diagram

```
┌──────────┐        ┌──────────────────────────┐        ┌─────────────┐
│ vms.csv  │──CSV──►│  reset_vm_password.py    │──CSV──►│ results.csv │
└──────────┘        │                          │        └─────────────┘
                    │  For each VM:            │
                    │   ├─ az vm get-instance─► Azure API
                    │   │   (check power+agent)│
                    │   └─ az vm user update──► Azure API
                    │       (reset password)   │
                    └──────────────────────────┘
```

---

### Error Handling

| Scenario | Behaviour |
|----------|-----------|
| `az vm get-instance-view` fails (non-zero exit) | Row recorded as `Skipped` with stderr in `error` column |
| VM deallocated / agent not ready | Row recorded as `Skipped` with diagnostic message |
| `az vm user update` fails (non-zero exit) | Row recorded as `Failed` with stderr in `error` column |
| `vms.csv` missing or malformed | Unhandled — script raises an exception |

---

### Security Notes

1. **Password input** — The `password` variable is set via `getpass.getpass()`, which prompts at runtime without echoing. For fully unattended runs, consider Azure Key Vault integration.
2. **shell=True** — Required for Windows `az.cmd` resolution. Command arguments are built as a list (not interpolated into a string), which limits shell injection risk, but switching to `shell=False` with the full path to `az.cmd` would be more secure.
3. **Credentials in results.csv** — The results file does not contain passwords, only status and error messages. Ensure `results.csv` is not committed to Git (covered by `.gitignore`).

---

### Possible Improvements

- Integrate with Azure Key Vault for fully unattended password rotation.
- Parallelize VM processing with `concurrent.futures.ThreadPoolExecutor`.
