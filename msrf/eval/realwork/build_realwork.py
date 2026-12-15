#!/usr/bin/env python3
"""Build the real-work eval tasks (rw_tasks.json): concrete developer questions on the Skyhaven
simulation, each with an objective, auto-graded check."""
import json, re

SIM = open('/Users/samue/Desktop/Skyhaven Airport Simulation/src/simulation.js').read()
SUFFIX = "\n\nGive your final answer on its own line as: FINAL ANSWER: <answer>"

# buggy excerpt for B1: 'exiting' case with releaseRunway removed
m = re.search(r"      case 'exiting':\n(.*?)\n      case 'taxi-in':", SIM, re.S)
exit_excerpt = m.group(0)
exit_buggy = exit_excerpt.replace("          this.releaseRunway(flight);\n", "")

tasks = [
 {"id": "F1", "kind": "text", "expected": "09L clear",
  "query": "Here is an airport simulation module:\n\n```js\n" + SIM + "\n```\n\nWhat exact string does the `getRunwayStatus()` method return when no flight is using the runway?" + SUFFIX},
 {"id": "F2", "kind": "number", "expected": "260",
  "query": "Here is an airport simulation module:\n\n```js\n" + SIM + "\n```\n\nWhat is the value of the `exitX` constant in `airfield`?" + SUFFIX},
 {"id": "F3", "kind": "contains_all", "expected": ["exiting", "climbing"],
  "query": "Here is an airport simulation module:\n\n```js\n" + SIM + "\n```\n\nWhich two phases in `tickFlight` call `releaseRunway`? Answer with the two phase names." + SUFFIX},
 {"id": "F4", "kind": "number", "expected": "39",
  "query": "Here is an airport simulation module:\n\n```js\n" + SIM + "\n```\n\nAt what speed (in m/s) does `takeoff-roll` transition to `climbing`?" + SUFFIX},
 {"id": "T1", "kind": "number_tol", "expected": "52.017", "tol": 0.15,
  "query": "Here is an airport simulation module:\n\n```js\n" + SIM + "\n```\n\nStarting from a fresh `new AirportSimulation()` stepped with `sim.update(1/60)`, at what `sim.time` (in seconds) does SK8901 first enter phase `takeoff-roll`?" + SUFFIX},
 {"id": "T2", "kind": "number_tol", "expected": "60.733", "tol": 0.15,
  "query": "Here is an airport simulation module:\n\n```js\n" + SIM + "\n```\n\nStarting from a fresh `new AirportSimulation()` stepped with `sim.update(1/60)`, at what `sim.time` (in seconds) does SK2456 first enter phase `servicing`?" + SUFFIX},
 {"id": "B1", "kind": "contains_all", "expected": ["releaseRunway"],
  "query": "This snippet is from an airport simulation's `tickFlight` switch. It has a bug: after the arrival finishes leaving the runway (the `exiting` case) the runway stays occupied forever, so no other flight can ever claim it.\n\n```js\n" + exit_buggy + "\n```\n\nName the single method call that is missing from the `exiting` case." + SUFFIX},
 {"id": "N1", "kind": "contains_all", "expected": ["claimRunway", "currentFlight"],
  "query": "Here is an airport simulation module:\n\n```js\n" + SIM + "\n```\n\nWhy can two flights never occupy the runway at the same time? Name the method that guards it and the field it checks." + SUFFIX},
 {"id": "I1", "kind": "impl_occupancy", "expected": "",
  "query": "Write a JavaScript module implementing:\n\n`export function occupancyPercentOf(windows)`\n\n- `windows` is an array of {start, end} objects, seconds within a day (0..86400).\n- Clip every window to [0, 86400]; discard invalid entries (non-finite, reversed or empty: end <= start, junk like null/undefined).\n- Merge overlapping AND touching windows.\n- Return the percentage of the day occupied, rounded to 1 decimal place (0..100, a Number). Empty/junk input -> 0.\n- Pure function, include a JSDoc comment.\n\nReply with ONLY the complete module in one ```js code block."},
 {"id": "I2", "kind": "tests_occupancy", "expected": "",
  "query": "Write a node:test unit file for `occupancyPercentOf` from './occ.mjs'.\n\nSpec: `export function occupancyPercentOf(windows)` — windows: array of {start, end} in seconds (0..86400). Clip to [0,86400]; discard invalid (non-finite, reversed end<=start, null/undefined junk); merge overlapping AND touching windows; return percent of day occupied rounded to 1 decimal (0..100 Number); empty/junk -> 0.\n\nThe test file must `import { occupancyPercentOf } from './occ.mjs'` and cover: empty input, full day, overlapping, touching, clipped/reversed, junk input, rounding. Use node:test and node:assert.\n\nReply with ONLY the test file in one ```js code block."},
]
json.dump(tasks, open('/tmp/pi/msrf-build/rw_tasks.json', 'w'), indent=1)
print('wrote', len(tasks), 'real-work tasks; sizes', [len(t['query']) for t in tasks])
