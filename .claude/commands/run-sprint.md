# Command: /run-sprint
Execute one Claude Harness Engine sprint cycle:
1. Create/update the sprint contract in `sprint-contracts/`.
2. Delegate implementation to the generator/implementer agent (no hand-coding).
3. Run unit tests, architecture tests, and Playwright MCP evaluator checks.
4. Record evaluator output in `specs/reviews/`.
5. Stop and report if any hook, AC test, or architecture check fails.
