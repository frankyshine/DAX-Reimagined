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

# # NB01 — Semantic Model Intelligence | DAX Reimagined
# Project 05 · Fabric F2 · Metadata only · Read-only TOM
# 
# Attach **LH_SemanticIntelligence** in **FABRIC_WS_Governed NL2DAX**. Use the environment with semantic-link-labs 0.18.1 and semantic-link-sempy 0.14.3, or install Labs in a separate cell before running. NB00 must have completed. Preview first; live writes require explicit opt-in. All output is restricted engineering metadata, NOT approved AI context. Workspace/Lakehouse permissions must restrict access appropriately; no security members or fact rows are extracted.

# CELL ********************

pWriteResults = True
pRequireDependencies = True
pConfigPath = "/lakehouse/default/Files/governed_nl2dax/config/project_config.json"
# Optional schema for schema-enabled Lakehouses; leave empty for non-schema Lakehouse.
pSchema = ""


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 1 — Configuration and identity
# Use the NB00 contract rather than hardcoding model IDs. Verify the attached Lakehouse before any write.

# CELL ********************

import json, re, hashlib
from datetime import datetime, timezone
from uuid import UUID, uuid4
from importlib.metadata import version
import pandas as pd
import notebookutils
import sempy.fabric as fabric
import sempy_labs as labs
from sempy_labs.tom import connect_semantic_model
from pyspark.sql.types import StructType, StructField, StringType, BooleanType, LongType
from pyspark.sql import functions as F

assert type(pWriteResults) is bool and type(pRequireDependencies) is bool
assert not pSchema or re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", pSchema)
# Local mount is only used to read the small configuration file.
with open(pConfigPath, encoding="utf-8") as f:
    cfg = json.load(f)
assert cfg["schema_version"] == 1 and cfg["project"] == "05_Governed_NL2DAX"
workspace_id = str(UUID(cfg["workspace"]["id"]))
model_id = str(UUID(cfg["semantic_model"]["id"]))
lakehouse_id = str(UUID(cfg["lakehouse"]["id"]))
assert str(UUID(str(fabric.get_notebook_workspace_id()))) == workspace_id
assert str(UUID(str(notebookutils.runtime.context["defaultLakehouseId"]))) == lakehouse_id
root = f"abfss://{workspace_id}@onelake.dfs.fabric.microsoft.com/{lakehouse_id}/Files/governed_nl2dax"
assert root == cfg["files_root"]
assert cfg["policy"]["model_readonly"] is True

# Retrieve datasets and resolve ID/Name column names flexibly to handle API/schema changes.
models = fabric.list_datasets(workspace=workspace_id, mode="rest")
cols_norm = {c: c.lower().replace(" ", "") for c in models.columns}

id_candidates = [c for c, n in cols_norm.items() if n in ("datasetid", "id")]
name_candidates = [c for c, n in cols_norm.items() if n in ("datasetname", "name", "displayname")]

id_col = id_candidates[0] if id_candidates else None
name_col = name_candidates[0] if name_candidates else None

if not id_col or not name_col:
    raise RuntimeError(
        f"Unexpected columns from fabric.list_datasets: {list(models.columns)}; "
        "cannot locate dataset ID/name columns."
    )

# Validate that exactly one dataset matches the configured semantic model.
match = models.loc[
    (models[id_col].astype(str).str.lower() == model_id)
    & (models[name_col] == cfg["semantic_model"]["name"])
]

if match.empty:
    raise RuntimeError(
        "Configured semantic model not found in workspace datasets. "
        f"ModelId={model_id}, Name={cfg['semantic_model']['name']}"
    )
if len(match) > 1:
    raise RuntimeError(
        "Multiple datasets matched the configured semantic model. "
        f"ModelId={model_id}, Name={cfg['semantic_model']['name']}"
    )

snapshot_id = str(uuid4())
extracted_at = datetime.now(timezone.utc).isoformat()
print(cfg["semantic_model"]["name"], snapshot_id)
print("SemPy", version("semantic-link-sempy"), "Labs", version("semantic-link-labs"))


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 2 — Structural and computational metadata
# TOM collections expose objects rather than business records. Convert .NET values into ordinary Python values while the connection is open. Required fields fail loudly; optional fields may be unavailable. Security filter expressions and membership are deliberately excluded.

# CELL ********************

names = ["sm_tables", "sm_columns", "sm_measures", "sm_relationships", "sm_hierarchies", "sm_dependencies", "sm_disconnected_tables", "sm_calculation_groups", "sm_dax_patterns", "sm_model_profile", "sm_security_roles"]
rows = {name: [] for name in names}
def s(obj, attr):
    value = getattr(obj, attr, None)
    return None if value is None else str(value)
