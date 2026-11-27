# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "0fedea98-575d-4470-a486-bc41567aaabb",
# META       "default_lakehouse_name": "LH_SemanticIntelligence",
# META       "default_lakehouse_workspace_id": "b4cc8842-687b-4848-8b01-458de07bd259",
# META       "known_lakehouses": [
# META         {
# META           "id": "0fedea98-575d-4470-a486-bc41567aaabb"
# META         }
# META       ]
# META     },
# META     "environment": {
# META       "environmentId": "13716e4f-97c6-bdc3-4e8e-afa3ff06e05a",
# META       "workspaceId": "00000000-0000-0000-0000-000000000000"
# META     }
# META   }
# META }

# MARKDOWN ********************

# # NB00 — Project Setup
# Project 05 | Governed NL2DAX & Semantic Model Intelligence
# 
# **Objective:** establish a small persistent repository for DAX Reimagined metadata and benchmark evidence. Compare Custom NL2DAX and Fabric Data Agent first; Power BI Copilot is optional later.
# 
# **Prerequisites:** create `FABRIC_WS_Governed NL2DAX`, assign existing F2, copy/publish the Import model `DAX Reimagined`, create `LH_SemanticIntelligence`, attach it as the default Lakehouse, and start a Fabric PySpark session. A non-schema-enabled Lakehouse is simplest; NB00 works with either because it writes only Files. Confirm permissions for metadata access and Lakehouse writes.
# 
# **Safety:** preview by default; no model edits, fact scans, LLM requests, refreshes, empty Delta tables or destructive operations. NB01 will create actual metadata tables using explicit schemas. A setup pass does not prove XMLA/TOM access or AI eligibility.

# MARKDOWN ********************

# ## 1 — Parameters
# Use exact display names. Change the write flag only after reviewing the preview.

# CELL ********************

pWorkspace = "FABRIC_WS_Governed NL2DAX"
pSemanticModel = "DAX Reimagined"
pLakehouse = "LH_SemanticIntelligence"
pWriteResults = True
pBenchmarkTarget = 20
pEnableCopilotComparison = False

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 2 — Imports and parameter validation
# Semantic Link is included in supported Fabric runtimes. NotebookUtils is Fabric-specific. No Semantic Link Labs install is needed until NB01.

# CELL ********************

# Core imports for configuration, time stamps, IDs, and Fabric integration
import json  # Work with JSON configuration payloads
from datetime import datetime, timezone  # Capture timestamps in UTC
from uuid import UUID  # Validate and normalize GUID/UUID values
import sempy.fabric as fabric  # Semantic Link Fabric helpers (datasets, workspaces, etc.)
import notebookutils  # Fabric-specific helpers (runtime context, lakehouse, filesystem)

# Basic parameter sanity checks — fail fast on obviously invalid input
for value in (pWorkspace, pSemanticModel, pLakehouse):
    # Require each name to be a non-empty string (no None, numbers, or whitespace-only)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Workspace, model and Lakehouse must be nonblank strings")

# Enforce that control flags are true Booleans, not just truthy/falsey values
if type(pWriteResults) is not bool or type(pEnableCopilotComparison) is not bool:
    raise TypeError("Flags must be Boolean")

# Benchmark target must be a positive integer (no zero, negatives, or non-ints)
if type(pBenchmarkTarget) is not int or pBenchmarkTarget < 1:
    raise ValueError("Benchmark target must be a positive integer")


def guid(value):
    """Return a canonical UUID string for *value*.

    This normalizes different representations (uppercase/lowercase, with/without braces)
    and raises ValueError if *value* is not a valid UUID. Using a canonical form avoids
    subtle mismatches when comparing IDs from different sources.
    """
    # Wrap in str() to accept UUID objects or raw strings interchangeably
    return str(UUID(str(value)))


# Accumulate all validation and acceptance checks for later reporting
checks = []


