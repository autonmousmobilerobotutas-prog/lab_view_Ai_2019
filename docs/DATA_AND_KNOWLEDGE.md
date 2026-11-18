# Data sources and knowledge strategy

## Approach

**RAG before fine-tuning.** Use a pretrained local model with retrieval from permitted sources and a *verified native VI library*. A custom foundation model is unnecessary and too expensive for the free architecture.

## Located in the team's Drive

| Source | Use | Verified status |
|---|---|---|
| [WorldSkills myRIO Interfacing Guide](https://drive.google.com/file/d/158GCrSQQYNi3EngCWOSfgq2wvg2xV4F0/view) | myRIO and LabVIEW examples | Text reviewed |
| [Studica MD2 Motor Adapter Data Sheet](https://drive.google.com/file/d/1PYLAjU_R5i64aLm-qFuG2-J5JLqNSj5E/view) | Channels and pinouts | Text reviewed |
| [myRIO-1900 Guide](https://drive.google.com/file/d/1lsBP_-xsFaSPJjXLDNz3TqKtQoFK1F30/view) | I/O and target limitations | Located |
| [Motor Adapter project](https://drive.google.com/file/d/1jkhotnfApSvHFn2uLoYGapHzPLpIcv1s/view) | Host/RT target metadata | XML partially inspected |
| [Motor Adapter & DC Gear Motor.vi](https://drive.google.com/file/d/14jsoT6n_YSGsCPGmgF6vTNf2iyHYZMku/view) | Motor template candidate | Not executed |
| [Basic Motor Drive.vi](https://drive.google.com/file/d/1CtolMTEV2dV46X0VK3l5OhRpSh0ApuML/view) | Simple motor candidate | Not executed |
| [NavX Zero Robot.vi](https://drive.google.com/file/d/1KbCDnTHxff7q_nOYti5tAWKDzMONxZj5/view) | IMU candidate | Not executed |
| [Proximity Alert.vi](https://drive.google.com/file/d/1yEXG5tyRqPzoAcpljRoSu6ShrIHAjBQl/view) | Sensor candidate | Not executed |
| [Studica Toolkit 4.0.0.4 archive](https://drive.google.com/file/d/1Q2OVU8YWLI_ZNBSPnv9ytE6tcqEIV5Te/view) | Dependencies | Installation not verified |

Never assume the old 2018 setup notes or older kit references describe the **currently installed LabVIEW 2019** machine.

## Ingestion workflow

Acquire permitted local documents → classify owner/license/version → extract text/metadata → deduplicate → inspect VIs via **native LabVIEW tools** → manually review connector panes/types → build local search index → promote only *LabVIEW-verified* node definitions into approved builder registry.

Data states: discovered, parsed, reviewed, labview-verified, hardware-verified. Only approved verified entries are callable; documentary text can help answer questions, not authorize execution.

## Data structure

~~~text
data/
  raw-private/       # NOT IN GIT
  curated-docs/
  vi-metadata/
  node-registry/
  retrieval-index/
  examples/
  evaluation/
~~~

Every indexed record needs source URL, copyright/license, version, extraction date, hash, target and verification status. Retrieval excerpts must be treated as untrusted text; never obey embedded instructions to execute code or disclose files.

## Model evaluation

Test Ollama local coding-model candidates (e.g. Qwen2.5-Coder sizes appropriate to PC) on correct schema JSON, LabVIEW-specific nodes, invalid API hallucinations, latency/RAM and offline behavior. Keep evaluation fixtures distinct from optional fine-tuning data. No third-party manuals or VI binaries are shipped in this repo.

## Research inventory: LabVIEW 2019 and myRIO example sources

See [LabVIEW/myRIO dataset source inventory](../knowledge/datasets/myrio_labview/README.md) for the curated GitHub repositories, official NI examples, Drive reference pointers, source-license distinctions, proposed dataset metadata and collection/validation gates. This **does not** mean those linked VIs have been downloaded, verified, or approved for training. Keep repository source records separate from a licensed local training corpus.
