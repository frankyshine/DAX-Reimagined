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

# CELL ********************

%pip install semantic-link-labs --upgrade

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

%pip install semantic-link-labs==0.18.1

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import sempy.fabric as fabric
import sempy_labs

from sempy_labs.tom import connect_semantic_model
from importlib.metadata import version

print("Semantic Link:", version("semantic-link-sempy"))
print("Semantic Link Labs:", version("semantic-link-labs"))
print("IMPORT SUCCESS")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# Welcome to your new notebook
# Type here in the cell editor to add code!
import sempy.fabric as fabric
from sempy_labs.tom import connect_semantic_model

workspace = "FABRIC_WS_Governed NL2DAX"
semantic_model = "DAX Reimagined"

with connect_semantic_model(
    dataset=semantic_model,
    workspace=workspace,
    readonly=True
) as tom:

    print("TOM CONNECTION SUCCESS")
    print("Model:", tom.model.Name)
    print("Tables:", tom.model.Tables.Count)
    print("Relationships:", tom.model.Relationships.Count)

    for table in tom.model.Tables:
        print(
            table.Name,
            "| Columns:", table.Columns.Count,
            "| Measures:", table.Measures.Count
        )

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# MAGIC %%sql
# MAGIC SELECT *
# MAGIC FROM dbo.sm_disconnected_tables
# MAGIC WHERE SnapshotId = '1fd1997c-7ba4-4e92-b55b-08d7b967019b';

# METADATA ********************

# META {
# META   "language": "sparksql",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# MAGIC %%sql
# MAGIC SELECT *
# MAGIC FROM dbo.sm_relationships
# MAGIC WHERE SnapshotId = '1fd1997c-7ba4-4e92-b55b-08d7b967019b';

# METADATA ********************

# META {
# META   "language": "sparksql",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# MAGIC %%sql
# MAGIC SELECT *
# MAGIC FROM dbo.sm_measures
# MAGIC WHERE SnapshotId = '1fd1997c-7ba4-4e92-b55b-08d7b967019b';

# METADATA ********************

# META {
# META   "language": "sparksql",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# MAGIC %%sql
# MAGIC SELECT
# MAGIC     ObjectType,
# MAGIC     ReferencedObjectType,
# MAGIC     COUNT(*) AS DependencyCount
# MAGIC FROM dbo.sm_dependencies
# MAGIC WHERE SnapshotId = '1fd1997c-7ba4-4e92-b55b-08d7b967019b'
# MAGIC GROUP BY
# MAGIC     ObjectType,
# MAGIC     ReferencedObjectType
# MAGIC ORDER BY
# MAGIC     DependencyCount DESC;

# METADATA ********************

# META {
# META   "language": "sparksql",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

# MAGIC %%sql
# MAGIC SELECT *
# MAGIC FROM dbo.sm_dax_patterns
# MAGIC WHERE SnapshotId = '1fd1997c-7ba4-4e92-b55b-08d7b967019b';

# METADATA ********************

# META {
# META   "language": "sparksql",
# META   "language_group": "synapse_pyspark"
# META }
