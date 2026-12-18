# Preserved browser development setup failures

The first local browser command failed before service startup because the default
sandbox disallowed binding a localhost socket. A normal approved rerun started
the test-owned service and Chromium.

That first approved run reached the dashboard refresh check, after verifying
initial hiding, ops access, 50 API-matched rows, exact 25-digit days/deadlines and
ecosystem filtering. The test's `wait_for_function` string expression was evaluated
through `eval`, which the page's `script-src 'self'` CSP correctly prohibited.
Playwright reported `EvalError: Evaluating a string as JavaScript violates ...
'unsafe-eval'`. This was a verifier predicate error. The predicate was changed to
an arrow function; the service CSP was retained. The owned service was stopped in
the script's `finally` block. No pass is inferred from this failed run.
