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
# META     }
# META   }
# META }

# MARKDOWN ********************

# # NB02 — Governed Baseline
# DAX Reimagined | Project 05
# 
# Build candidate reference results, not certified truth. No LLM calls or model changes. Run with pExecuteQueries=False for preview or True for query execution. Review results, then set approval and write parameters in Section 5 and run that cell alone. Keep baseline restricted; do not feed held-out questions to AI.

# CELL ********************

pExecuteQueries = True
pSnapshotId = "1fd1997c-7ba4-4e92-b55b-08d7b967019b"
pSchema = ""  # set for schema-enabled Lakehouse
pMaxRows = 500
pConfigPath = "/lakehouse/default/Files/governed_nl2dax/config/project_config.json"

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 1. Read the project contract and completed manifest
# Use explicit snapshot and model IDs. No assumption that a metadata snapshot freezes business data.

# CELL ********************

import json, re, uuid, time, math
from datetime import datetime, timezone
import pandas as pd
import sempy.fabric as fabric
import notebookutils
from pyspark.sql import functions as F
from pyspark.sql.types import StructType, StructField, StringType

# Ensure control flags are valid boolean types so later checks behave predictably
assert type(pExecuteQueries) is bool

# Validate optional schema name (if provided) to be a legal SQL identifier
assert not pSchema or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", pSchema)

# Load project configuration for workspace, semantic model, and file roots
with open(pConfigPath) as f:
    cfg = json.load(f)

workspace_id = cfg["workspace"]["id"]
model_id = cfg["semantic_model"]["id"]

# Hard safety checks: ensure we are targeting the expected semantic model only
assert cfg["semantic_model"]["name"] == "DAX Reimagined"
assert model_id == "d55156c1-1937-447f-beaf-bc73aa1b0e40"

# Verify snapshot manifest for the requested semantic model and snapshot id
root = cfg["files_root"]
manifest = json.loads(
    notebookutils.fs.head(f"{root}/metadata/{pSnapshotId}_manifest.json", 1000000)
)
assert manifest["Status"] == "COMPLETE"
assert manifest["SnapshotId"] == pSnapshotId and manifest["SemanticModelId"] == model_id


def tbl(name: str) -> str:
    """Return a table name, optionally qualified with the configured schema.

    Parameters
    ----------
    name : str
        Base table name (e.g. "sm_measures").

    Returns
    -------
    str
        Either "name" (no schema configured) or "<schema>.name" when
        a non-empty `pSchema` is set.
    """
    return f"{pSchema}.{name}" if pSchema else name


def snapshot(name: str) -> pd.DataFrame:
    """Load a filtered metadata snapshot as a pandas DataFrame.

    The function reads from a Spark table (optionally schema-qualified
    via :func:`tbl`) and filters rows to the current `pSnapshotId` and
    `model_id`, then materializes the result as pandas for downstream
    non-distributed processing.

    Parameters
    ----------
    name : str
        Logical table name to read (for example "sm_measures").

    Returns
    -------
    pandas.DataFrame
        Snapshot-subset of the requested table, filtered to the
        configured SnapshotId and SemanticModelId.
    """
    return (
        spark.table(tbl(name))
        .where(
            (F.col("SnapshotId") == pSnapshotId)
            & (F.col("SemanticModelId") == model_id)
        )
        .toPandas()
    )

# Validate measures snapshot row-count matches the manifest expectation.
# This is a guard that the snapshot we are about to use is consistent.
measures = snapshot("sm_measures")
assert len(measures) == manifest["RowCounts"]["sm_measures"]
print("Snapshot verified", pSnapshotId, "Measures", len(measures))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 2. Benchmark catalog
# 16 executable candidates; two blocked diagnostics; two clarification tests. Queries deliberately avoid inventing selector values or compensation formulas. Independent checks are partial, not business certification.

# CELL ********************

