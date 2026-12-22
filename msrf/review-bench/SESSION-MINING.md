# Historical session mining (dev-skill traces)

Aggregate, metadata-only index of local coding-agent sessions. No source, prompts or secrets copied. `skill_read` = dev SKILL.md content loaded into the session. `dev_loaded` additionally excludes guardian reviews, self session and non-user sessions. `verification_signal` = dev loaded plus a passing test run or a git commit. `candidate_good` = user session with dev loaded, test/commit evidence and test or edit activity. The literal `Dev gates active:` receipt is rare in real sessions and kept only as a bonus signal.

## codex

- candidate files: 193
- skill loaded/read: 84
- dev loaded (user sessions): 84
- verification signal: 65
- candidate good: 61
- guardian/subagent: 93/125
- models (dev loaded): {'gpt-6.3-astra': 84}
- projects (dev loaded): {'pinescript_algos': 64, '6-SENKO': 20}
- test_pass: 56, commit: 47, saw_fail_then_pass: 36

## pi

- candidate files: 24
- skill loaded/read: 4
- dev loaded (user sessions): 3
- verification signal: 2
- candidate good: 2
- guardian/subagent: 0/0
- models (dev loaded): {'deepseek/deepseek-v4.1-flash-1214': 2, 'openai/gpt-6-luna-pro': 1}
- projects (dev loaded): {'6-SENKO': 2, 'SD-PersonalToolbox': 1}
- test_pass: 2, commit: 0, saw_fail_then_pass: 1

