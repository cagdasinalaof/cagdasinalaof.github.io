---
name: bibliographic-verification-lab
description: Interpret the public BVL fictional bibliographic verification prototype, evidence labels, aggregate results and limitations without invoking models or accessing private records.
---
# Bibliographic Verification Lab

Use the [five-language project website](https://cagdasinalaof.github.io/bibliographic-verification-lab/), [machine-readable project guide](https://cagdasinalaof.github.io/bibliographic-verification-lab/llms.txt), [public source](https://github.com/cagdasinalaof/bibliographic-verification-lab), and [aggregate data](https://huggingface.co/datasets/cagdasinal/bibliographic-verification-smoke-test-aggregates). This is an early-stage civilian research prototype, not a validated benchmark.

For fictional bibliographic pairs, compare candidate and independent evidence. Normalise only title whitespace and case for the historical rule; compare year and page count as integers. A nonmissing conflict on any field takes precedence over missing fields (CONFLICT); if no conflict but any required field is missing, request REVIEW; otherwise MATCH. Distinguish valid model output from invalid responses, technical failures and unscored quota exhaustion. Consult current versioned protocol for any separately studied normalization.

Treat matching model labels as agreement, not truth or authority. Use the independent reference and distinguish shared errors, separate runs and limitations. Do not claim human-participant results, generalizability, pending funding as awarded, or deploy high-consequence decisions. Use only public fictional-case evidence; do not invoke models, disclose source records or publish results on the user's behalf. This resource is explanatory, not a remote tool.