cases = [{'CaseId': 'Q01', 'Domain': 'Sales', 'Question': 'What is total revenue across all available data?', 'Measure': 'Revenue', 'ReferenceDAX': 'EVALUATE ROW("Value", [Revenue])', 'IndependentDAX': 'EVALUATE ROW("Value", SUM(FactSales[SalesAmount]))', 'ReviewNote': '', 'PlanStatus': 'READY'}, {'CaseId': 'Q02', 'Domain': 'Sales', 'Question': 'What is total quantity sold by calendar year?', 'Measure': 'Total Quantity', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Total Quantity]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", SUM(FactSales[OrderQuantity])) ORDER BY DimDate[CalendarYear]', 'ReviewNote': '', 'PlanStatus': 'READY'}, {'CaseId': 'Q03', 'Domain': 'Profitability', 'Question': 'What is gross margin percentage overall?', 'Measure': 'Gross Margin %', 'ReferenceDAX': 'EVALUATE ROW("Value", [Gross Margin %])', 'IndependentDAX': 'EVALUATE ROW("Value", DIVIDE(SUM(FactSales[SalesAmount])-SUM(FactSales[TotalProductCost]), SUM(FactSales[SalesAmount])))', 'ReviewNote': 'Confirm Gross Profit business definition.', 'PlanStatus': 'READY'}, {'CaseId': 'Q04', 'Domain': 'Budget', 'Question': 'What is revenue budget by calendar year?', 'Measure': 'Revenue Budget', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Revenue Budget]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': '', 'ReviewNote': 'Review virtual date filtering and budget grain.', 'PlanStatus': 'READY'}, {'CaseId': 'Q05', 'Domain': 'Budget', 'Question': 'What is revenue variance against budget by calendar year?', 'Measure': 'Revenue vs Budget', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Revenue vs Budget]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", IF(NOT ISBLANK([Revenue Budget]), [Revenue]-[Revenue Budget])) ORDER BY DimDate[CalendarYear]', 'ReviewNote': '', 'PlanStatus': 'READY'}, {'CaseId': 'Q06', 'Domain': 'Growth', 'Question': 'What is the growth target by calendar year?', 'Measure': 'Revenue Growth Target %', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Revenue Growth Target %]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': '', 'ReviewNote': 'Target uses average and TREATAS; confirm weighting.', 'PlanStatus': 'READY'}, {'CaseId': 'Q07', 'Domain': 'Time', 'Question': 'What was prior-year revenue by calendar year?', 'Measure': 'Revenue PY', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Revenue PY]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': '', 'ReviewNote': 'Review date coverage and blank prior years.', 'PlanStatus': 'READY'}, {'CaseId': 'Q08', 'Domain': 'Time', 'Question': 'What is revenue year-over-year percentage by calendar year?', 'Measure': 'Revenue YoY %', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Revenue YoY %]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", DIVIDE([Revenue]-[Revenue PY],[Revenue PY])) ORDER BY DimDate[CalendarYear]', 'ReviewNote': '', 'PlanStatus': 'READY'}, {'CaseId': 'Q09', 'Domain': 'Selector', 'Question': 'Using the sales metric selector, show Profit by calendar year.', 'Measure': '3 Dynamic Metric', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], TREATAS({"Profit"}, MetricSelector_Sales[MetricLabel]), "Value", [3 Dynamic Metric]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Total Profit]) ORDER BY DimDate[CalendarYear]', 'ReviewNote': '', 'PlanStatus': 'READY'}, {'CaseId': 'Q10', 'Domain': 'Selector', 'Question': 'Using the sales metric selector, show Quantity by calendar year.', 'Measure': '3 Dynamic Metric', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], TREATAS({"Quantity"}, MetricSelector_Sales[MetricLabel]), "Value", [3 Dynamic Metric]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Total Quantity]) ORDER BY DimDate[CalendarYear]', 'ReviewNote': '', 'PlanStatus': 'READY'}, {'CaseId': 'Q11', 'Domain': 'Selector', 'Question': 'Using the model-defined YTD window and Revenue selector, what is the result?', 'Measure': '4 Dynamic Metric over Window Period', 'ReferenceDAX': 'EVALUATE ROW("Value", CALCULATE([4 Dynamic Metric over Window Period], TREATAS({"Revenue"}, MetricSelector_Sales[MetricLabel]), TREATAS({"YTD"}, DateRangeSelector[PeriodLabel])))', 'IndependentDAX': '', 'ReviewNote': 'Window ends at maximum model date, not today.', 'PlanStatus': 'READY'}, {'CaseId': 'Q12', 'Domain': 'Campaign', 'Question': 'What is campaign spend by calendar year?', 'Measure': 'Campaign Spend', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimDate[CalendarYear], "Value", [Campaign Spend]) ORDER BY DimDate[CalendarYear]', 'IndependentDAX': '', 'ReviewNote': 'Virtual year-date key filtering.', 'PlanStatus': 'READY'}, {'CaseId': 'Q13', 'Domain': 'Campaign', 'Question': 'What is campaign ROI by promotion?', 'Measure': 'Campaign ROI', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimPromotion[PromotionName], "Value", [Campaign ROI]) ORDER BY DimPromotion[PromotionName]', 'IndependentDAX': '', 'ReviewNote': 'Spend-weighted ROI; inspect results independently.', 'PlanStatus': 'READY'}, {'CaseId': 'Q14', 'Domain': 'Campaign', 'Question': 'Using the campaign metric selector, show Sales by promotion.', 'Measure': 'CampaignMetric(Switch)', 'ReferenceDAX': 'EVALUATE SUMMARIZECOLUMNS(DimPromotion[PromotionName], TREATAS({"Sales"}, MetricSelector_Campaigns[Metric]), "Value", [CampaignMetric(Switch)]) ORDER BY DimPromotion[PromotionName]', 'IndependentDAX': 'EVALUATE SUMMARIZECOLUMNS(DimPromotion[PromotionName], "Value", [Campaign Incremental Sales]) ORDER BY DimPromotion[PromotionName]', 'ReviewNote': '', 'PlanStatus': 'READY'}, {'CaseId': 'Q15', 'Domain': 'Virtual filters', 'Question': 'What is total sales for Bikes?', 'Measure': 'Sales for Bikes (Fixed)', 'ReferenceDAX': 'EVALUATE ROW("Value", [Sales for Bikes (Fixed)])', 'IndependentDAX': 'EVALUATE ROW("Value", CALCULATE([Total Sales], DimProduct[Category]="Bikes"))', 'ReviewNote': 'Learning example; compare independently; do not certify by name.', 'PlanStatus': 'READY'}, {'CaseId': 'Q16', 'Domain': 'Ranking', 'Question': 'Show top five promotions by incremental margin, breaking ties by promotion name.', 'Measure': 'Campaign Incremental Margin', 'ReferenceDAX': 'EVALUATE TOPN(5, SUMMARIZECOLUMNS(DimPromotion[PromotionName], "Value", [Campaign Incremental Margin]), [Value], DESC, DimPromotion[PromotionName], ASC) ORDER BY [Value] DESC, DimPromotion[PromotionName]', 'IndependentDAX': '', 'ReviewNote': 'Avoid suspect dynamic rank; validate tie policy.', 'PlanStatus': 'READY'}, {'CaseId': 'Q17', 'Domain': 'Currency', 'Question': 'What is total sales converted to USD using the model currency selector?', 'Measure': 'Total Sales Converted', 'ReferenceDAX': '', 'IndependentDAX': '', 'ReviewNote': 'FactCurrencyRate in expression differs from FactCurrency in inventory. Resolve live metadata before execution.', 'PlanStatus': 'BLOCKED'}, {'CaseId': 'Q18', 'Domain': 'Ranking', 'Question': 'Using the dynamic campaign ranking measure, rank promotions by ROI.', 'Measure': 'CampaignRank(Dynamic)', 'ReferenceDAX': '', 'IndependentDAX': '', 'ReviewNote': 'RANKX uses scalar variable; order argument occupies value slot. Validate/fix separately.', 'PlanStatus': 'BLOCKED'}, {'CaseId': 'Q19', 'Domain': 'Compensation', 'Question': 'What is total earned sales rep commission?', 'Measure': '', 'ReferenceDAX': '', 'IndependentDAX': '', 'ReviewNote': 'No approved commission measure in supplied inventory; clarify formula and grain.', 'PlanStatus': 'CLARIFY'}, {'CaseId': 'Q20', 'Domain': 'Governance', 'Question': 'Show sales growth.', 'Measure': '', 'ReferenceDAX': '', 'IndependentDAX': '', 'ReviewNote': 'Clarify period, comparison basis and scope; distinguish revenue growth from target variance.', 'PlanStatus': 'CLARIFY'}]
catalog = pd.DataFrame(cases)
assert len(catalog)==20 and catalog.CaseId.is_unique
assert set(catalog.loc[catalog.Measure.ne(""),"Measure"]).issubset(set(measures.MeasureName))
display(catalog[["CaseId","Domain","Question","PlanStatus","ReviewNote"]])

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 3. Execute bounded aggregate queries
# `evaluate_dax` executes against the model, not Delta data. Current caller context is used; it is not an RLS impersonation test. Row cap rejects potentially truncated answers. Independent comparisons require equal grouping keys and values; blanks are preserved.

