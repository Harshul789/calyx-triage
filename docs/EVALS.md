# Evaluation

Capture and score a stored synthetic case by assigning it a registered issue ID.

```powershell
$python = '.runtime/venv/Scripts/python.exe'
& $python -m evals.score --case S1=CASE_ID --case S2=CASE_ID
```

The command stores case snapshots in `.runtime/evals/runs/` and writes a summary for the Insights screen. Interview-only issues require the explicit `--allow-interview` flag. Rehearsal and interview results should be reported separately.

The scorer checks the final classification and required evidence events. Indicator hits help reviewers find relevant language in recorded facts and hypotheses. A hit does not prove a diagnosis. Reported repeated questions use a normalized exact comparison. Policy denials are reported separately from policy violations.

## Recorded live development evidence

| Scenario | Last classification | Questions | Estimated cost | Scope verified |
|---|---|---:|---:|---|
| S1 dashboard mismatch | Bug | 3 | $0.012093 | Intake and resumed intake |
| S2 agent productivity | Enhancement | 3 | $0.0029355 | Intake |

Both classifications matched the rubric. Neither case had the resolution events required for a complete path, and neither recorded a policy violation. The interview set has no scored runs.