def flag(obj, attr):
    value = getattr(obj, attr, None)
    return None if value is None else bool(value)
def add(name, **values):
    rows[name].append(values)
with connect_semantic_model(dataset=model_id, workspace=workspace_id, readonly=True) as tom:
    model = tom.model
    expected = (int(model.Tables.Count), int(model.Relationships.Count))
    internal_name = str(model.Name)
    for t in model.Tables:
        tn = str(t.Name)
        add("sm_tables", TableName=tn, Description=s(t,"Description"), Hidden=bool(t.IsHidden), ColumnCount=int(t.Columns.Count), MeasureCount=int(t.Measures.Count))
        for col in t.Columns:
            add("sm_columns", TableName=tn, ColumnName=str(col.Name), DataType=s(col,"DataType"), ColumnType=s(col,"Type"), Description=s(col,"Description"), Hidden=bool(col.IsHidden), FormatString=s(col,"FormatString"), SummarizeBy=s(col,"SummarizeBy"), Expression=s(col,"Expression"), SortByColumn=s(getattr(col,"SortByColumn",None),"Name"))
        for measure in t.Measures:
            add("sm_measures", TableName=tn, MeasureName=str(measure.Name), Expression=str(measure.Expression), Description=s(measure,"Description"), Hidden=bool(measure.IsHidden), FormatString=s(measure,"FormatString"), DisplayFolder=s(measure,"DisplayFolder"), DynamicFormatExpression=s(getattr(measure,"FormatStringDefinition",None),"Expression"))
        for h in t.Hierarchies:
            for level in h.Levels:
                add("sm_hierarchies", TableName=tn, HierarchyName=str(h.Name), LevelName=str(level.Name), Ordinal=int(level.Ordinal), ColumnName=str(level.Column.Name), Hidden=bool(h.IsHidden))
        group = getattr(t,"CalculationGroup",None)
        if group is not None:
            for item in group.CalculationItems:
                add("sm_calculation_groups", TableName=tn, ItemName=str(item.Name), Precedence=int(group.Precedence), Ordinal=int(item.Ordinal), Expression=s(item,"Expression"), FormatExpression=s(getattr(item,"FormatStringDefinition",None),"Expression"))
    for rel in model.Relationships:
        # SingleColumnRelationship is the common Power BI relationship type.
        fc, tc = rel.FromColumn, rel.ToColumn
        add("sm_relationships", RelationshipName=str(rel.Name), FromTable=str(fc.Table.Name), FromColumn=str(fc.Name), ToTable=str(tc.Table.Name), ToColumn=str(tc.Name), FromCardinality=s(rel,"FromCardinality"), ToCardinality=s(rel,"ToCardinality"), Active=bool(rel.IsActive), CrossFilteringBehavior=s(rel,"CrossFilteringBehavior"), SecurityFilteringBehavior=s(rel,"SecurityFilteringBehavior"))
    for role in model.Roles:
        permissions = list(role.TablePermissions)
        if not permissions:
            add("sm_security_roles", RoleName=str(role.Name), ModelPermission=s(role,"ModelPermission"), TableName=None, HasRowFilter=False)
        for perm in permissions:
            add("sm_security_roles", RoleName=str(role.Name), ModelPermission=s(role,"ModelPermission"), TableName=str(perm.Table.Name), HasRowFilter=bool(s(perm,"FilterExpression")))
print("TOM inventory extracted successfully")


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 3 — Engine-provided dependencies
# Use the engine dependency inventory rather than guessing references with regex. This is metadata access, not a business-data query. If unsupported, preview may continue with a clearly marked incomplete dependency inventory; by default live persistence is blocked.

# CELL ********************

# Clear previous results so this cell can be rerun safely.
rows["sm_dependencies"].clear()

dependency_status = "COMPLETE"