# CELL ********************

def execute(query: str) -> tuple[pd.DataFrame, float]:
    """Execute a DAX query against the semantic model with a hard row cap.

    The function calls `fabric.evaluate_dax` using the configured
    `model_id` and `workspace_id`, enforces a maximum row limit
    (`pMaxRows`), and measures elapsed wall-clock time.

    Parameters
    ----------
    query : str
        DAX query text to execute.

    Returns
    -------
    tuple[pandas.DataFrame, float]
        A tuple containing the result as a pandas DataFrame and the
        elapsed time in seconds (rounded to milliseconds).

    Raises
    ------
    ValueError
        If the query returns more than `pMaxRows` rows, indicating that
        the result is too large for manual review.
    """
    start = time.perf_counter()

    # Run the DAX query against the semantic model; request at most
    # `pMaxRows + 1` rows so we can detect truncation.
    df = pd.DataFrame(
        fabric.evaluate_dax(
            dataset=model_id,
            workspace=workspace_id,
            dax_string=query,
            num_rows=pMaxRows + 1,
        )
    )

    # If the query returns more than the configured maximum, fail fast
    # rather than silently returning a truncated result.
    if len(df) > pMaxRows:
        raise ValueError("Result exceeds review limit")

    elapsed = round(time.perf_counter() - start, 3)
    return df, elapsed