def check(name, ok, detail):
    """Record a named check and raise if it fails.

    Parameters
    ----------
    name : str
        Short label describing what is being validated (e.g. "Notebook workspace").
    ok : bool
        Truthy value indicating whether the check passed.
    detail : Any
        Additional context recorded with the check (e.g. IDs or an explanation).
    """
    # Store the outcome in a simple list of dicts for tabular display later
    checks.append({"Check": name, "Pass": bool(ok), "Detail": str(detail)})

    # Abort immediately on failure so we do not proceed with a misconfigured setup
    if not ok:
        raise RuntimeError(f"{name}: {detail}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 3 — Verify workspace and default Lakehouse
# Resolve the intended workspace explicitly. The runtime context identifies the notebook and its actual default Lakehouse. Guard against writing to an unrelated project.

# CELL ********************

# Resolve the intended workspace ID from its display name and normalize as UUID
workspace_id = guid(fabric.resolve_workspace_id(pWorkspace))

# Capture the runtime context (current notebook, workspace, default lakehouse, etc.)
context = notebookutils.runtime.context

# Verify that the notebook is actually running in the expected workspace
check(
    "Notebook workspace",
    guid(fabric.get_notebook_workspace_id()) == workspace_id,
    pWorkspace,
)

# Retrieve lakehouse metadata by name within the resolved workspace
lakehouse = notebookutils.lakehouse.get(pLakehouse, workspaceId=workspace_id)

# Normalize the lakehouse ID to a canonical UUID string
lakehouse_id = guid(lakehouse["id"])

# Ensure that some default Lakehouse is attached to this notebook session
check(
    "Default Lakehouse attached",
    bool(context.get("defaultLakehouseId")),
    "Attach the intended Lakehouse and restart the session if necessary",
)

# Confirm that the attached default Lakehouse is the one we resolved above
check(
    "Default Lakehouse identity",
    guid(context["defaultLakehouseId"]) == lakehouse_id,
    pLakehouse,
)

# Use an explicit OneLake URI for project storage instead of relying on relative paths.
# This makes the target location unambiguous and independent of the current working dir.
root = (
    f"abfss://{workspace_id}@onelake.dfs.fabric.microsoft.com/"
    f"{lakehouse_id}/Files/governed_nl2dax"
)

# Surface the chosen project storage root so the user can verify where files will land
print("Project storage:", root)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 4 — Discover and pin the semantic model
# Listing datasets retrieves item metadata, not fact rows. Exact name matching prevents silently selecting the wrong model.

# CELL ********************

# List all semantic models (datasets) in the target workspace
models = fabric.list_datasets(workspace=workspace_id)

# Guard against changes in the Semantic Link inventory schema
if not {"Dataset Name", "Dataset ID"}.issubset(models.columns):
    raise RuntimeError(
        f"Unexpected Semantic Link inventory columns: {list(models.columns)}"
    )

# Filter to rows whose dataset name exactly matches the requested semantic model
matches = models.loc[models["Dataset Name"] == pSemanticModel]

# Require exactly one semantic model with the given name (no zero or multiple matches)
check(
    "Unique semantic model",
    len(matches) == 1,
    f"Expected one exact match for {pSemanticModel!r}; found {len(matches)}",
)

# Normalize the selected model's ID and keep it for later configuration
model_id = guid(matches.iloc[0]["Dataset ID"])

# Show the chosen semantic model so the user can visually confirm the selection
display(matches[["Dataset Name", "Dataset ID"]])

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 5 — Plan the repository
# Folders separate restricted inventories, AI-ready context, prompts and evaluation evidence. They are organizational boundaries, not access-control boundaries. Use workspace and item permissions; do not store secrets or sensitive result rows. The table registry is a plan, not a set of created tables.

# CELL ********************

folders = ["config", "metadata", "semantic_context", "prompts", "evaluation", "exports"]
table_plan = {
    "sm_tables": "NB01", "sm_columns": "NB01", "sm_measures": "NB01",
    "sm_relationships": "NB01", "sm_hierarchies": "NB01",
    "sm_dependencies": "NB01", "sm_disconnected_tables": "NB01",
    "sm_calculation_groups": "NB01", "sm_dax_patterns": "NB01",
    "sm_model_profile": "NB01", "nl2dax_baseline": "NB02",
    "sm_governance": "NB03", "nl2dax_evaluation": "Later evaluation"
}
config = {
    "schema_version": 1,
    "project": "05_Governed_NL2DAX",
    "workspace": {"name": pWorkspace, "id": workspace_id},
    "semantic_model": {"name": pSemanticModel, "id": model_id},
    "lakehouse": {"name": pLakehouse, "id": lakehouse_id},
    "files_root": root,
    "folders": folders,
    "planned_tables": table_plan,
    "evaluation": {"benchmark_target": pBenchmarkTarget,
                   "approaches": ["Custom NL2DAX", "Fabric Data Agent"] +
                   (["Power BI Copilot"] if pEnableCopilotComparison else [])},
    "policy": {"model_readonly": True, "explicit_ai_approval_required": True,
               "allow_business_data_copy": False, "store_secrets": False}
}
config_path = f"{root}/config/project_config.json"
print(json.dumps(config, indent=2))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 6 — Safe initialization
# Preview never writes. Live mode creates missing folders and a single configuration file. Existing matching configuration is reused. If configuration differs, stop rather than overwrite; review and version it deliberately. Run setup with a single writer (not concurrently).

# CELL ********************

# Shorthand for Fabric filesystem helpers (backed by the default Lakehouse / OneLake)
fs = notebookutils.fs

# Check whether a configuration file already exists at the planned location
exists = fs.exists(config_path)

if exists:
    # Configuration is small; read at most 1 MiB to avoid large transfers.
    raw = fs.head(config_path, 1024 * 1024)
    previous = json.loads(raw)  # Parse existing JSON configuration

    # Do not silently overwrite a different configuration; require an exact match.
    check(
        "Existing configuration matches",
        previous == config,
        "Configuration differs. Review existing file; do not overwrite automatically.",
    )

# In preview mode, never write anything — only report what would have happened
if not pWriteResults:
    print("PREVIEW — no folders or files created")

else:
    # Live mode: create any missing folders under the project root
    for folder in folders:
        path = f"{root}/{folder}"  # Full ABFSS path for the folder

        # Create the folder only if it does not already exist (idempotent behavior)
        if not fs.exists(path):
            fs.mkdirs(path)

        # Verify that the folder now exists and record the check outcome
        check(f"Folder {folder}", fs.exists(path), path)

    # If no configuration file exists yet, write the planned configuration once
    if not exists:
        fs.put(config_path, json.dumps(config, indent=2), False)

    # Confirm that the configuration file is present
    check("Configuration exists", fs.exists(config_path), config_path)

    # Read the configuration back and confirm it matches the in-memory version
    round_trip = json.loads(fs.head(config_path, 1024 * 1024))
    check(
        "Configuration round-trip",
        round_trip == config,
        "Read-back matches intended configuration",
    )

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 7 — Acceptance summary
# A preview pass proves discovery and identity checks only. A live pass additionally verifies the persistent configuration. No model metadata tables are created here.

# CELL ********************

import pandas as pd
summary = {
    "Status": "SETUP_PASS" if pWriteResults else "PREVIEW_PASS",
    "Workspace": pWorkspace,
    "SemanticModel": pSemanticModel,
    "Lakehouse": pLakehouse,
    "ConfigPath": config_path,
    "ChecksPassed": sum(c["Pass"] for c in checks),
    "ChecksTotal": len(checks),
    "DeltaTablesCreated": 0,
    "ModelModified": False,
    "UTC": datetime.now(timezone.utc).isoformat()
}
display(pd.DataFrame(checks))
print(json.dumps(summary, indent=2))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 8 — Next step
# After `PREVIEW_PASS`, set `pWriteResults = True` and Run all. After `SETUP_PASS`, rerun to demonstrate idempotency. Share the summary (redact IDs if desired). NB01 will read the pinned configuration, verify the target identities again, and extract structural/computational metadata into versioned Delta tables. Governance approvals and benchmark questions are separate later deliverables.
# 
# References: [Semantic Link API](https://learn.microsoft.com/en-us/python/api/semantic-link-sempy/sempy.fabric), [NotebookUtils runtime context](https://learn.microsoft.com/en-us/fabric/data-engineering/notebookutils/notebookutils-runtime), [Lakehouse utilities](https://learn.microsoft.com/en-us/fabric/data-engineering/notebookutils/notebookutils-lakehouse).