try:
    dep = labs.get_model_calc_dependencies(
        dataset=model_id,
        workspace=workspace_id
    )

    # Normalize column names to support different API conventions.
    def key(v):
        return re.sub(r"[^A-Z0-9]", "", str(v).upper())

    aliases = {
        key(col): col
        for col in dep.columns
    }

    # Support both DMV-style and Semantic Link Labs column names.
    column_options = {
        "ObjectType": ["OBJECTTYPE"],
        "TableName": ["TABLENAME", "TABLE"],
        "ObjectName": ["OBJECTNAME", "OBJECT"],
        "ReferencedObjectType": ["REFERENCEDOBJECTTYPE"],
        "ReferencedTable": ["REFERENCEDTABLE"],
        "ReferencedObject": ["REFERENCEDOBJECT"]
    }

    # Resolve the actual source column for each target field.
    mapping = {}

    for target, candidates in column_options.items():

        source = next(
            (aliases[c] for c in candidates if c in aliases),
            None
        )

        if source is None:
            raise ValueError(
                f"Missing dependency field: {target}"
            )

        mapping[target] = source

    print("Resolved dependency column mapping:")
    display(pd.DataFrame(
        list(mapping.items()),
        columns=["TargetField", "SourceColumn"]
    ))

    # Exclude security-related dependency metadata.
    security_tables = {
        "securityuserregion",
        "securityusersales"
    }

    security_types = ("ROLE", "PERMISSION", "SECURITY")

    excluded = 0
    seen = set()

    for _, r in dep.iterrows():

        def val(k):
            v = r[mapping[k]]
            return None if pd.isna(v) else str(v)

        edge = {
            field: val(field)
            for field in mapping
        }

        # Exclude security-related objects at either endpoint.
        if (
            any(
                token in (edge[field] or "").upper()
                for field in (
                    "ObjectType",
                    "ReferencedObjectType"
                )
                for token in security_types
            )
            or (edge["TableName"] or "").casefold()
                in security_tables
            or (edge["ReferencedTable"] or "").casefold()
                in security_tables
        ):
            excluded += 1
            continue

        # Prevent duplicate dependency edges.
        identity = tuple(edge.values())

        if identity not in seen:
            seen.add(identity)
            add("sm_dependencies", **edge)

    if not rows["sm_dependencies"] and rows["sm_measures"]:
        raise ValueError(
            "No dependency edges returned for model with measures"
        )

    print("Source dependency rows:", len(dep))
    print("Security-related rows excluded:", excluded)

except Exception as exc:

    rows["sm_dependencies"].clear()
    dependency_status = "UNAVAILABLE"

    print(
        "Dependency extraction unavailable:",
        type(exc).__name__,
        str(exc)[:300]
    )

print("Dependency status:", dependency_status)
print("Edges:", len(rows["sm_dependencies"]))

display(pd.DataFrame(rows["sm_dependencies"]).head(20))

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

dependency_df = pd.DataFrame(
    rows["sm_dependencies"]
)

dependency_summary = (
    dependency_df
    .groupby(
        ["ObjectType", "ReferencedObjectType"],
        dropna=False
    )
    .size()
    .reset_index(name="DependencyCount")
    .sort_values(
        "DependencyCount",
        ascending=False
    )
)

display(dependency_summary)

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 4 — Disconnected tables and DAX pattern profiling
# A table without a physical relationship may be a selector, a measure container, or a deliberately isolated table. Do not classify it as an error. Active-only isolation is tracked separately in the model profile. Pattern detection is lexical evidence, not semantic proof.

# CELL ********************

physical = {r[k] for r in rows["sm_relationships"] for k in ("FromTable","ToTable")}
active = {r[k] for r in rows["sm_relationships"] if r["Active"] for k in ("FromTable","ToTable")}
for t in rows["sm_tables"]:
    if t["TableName"] not in physical:
        add("sm_disconnected_tables", TableName=t["TableName"], Hidden=t["Hidden"], MeasureCount=t["MeasureCount"], CandidatePurpose="Review required")
patterns = {"Filter context": "CALCULATE CALCULATETABLE ALL ALLSELECTED REMOVEFILTERS ALLEXCEPT KEEPFILTERS", "Virtual relationship": "TREATAS", "Relationship behavior": "USERELATIONSHIP CROSSFILTER", "Dynamic selection": "SELECTEDVALUE SWITCH", "Iterator": "SUMX AVERAGEX FILTER MAXX MINX", "Ranking": "TOPN RANKX RANK", "Time intelligence": "DATESBETWEEN DATEADD DATESYTD SAMEPERIODLASTYEAR DATESINPERIOD", "Context detection": "ISINSCOPE HASONEVALUE HASONEFILTER", "Ratios": "DIVIDE", "Lookup": "LOOKUPVALUE RELATED RELATEDTABLE", "Security context": "USERPRINCIPALNAME USERNAME"}
# Remove quoted strings, quoted identifiers, bracketed references and comments before matching calls.
# This is a heuristic tokenizer, not a full DAX parser.
ignore = re.compile(r"\"(?:\"\"|[^\"])*\"|'(?:''|[^'])*'|\[(?:\]\]|[^\]])*\]|/\*[\s\S]*?\*/|//[^\n]*|--[^\n]*")
for table, kind, name_field in [("sm_measures","Measure","MeasureName"),("sm_columns","Column","ColumnName"),("sm_calculation_groups","CalculationItem","ItemName")]:
    for r in rows[table]:
        expression = ignore.sub(" ", r.get("Expression") or "")
        for category, functions in patterns.items():
            for fn in functions.split():
                count = len(re.findall(r"\b"+fn+r"\s*\(", expression, flags=re.I))
                if count:
                    add("sm_dax_patterns", TableName=r["TableName"], ObjectType=kind, ObjectName=r[name_field], Category=category, Function=fn, Occurrences=count)


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 5 — Validation and complexity profile
# Reconcile counts against TOM, validate identities and endpoints, and report documentation gaps. Inventory counts are observed rather than hardcoded; the prior diagnostic is only a reference.