def compare(a: pd.DataFrame, b: pd.DataFrame) -> bool:
    """Compare two DataFrames cell-by-cell with numeric tolerance.

    The comparison assumes both DataFrames are already ordered by the
    same keys and have identical schemas. The function checks shape,
    then walks all cells positionally:

    * `NaN`/`None` values must match in both frames.
    * Numeric values are compared using `math.isclose` with a strict
      relative and absolute tolerance.
    * Non-numeric values must match exactly.

    Parameters
    ----------
    a, b : pandas.DataFrame
        DataFrames to compare.

    Returns
    -------
    bool
        ``True`` if shapes match and all cells are equal under the rules
        above; ``False`` otherwise or if either frame is empty.
    """
    # Require identical shape and non-empty results before detailed check
    if a.shape != b.shape or a.empty:
        return False

    # Queries use the same grouping and explicit ordering. Compare
    # cells positionally across the flattened value arrays.
    for x, y in zip(a.to_numpy().ravel(), b.to_numpy().ravel()):
        # Treat both sides as null-equivalent only if they are both null
        if pd.isna(x) or pd.isna(y):
            if not (pd.isna(x) and pd.isna(y)):
                return False
        # Use tolerant comparison for numeric types
        elif isinstance(x, (int, float)) and isinstance(y, (int, float)):
            if not math.isclose(x, y, rel_tol=1e-8, abs_tol=1e-8):
                return False
        # Fallback to strict equality for non-numeric values
        elif x != y:
            return False

    return True


