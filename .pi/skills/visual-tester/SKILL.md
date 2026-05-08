---
name: visual-tester
description: |
  Runs Playwright e2e tests with screenshot capture and uses an
  image-capable LLM to visually inspect screenshots for regressions.
  Fully task-driven — the calling agent specifies the test scope
  and visual criteria. No hardcoded project assumptions.
---

# Visual Tester

## Overview

A generic visual-testing skill that combines Playwright test automation
with AI-powered visual inspection. The caller decides **what to test**
and **what to check for** — this skill handles the mechanics.

## When to Call

After any frontend change where visual correctness matters:
- Svelte/React/Vue component changes
- CSS/Tailwind layout changes
- Canvas/WebGL rendering changes
- Popup/dialog/overlay changes
- Any change where "does it look right?" matters

## Required Task Parameters

The calling agent MUST provide **both** of these in the task:

### 1. Test Scope

What tests to run. Any of:
- `"run all e2e tests"` — full Playwright suite
- `"run e2e/settings.spec.ts"` — single spec file
- `"run tests matching 'popup'"` — grep pattern
- A custom shell command (e.g. `cd simulation && pnpm test:e2e`)

### 2. Visual Criteria

What to look for in screenshots. A concrete checklist, e.g.:
```
- Header shows title and control buttons
- Canvas renders (not black/empty)
- Blue and red fighters are visible
- Health bars appear above fighters
- No horizontal scrolling on 1280px viewport
```

If either is missing, the agent will ask for it before proceeding.

## What the Agent Does

1. **Parses** the task for scope and criteria
2. **Ensures** Playwright is configured for screenshot capture (`screenshot: 'on'`)
3. **Ensures** test files save named screenshots (adds `afterEach` hook if missing)
4. **Runs** the specified tests
5. **Collects** all captured screenshots
6. **Reads** each screenshot using the image-capable model
7. **Analyzes** each screenshot against the caller's criteria only
8. **Reports** a structured pass/fail per criterion per screenshot

## Example Invocations

```typescript
// Full suite with specific visual checks
subagent({
  agent: "visual-tester",
  task: `Run all e2e tests (pnpm test:e2e in simulation/). Visual criteria:
- Canvas is not black/empty, shows arena circle
- Both fighters (blue left, red right) visible
- Header: title, Pause/Step/Reset buttons, score badges
- No horizontal scrolling`
})

// Single spec, focused check
subagent({
  agent: "visual-tester",
  task: `Run only e2e/settings.spec.ts. Visual criteria:
- Settings popup opens with gear click
- Speed options (1×, 2×, 4×) visible
- Close button works, popup disappears`
})

// Custom command, layout check only
subagent({
  agent: "visual-tester",
  task: `Run: cd simulation && npx playwright test -g "header". Visual criteria:
- No overlapping elements
- Buttons are aligned horizontally
- No text truncation`
})
```

## Report Format

The agent produces a table per screenshot × criterion:

| Screenshot | Criterion | Verdict | Notes |
|---|---|---|---|
| page-loads.png | Canvas not black | ✅ | — |
| page-loads.png | Fighters visible | ❌ | Only blue fighter present |
| header-layout.png | No overlapping | ⚠️ | Score badge slightly overflows |

Verdicts: ✅ PASS · ⚠️ WARNING · ❌ FAIL · ➖ N/A

## Troubleshooting

### Empty/black canvas
- Check ResizeObserver fires, canvas has non-zero dimensions
- Check rendering engine initializes without console errors
- Check canvas parent has height (flex-1 with proper parent)

### Screenshots not captured
- Verify `screenshot: 'on'` in Playwright config
- Verify `afterEach` hook or explicit `page.screenshot()` calls
- Check screenshots directory exists and is writable

### Layout issues
- Verify `html, body { height: 100%; overflow: hidden }` if full-viewport
- Check flex layout chain propagates height
- Check for missing `min-h-0` on flex children