# CELL ********************

checks = []
def check(name, ok):
    checks.append({"Check":name,"Pass":bool(ok)})
    if not ok: raise RuntimeError(name)
check("Table count", len(rows["sm_tables"])==expected[0])
check("Relationship count", len(rows["sm_relationships"])==expected[1])
check("Column count", len(rows["sm_columns"])==sum(t["ColumnCount"] for t in rows["sm_tables"]))
check("Measure count", len(rows["sm_measures"])==sum(t["MeasureCount"] for t in rows["sm_tables"]))
columns = {(r["TableName"],r["ColumnName"]) for r in rows["sm_columns"]}
check("Unique columns",len(columns)==len(rows["sm_columns"]))
check("Unique measures",len({(r["TableName"],r["MeasureName"]) for r in rows["sm_measures"]})==len(rows["sm_measures"]))
check("Relationship endpoints",all((r["FromTable"],r["FromColumn"]) in columns and (r["ToTable"],r["ToColumn"]) in columns for r in rows["sm_relationships"]))
check("Hierarchy endpoints",all((r["TableName"],r["ColumnName"]) in columns for r in rows["sm_hierarchies"]))
# Deterministic hash of extracted content, independent of collection order.
def canonical(value): return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"))
fingerprint = hashlib.sha256(canonical({k:sorted(v,key=canonical) for k,v in rows.items()}).encode()).hexdigest()
add("sm_model_profile", ModelName=cfg["semantic_model"]["name"], InternalName=internal_name, TableCount=len(rows["sm_tables"]), ColumnCount=len(rows["sm_columns"]), MeasureCount=len(rows["sm_measures"]), RelationshipCount=len(rows["sm_relationships"]), InactiveRelationships=sum(not r["Active"] for r in rows["sm_relationships"]), DisconnectedTables=len(rows["sm_disconnected_tables"]), ActiveIsolatedTables=len(rows["sm_tables"])-len(active), DependencyEdges=len(rows["sm_dependencies"]), DependencyStatus=dependency_status, CalculationItems=len(rows["sm_calculation_groups"]), SecurityRoles=len({r["RoleName"] for r in rows["sm_security_roles"]}), MeasuresMissingDescription=sum(not (r["Description"] or "").strip() for r in rows["sm_measures"]), MetadataSHA256=fingerprint)
display(pd.DataFrame(checks))
display(pd.DataFrame(rows["sm_model_profile"]))
display(pd.DataFrame(rows["sm_disconnected_tables"]))
display(pd.DataFrame(rows["sm_relationships"]))
if rows["sm_dax_patterns"]:
    display(pd.DataFrame(rows["sm_dax_patterns"]).groupby(["Category","Function"],as_index=False)["Occurrences"].sum())
# Safe review view: no DAX expressions or security definitions displayed.
display(pd.DataFrame(rows["sm_measures"])[["TableName","MeasureName","Description","Hidden"]])


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 6 — Explicit Delta schemas and snapshot persistence
# Use append-only snapshots; no overwrite or merge of historical metadata. Explicit schemas allow empty collections. Every row carries model ID and snapshot ID. The completion manifest is written last; consumers must only use snapshots whose manifest says COMPLETE. Delta tables are not collectively transactional; interrupted writes may leave incomplete snapshots. Rerun with a new snapshot ID, not the same ID. No LLM context is published here.

# CELL ********************