# Collect execution and comparison results for each catalog case
results_context = None  # invalidate any prior execution before collecting new results
results = []
for c in cases:
    # Base record seeded from the case definition plus tracking fields
    r = dict(
        c,
        ExecutionStatus=("NOT_RUN" if c["PlanStatus"] == "READY" else c["PlanStatus"]),  # will be updated as we run
        IndependentStatus="NOT_RUN",      # MATCH/MISMATCH if independent query exists
        ResultJSON="",                    # JSON-serialized reference result
        IndependentResultJSON="",         # JSON-serialized independent result
        LatencySeconds="",               # wall-clock latency for reference query
        Error="",                        # error message if execution fails
    )

    # Only run cases that are READY and when query execution is enabled
    if c["PlanStatus"] == "READY" and pExecuteQueries:
        try:
            # Execute reference DAX for the case
            df, elapsed = execute(c["ReferenceDAX"])
            r.update(
                ResultJSON=df.to_json(
                    orient="split", date_format="iso", double_precision=15
                ),
                LatencySeconds=str(elapsed),
                ExecutionStatus=(
                    "REVIEW_REQUIRED" if not df.empty else "EMPTY"
                ),
            )

            # If an independent check query is defined, execute and compare
            if c["IndependentDAX"]:
                other, _ = execute(c["IndependentDAX"])
                r["IndependentResultJSON"] = other.to_json(
                    orient="split", date_format="iso", double_precision=15
                )
                r["IndependentStatus"] = (
                    "MATCH" if compare(df, other) else "MISMATCH"
                )
        except Exception as exc:
            # Capture the exception type and a truncated message for review
            r.update(
                ExecutionStatus="ERROR",
                Error=type(exc).__name__ + ": " + str(exc)[:400],
            )

    results.append(r)

# Record context only after the entire collection loop completes.
results_context = (pSnapshotId, model_id, manifest["MetadataSHA256"], workspace_id,
                   pExecuteQueries, pMaxRows)

# Create a review DataFrame to summarize per-case execution and comparison state
review = pd.DataFrame(results)
display(review[["CaseId", "ExecutionStatus", "IndependentStatus", "LatencySeconds", "Error"]])

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 4. Review and approve
# Inspect individual results below. Independent MATCH only confirms the alternative query matches the reference under the current context. Verify business definitions, blanks, units, and results against a trusted report. Never approve error, empty, mismatch or blocked cases. Set the approval list only after review; rerunning queries may change results, so approve the current in-memory results before running persistence.

# CELL ********************

# Validate the in-memory collection only AFTER the execution cell.
assert "results" in globals() and isinstance(results, list) and len(results) > 0, (
    "No in-memory results found. Run Section 3 first."
)
assert globals().get("results_context") == (
    pSnapshotId, model_id, manifest["MetadataSHA256"], workspace_id,
    pExecuteQueries, pMaxRows
), "Execution context changed or execution is incomplete. Rerun Section 3 and review again."

pInspectCase = "Q01"
for r in results:
    if r["CaseId"] == pInspectCase:
        print(r["Question"], "\\n", r["ReferenceDAX"], "\\n",r["ReviewNote"])
        if r["ResultJSON"]:
            display(pd.read_json(__import__("io").StringIO(r["ResultJSON"]),orient="split"))
        if r["IndependentResultJSON"]:
            display(pd.read_json(__import__("io").StringIO(r["IndependentResultJSON"]),orient="split"))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 5. Persist approved baseline only
# Append one immutable run; results may be sensitive. Explicit write opt-in. No model updates. Save a completion manifest after row-count verification. If interrupted, ignore runs without a completion manifest.
# 
# Edit the approval and write parameters in the following cell only after review. Run this cell alone to persist the reviewed in-memory collection; do not rerun all cells after approval. A zero-approval write retains the original manifest-only behavior.

