# Status

**State:** done.

**Tests:** `uv run pytest` from a clean copy: `28 passed in 30.53s`.

**Demo:** `uv run regexstall demo`, offline, about 8 seconds, writes `demo/index.html`.

| Criterion | Evidence |
|---|---|
| 1. Finds patterns, flags and use | `test_finds_patterns_flags_and_use`, `test_search_is_assumed_when_no_use_is_seen`, `test_other_things_named_match_are_not_patterns`, `test_a_name_with_two_values_is_not_guessed` |
| 2. Finds weak spots | `test_exploding_patterns`, `test_safe_patterns`, `test_the_same_pattern_is_weak_in_a_search` |
| 3. Slow only after a slow run, with a hard limit | `test_a_frozen_pattern_is_stopped`, `test_reported_text_is_really_slow`, `test_a_weak_spot_without_a_slow_run_is_not_called_slow` |
| 4. Command line | `test_command_line`, `test_json`, `test_folders_are_skipped` |
| 5. Offline demo | `test_demo`, page viewed at 1100 and 500 pixels wide |
| 6. One score on patterns set aside | `src/regexstall/data/result.json`, `study/frozen.sha256`, `test_readme_numbers_match_the_record` |

Hard case: `test_hidden_overlap`, where two different-looking parts accept the same text.

**Known gaps**

- 35 of 212 slow patterns stayed under its limit. All 35 were marked as slowing down.
- Not compared with other open tools for the same problem.
- Results near the 0.5 second limit change with the machine.
- `re.search` is assumed when no direct use is seen.
