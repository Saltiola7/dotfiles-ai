# GitHub Actions triage

1. Resolve the GitHub host, repository and PR number or the exact run URL. Record
   event, workflow path, PR head/base and actual tested commit or tree. The PR
   head and Actions merge commit can differ. For a nightly or manual run, bind
   ref, event inputs and run identity separately. Verify the required context
   and check provider against the repository's gate configuration when visible.
2. Use installed GitHub CLI or equivalent read-only tooling. `gh pr checks`
   locates context and provider links. `gh run view RUN_ID --attempt ATTEMPT
   --json jobs,event,headSha,conclusion,url` locates the exact jobs and attempts.
   For a job in that attempt, `gh run view --job JOB_ID --log` retrieves the
   steps. Check a minimal redacted excerpt around the first causal failure.
   If a check belongs to another provider, carry the URL and observed state
   into that provider's own triage. Keep inaccessible evidence explicit.
3. Read trigger filters, job conditions, dependencies and concurrency at the
   tested revision. Distinguish a workflow that never started from a skipped
   job, a superseded cancellation, unassigned capacity, or a timed-out attempt.
   Identify whether the timeout was queue, job, step, test or internal budget.
   For failures, separate runner provisioning, checkout, dependency setup,
   assertion or application failures, infrastructure, evidence upload and
   aggregation. Check whether the result is valid for the required context.
4. Bind evidence to run, attempt, source and matrix job. A successful producer
   with failed upload and an expired or missing report are evidence gaps.
   Inspect bounded artifacts read-only. Report rerun scope and side effects
   before an authorized retry. A plausible transient cause, safe retry scope
   and preserved failed attempt justify a retry. Identical failures or missing
   attribution call for diagnosis.

Report the run and attempt links, affected gate, earliest causal evidence,
classification and confidence, and the smallest next verification or fix.

References: [GitHub troubleshooting and Copilot Explain error](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows),
[GitHub CLI run view](https://cli.github.com/manual/gh_run_view),
[OpenAI historical gh-fix-ci](https://github.com/openai/skills/blob/49f948faa9258a0c61caceaf225e179651397431/skills/.curated/gh-fix-ci/SKILL.md).