# CELL ********************

# Edit these parameters AFTER reviewing the current in-memory results.
pWriteResults = False
pApprovedCaseIds = []  # populate after independent human review
pReviewer = ""         # reviewer label, not an identity assertion
pDataRevision = ""     # record refresh/version evidence manually before persistence

assert type(pWriteResults) is bool
# Validate the in-memory collection only AFTER the execution cell.
assert "results" in globals() and isinstance(results, list) and len(results) > 0, (
    "No in-memory results found. Run Section 3 first."
)
assert globals().get("results_context") == (
    pSnapshotId, model_id, manifest["MetadataSHA256"], workspace_id,
    pExecuteQueries, pMaxRows
), "Execution context changed or execution is incomplete. Rerun Section 3 and review again."
if pWriteResults:
    assert pExecuteQueries, "Enable pExecuteQueries and run Section 3 before persistence."

approved=set(pApprovedCaseIds)
eligible={r["CaseId"] for r in results if r["ExecutionStatus"]=="REVIEW_REQUIRED" and r["IndependentStatus"]!="MISMATCH"}
assert approved <= eligible, "Approval includes ineligible cases"

# If we are not writing results, just emit a summary manifest without strict approval metadata
if not pWriteResults:
    summary=dict(
        Status="REVIEW_REQUIRED" if pExecuteQueries else "PREVIEW_PASS",
        SnapshotId=pSnapshotId,
        PlanCount=len(cases),
        EligibleCount=len(eligible),
        Persisted=0,
        ModelModified=False,
    )
    print(json.dumps(summary, indent=2))
else:
    # When pWriteResults is True, **relax** the strict requirement that at least one case
    # must be pre-approved. This allows a dry-run persistence step that writes zero rows,
    # while still enforcing reviewer and data revision metadata when any approvals exist.

    if approved and not pReviewer.strip():
        raise AssertionError(
            "pWriteResults is True and there are approved cases, but pReviewer is empty. "
            "Set pReviewer to a reviewer label before persisting."
        )
    if approved and not pDataRevision.strip():
        raise AssertionError(
            "pWriteResults is True and there are approved cases, but pDataRevision is empty. "
            "Set pDataRevision to a data revision description before persisting."
        )

    run_id=str(uuid.uuid4())
    now=datetime.now(timezone.utc).isoformat()
    out=[]
    for r in results:
        if r["CaseId"] in approved:
            out.append(dict(
                r,
                BaselineRunId=run_id,
                SnapshotId=pSnapshotId,
                SemanticModelId=model_id,
                MetadataSHA256=manifest["MetadataSHA256"],
                Reviewer=pReviewer,
                DataRevision=pDataRevision,
                ExecutedUnder="CURRENT_CALLER",
                ApprovedAtUTC=now,
                ApprovalStatus="HUMAN_REVIEW_DECLARED",
            ))

    # It is now valid for 'out' to be empty when no cases are approved. In that scenario,
    # we skip the table write and treat this as a manifest-only run that records zero approvals.
    if out:
        fields=list(out[0])
        schema=StructType([StructField(k,StringType(),True) for k in fields])
        sdf=spark.createDataFrame([tuple(str(r[k]) for k in fields) for r in out],schema)
        sdf.write.format("delta").mode("append").saveAsTable(tbl("nl2dax_baseline"))

        count=spark.table(tbl("nl2dax_baseline")).where(F.col("BaselineRunId")==run_id).count()
        assert count==len(out)
    else:
        # No approved rows; nothing written to the baseline table
        count = 0

    summary=dict(
        Status="COMPLETE",
        BaselineRunId=run_id,
        SnapshotId=pSnapshotId,
        ApprovedCount=count,
        DataRevision=pDataRevision if approved else "",
        ModelModified=False,
    )
    notebookutils.fs.put(
        f"{root}/evaluation/{run_id}_baseline_manifest.json",
        json.dumps(summary,indent=2),
        False,
    )
    print(json.dumps(summary, indent=2))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