# Schema definitions: s=string, b=boolean, i=long.
specs = {
"sm_tables":"TableName:s Description:s Hidden:b ColumnCount:i MeasureCount:i",
"sm_columns":"TableName:s ColumnName:s DataType:s ColumnType:s Description:s Hidden:b FormatString:s SummarizeBy:s Expression:s SortByColumn:s",
"sm_measures":"TableName:s MeasureName:s Expression:s Description:s Hidden:b FormatString:s DisplayFolder:s DynamicFormatExpression:s",
"sm_relationships":"RelationshipName:s FromTable:s FromColumn:s ToTable:s ToColumn:s FromCardinality:s ToCardinality:s Active:b CrossFilteringBehavior:s SecurityFilteringBehavior:s",
"sm_hierarchies":"TableName:s HierarchyName:s LevelName:s Ordinal:i ColumnName:s Hidden:b",
"sm_dependencies":"ObjectType:s TableName:s ObjectName:s ReferencedObjectType:s ReferencedTable:s ReferencedObject:s",
"sm_disconnected_tables":"TableName:s Hidden:b MeasureCount:i CandidatePurpose:s",
"sm_calculation_groups":"TableName:s ItemName:s Precedence:i Ordinal:i Expression:s FormatExpression:s",
"sm_dax_patterns":"TableName:s ObjectType:s ObjectName:s Category:s Function:s Occurrences:i",
"sm_security_roles":"RoleName:s ModelPermission:s TableName:s HasRowFilter:b",
"sm_model_profile":"ModelName:s InternalName:s TableCount:i ColumnCount:i MeasureCount:i RelationshipCount:i InactiveRelationships:i DisconnectedTables:i ActiveIsolatedTables:i DependencyEdges:i DependencyStatus:s CalculationItems:i SecurityRoles:i MeasuresMissingDescription:i MetadataSHA256:s"}
types = {"s":StringType(),"b":BooleanType(),"i":LongType()}
common = {"SnapshotId":snapshot_id,"SemanticModelId":model_id,"WorkspaceId":workspace_id,"ExtractedAtUTC":extracted_at}
def schema(name):
    fields = [StructField(k,StringType(),False) for k in common]
    for field in specs[name].split():
        k, t = field.split(":")
        fields.append(StructField(k,types[t],True))
    return StructType(fields)
manifest = {"SnapshotId":snapshot_id,"SemanticModelId":model_id,"ExtractedAtUTC":extracted_at,"MetadataSHA256":fingerprint,"DependencyStatus":dependency_status,"RowCounts":{k:len(v) for k,v in rows.items()},"SecurityClassification":"RESTRICTED_ENGINEERING_METADATA","ModelModified":False}
if not pWriteResults:
    print("PREVIEW — no persistent writes")
else:
    if pRequireDependencies and dependency_status != "COMPLETE":
        raise RuntimeError("Dependency inventory incomplete. Resolve before writing or explicitly allow partial dependency metadata.")
    # Validate table schemas before starting any writes.
    frames = {name:spark.createDataFrame([{**common,**r} for r in data],schema(name)) for name,data in rows.items()}
    targets = {name:(f"{pSchema}.{name}" if pSchema else name) for name in rows}
    for name,target in targets.items():
        if spark.catalog.tableExists(target):
            actual = [(f.name,f.dataType.simpleString()) for f in spark.table(target).schema.fields]
            wanted = [(f.name,f.dataType.simpleString()) for f in frames[name].schema.fields]
            if actual != wanted: raise RuntimeError(f"Existing table schema differs: {target}")
            if spark.table(target).filter(F.col("SnapshotId")==snapshot_id).limit(1).count():
                raise RuntimeError(f"Snapshot already exists: {target}; rerun from the start")
    for name,target in targets.items():
        frames[name].write.format("delta").mode("append").saveAsTable(target)
        actual = spark.table(target).filter(F.col("SnapshotId")==snapshot_id).count()
        check(f"Persisted {name}",actual==len(rows[name]))
    manifest["Status"] = "COMPLETE"
    path = f"{root}/metadata/{snapshot_id}_manifest.json"
    assert notebookutils.fs.put(path,json.dumps(manifest,indent=2),False)
    assert json.loads(notebookutils.fs.head(path,1024*1024))==manifest
    print("Manifest:",path)


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# MARKDOWN ********************

# ## 7 — Final acceptance summary
# Share this summary, disconnected table list, relationship inventory and measure names with the next phase. Do not share sensitive model expressions outside authorized channels.

# CELL ********************

status = ("PREVIEW_PASS" if dependency_status=="COMPLETE" else "PREVIEW_PARTIAL") if not pWriteResults else ("NB01_PASS" if dependency_status=="COMPLETE" else "NB01_PARTIAL")
print(json.dumps({"Status":status,**manifest,"ChecksPassed":sum(c["Pass"] for c in checks),"ChecksTotal":len(checks),"Profile":rows["sm_model_profile"][0]},indent=2))


# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
