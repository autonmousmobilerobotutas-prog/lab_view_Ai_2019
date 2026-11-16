# VI intermediate representation (IR) v1

The AI emits a **strict, non-executable JSON graph** conforming to [the schema](../schemas/vi-spec.v1.schema.json). This format is our own contract; LabVIEW does not directly accept it.

## Data model

- schema_version: currently 1.0.0.
- vi: name, description and target (host or myrio_rt).
- controls/indicators: stable ID, label and permitted data type.
- nodes: stable ID, registry key, optional scalar parameters.
- connections: source and sink endpoints, e.g. a.value → add1.x.
- behavior: build_only for v1.
- provenance: references to approved documentation/template metadata.

An executable command, arbitrary DLL, Python script or native VI Scripting method name **cannot** appear in the IR.

## Semantic graph validation

1. Unique IDs and referenced endpoints exist.
2. Input/output direction is correct.
3. Each node key exists in trusted local node registry.
4. Data types match; only explicitly verified coercions are allowed.
5. Required terminals connected and no multiple input drivers.
6. Reject unsupported cycles, nested structures and target-specific operations.
7. Output paths and VI names are controlled by the application.
8. Reject unsafe hardware profiles; motor programs always build-only.
9. Cap graph size in MVP at 50 nodes, 100 connections and 32 terminals per class.
10. Native builder must verify all actual terminals, not trust logical names.

## Node registry example

~~~json
{
  "key":"numeric.add",
  "kind":"primitive",
  "targets":["host"],
  "ports":{
    "x":{"direction":"in","type":"DBL","required":true},
    "y":{"direction":"in","type":"DBL","required":true},
    "result":{"direction":"out","type":"DBL","required":true}
  },
  "status":"candidate-unverified"
}
~~~

This is a **logical mapping only** until a working LabVIEW 2019 scripting proof records the actual node class and terminal references.

## Native generation algorithm

Open/create VI → add front-panel controls/indicators → add allowlisted nodes → resolve native terminals from builder registry → connect wires → save staged VI → close all references → reopen/inspect and emit report.

Version changes must migrate explicitly. Record spec SHA-256, builder revision, registry revision and referenced template hashes.
