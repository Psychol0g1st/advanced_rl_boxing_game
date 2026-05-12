import { test, expect } from '@playwright/test';
import path from 'path';

async function waitForSceneReady(page: any) {
  await page.waitForFunction(() => {
    const canvas = document.querySelector('canvas');
    return canvas && canvas.width > 0 && canvas.height > 0;
  }, { timeout: 5000 });
  await page.waitForTimeout(3000);
}

test.describe('RL Boxing Arena — Bar Flicker Check', () => {
  test('capture screenshots during active fight to check bar flicker', async ({ page }) => {
    test.setTimeout(60000);
    await page.goto('/');
    await waitForSceneReady(page);

    // Open settings and set both fighters to scripted for active fight
    await page.locator('button[aria-label="Settings"]').click();
    await page.waitForTimeout(300);
    // Close settings popup — Beta is already scripted by default
    // Alfa is human by default, just close and run with defaults
    await page.locator('button[aria-label="Close settings"]').click();
    await page.waitForTimeout(300);

    // Ensure game is NOT paused
    const pauseBtn = page.locator('header button[aria-label="Pause"], header button[aria-label="Play"]');
    const btnText = await pauseBtn.first().textContent();
    if (btnText?.includes('Play')) {
      await pauseBtn.first().click();
      await page.waitForTimeout(300);
    }

    // Create screenshots directory
    const ssDir = 'screenshots';

    // Take a baseline screenshot before heavy action
    await page.screenshot({ path: path.join(ssDir, 'flicker-t0-baseline.png') });

    // Simulate active fighting for 20 seconds, take periodic screenshots
    // Also send punch keys for blue so it actively hits back
    const shots: string[] = [];
    for (let i = 1; i <= 10; i++) {
      // Every ~2 seconds, press punch keys for blue to trigger action
      if (i % 2 === 0) {
        await page.keyboard.press('q'); // alfa punch left
        await page.waitForTimeout(50);
        await page.keyboard.press('e'); // alfa punch right
      }

      // Randomly move alfa a bit so bars move around
      if (i % 3 === 0) {
        await page.keyboard.press('w');
        await page.waitForTimeout(50);
        await page.keyboard.press('a');
      }

      await page.waitForTimeout(2000);

      const fileName = `flicker-t${i * 2}-active.png`;
      const filePath = path.join(ssDir, fileName);
      await page.screenshot({ path: filePath, fullPage: false });
      shots.push(fileName);
    }

    // Final screenshot
    await page.screenshot({ path: path.join(ssDir, 'flicker-final.png') });

    // Basic assertion: at least we took screenshots
    expect(shots.length).toBe(10);
  });
});
