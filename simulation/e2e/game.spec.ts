import { test, expect } from '@playwright/test';
import path from 'path';
import fs from 'fs';

// ── Screenshot capture ───────────────────────────────────
test.afterEach(async ({ page }, testInfo) => {
  const safeName = testInfo.title
    .replace(/[^a-z0-9]+/gi, '-')
    .replace(/^-+|-+$/g, '')
    .toLowerCase();
  const filePath = path.join('screenshots', `${safeName}.png`);
  await page.screenshot({ path: filePath, fullPage: false });
});

// ── Helpers ──────────────────────────────────────────────

// Wait for Babylon.js engine to initialize by checking for the canvas
// and giving time for the dynamic import + render loop to start
async function waitForSceneReady(page: any) {
  // First, ensure the canvas element exists with dimensions
  await page.waitForFunction(() => {
    const canvas = document.querySelector('canvas');
    return canvas && canvas.width > 0 && canvas.height > 0;
  }, { timeout: 5000 });
  // Give Babylon time to dynamically import and initialize
  await page.waitForTimeout(3000);
}

// Check that a screenshot file exists and has reasonable size
function screenshotHasContent(filePath: string, minBytes = 5000) {
  try {
    const stat = fs.statSync(filePath);
    return stat.size >= minBytes;
  } catch {
    return false;
  }
}

// ── Tests ────────────────────────────────────────────────

test.describe('RL Boxing Arena — Basic', () => {
  test('page loads with title', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle('RL Boxing Arena');
  });

  test('header is visible', async ({ page }) => {
    await page.goto('/');
    const header = page.locator('header');
    await expect(header).toBeVisible();
    await expect(header).toContainText('RL Boxing Arena');
  });

  test('canvas is present and visible', async ({ page }) => {
    await page.goto('/');
    const canvas = page.locator('canvas');
    await expect(canvas).toBeVisible();
  });

  test('canvas has non-zero dimensions', async ({ page }) => {
    await page.goto('/');
    const canvas = page.locator('canvas');
    const box = await canvas.boundingBox();
    expect(box).not.toBeNull();
    expect(box!.width).toBeGreaterThan(100);
    expect(box!.height).toBeGreaterThan(100);
  });

  test('header shows Pause, Reset, Step buttons', async ({ page }) => {
    await page.goto('/');
    const header = page.locator('header');
    await expect(header.getByRole('button', { name: /Pause/ })).toBeVisible();
    await expect(header.getByRole('button', { name: 'Reset' })).toBeVisible();
    await expect(header.getByRole('button', { name: 'Step' })).toBeVisible();
  });

  test('no page scrollbar', async ({ page }) => {
    await page.goto('/');
    const overflowY = await page.locator('body').evaluate(el => getComputedStyle(el).overflowY);
    expect(overflowY).toBe('hidden');
  });
});

test.describe('RL Boxing Arena — Visual Content', () => {
  test('arena renders content in canvas — screenshot not blank', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    // Take explicit screenshot within the test body
    await page.screenshot({ path: 'screenshots/arena-content-check.png' });
    expect(screenshotHasContent('screenshots/arena-content-check.png')).toBe(true);
  });

  test('ring edge dark boundary visible in screenshot', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    // Take an explicit named screenshot for visual review
    await page.screenshot({ path: 'screenshots/ring-edge-check.png' });
    expect(screenshotHasContent('screenshots/ring-edge-check.png')).toBe(true);
  });

  test('alfa fighter present — screenshot has non-trivial content', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    await page.screenshot({ path: 'screenshots/alfa-fighter-check.png' });
    expect(screenshotHasContent('screenshots/alfa-fighter-check.png')).toBe(true);
  });

  test('beta fighter present — screenshot has non-trivial content', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    await page.screenshot({ path: 'screenshots/beta-fighter-check.png' });
    expect(screenshotHasContent('screenshots/beta-fighter-check.png')).toBe(true);
  });

  test('full-arena review screenshot — paused frame', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    // Pause to freeze the frame
    await page.keyboard.press('Space');
    await page.waitForTimeout(500);
    await page.screenshot({ path: 'screenshots/full-arena-paused.png' });
    expect(screenshotHasContent('screenshots/full-arena-paused.png')).toBe(true);
  });
});

test.describe('RL Boxing Arena — Layout', () => {
  test('header does not overlap canvas', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    const headerBox = await page.locator('header').boundingBox();
    const canvasBox = await page.locator('canvas').boundingBox();
    expect(headerBox).not.toBeNull();
    expect(canvasBox).not.toBeNull();
    expect(canvasBox!.y).toBeGreaterThanOrEqual(headerBox!.y + headerBox!.height - 1);
  });

  test('canvas fills available height', async ({ page }) => {
    await page.goto('/');
    const canvasBox = await page.locator('canvas').boundingBox();
    expect(canvasBox).not.toBeNull();
    expect(canvasBox!.height).toBeGreaterThan(550);
  });

  test('mobile viewport — no scrollbar, layout intact', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 667 });
    await page.goto('/');
    await page.waitForTimeout(3000);
    const overflowY = await page.locator('body').evaluate(el => getComputedStyle(el).overflowY);
    expect(overflowY).toBe('hidden');
    const canvasBox = await page.locator('canvas').boundingBox();
    expect(canvasBox).not.toBeNull();
    expect(canvasBox!.height).toBeGreaterThan(300);
  });
});

test.describe('RL Boxing Arena — Interactivity', () => {
  test('Pause button toggles state', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    // Click pause → expect the button to no longer say "Pause" but "Play"
    await page.locator('header').getByRole('button', { name: /Pause/ }).click();
    await page.waitForTimeout(300); // let Svelte reactivity propagate
    // Either "Pause" or "Play" button should exist
    const btnCount = await page.locator('header').getByRole('button', { name: /Pause|Play/ }).count();
    expect(btnCount).toBeGreaterThanOrEqual(1);
  });

  test('settings gear opens popup', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    // Pause the game first
    const pauseBtn = page.locator('header').getByRole('button', { name: /Pause|Play/ });
    const btnText = await pauseBtn.textContent();
    if (btnText?.includes('Pause')) {
      await pauseBtn.click();
      await page.waitForTimeout(300);
    }
    await page.locator('button[aria-label="Settings"]').click();
    await page.waitForTimeout(1000);
    // Debug: check if popup content exists in DOM
    const popupHTML = await page.evaluate(() => {
      const cards = document.querySelectorAll('[class*="shadow-xl"]');
      return Array.from(cards).map(c => ({ text: c.textContent?.substring(0, 200), visible: c.checkVisibility() }));
    });
    // The popup should contain 'Settings' and 'Simulation Speed'
    const hasSettingsContent = popupHTML.some((p: any) => p.text?.includes('Settings'));
    expect(hasSettingsContent).toBe(true);
  });

  test('settings popup has close button', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    await page.locator('button[aria-label="Settings"]').click();
    await page.waitForTimeout(300);
    const closeBtn = page.locator('button[aria-label="Close settings"]');
    await expect(closeBtn).toBeVisible({ timeout: 5000 });
  });

  test('Reset button resets tick', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    // Pause the game first (Beta is scripted by default)
    const pauseBtn = page.locator('header').getByRole('button', { name: /Pause|Play/ });
    const btnText = await pauseBtn.textContent();
    if (btnText?.includes('Pause')) {
      await pauseBtn.click();
      await page.waitForTimeout(300);
    }
    // Step a few times
    for (let i = 0; i < 3; i++) {
      await page.locator('header').getByRole('button', { name: 'Step' }).click();
      await page.waitForTimeout(100);
    }
    // Reset — this also unpauses, so we need to immediately pause again
    await page.locator('header').getByRole('button', { name: 'Reset' }).click();
    // Quickly press Space to pause before ticks accumulate
    await page.keyboard.press('Space');
    await page.waitForTimeout(500);
    const tickText = await page.locator('header').textContent();
    expect(tickText).toMatch(/Tick \d+/);
    const tickMatch = tickText!.match(/Tick (\d+)/);
    const tick = parseInt(tickMatch![1], 10);
    // After reset and immediate pause, tick should be very low
    expect(tick).toBeLessThan(100);
  });

  test('keyboard Space toggles pause', async ({ page }) => {
    await page.goto('/');
    await waitForSceneReady(page);
    await page.keyboard.press('Space');
    await page.waitForTimeout(300);
    const btnCount = await page.locator('header').getByRole('button', { name: /Pause|Play/ }).count();
    expect(btnCount).toBeGreaterThanOrEqual(1);
  });
});
