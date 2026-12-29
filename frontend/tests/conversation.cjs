const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");

(async () => {
  const browser = await chromium.launch({ args: ["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"] });
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(60000);
    const histories = [];
    await page.route("**/api/**", async route => {
      const path = new URL(route.request().url()).pathname;
      let json = {};
      if (path === "/api/auth/me") json = { user: { id: "alice", name: "Alice" } };
      if (path === "/api/voice-ask") {
        histories.push(route.request().postDataBuffer().includes('name="conversation_history"'));
        json = { transcript: "Private question", answer: "Reply " + histories.length };
      }
      await route.fulfill({ json, headers: { "access-control-allow-origin": "*" } });
    });
    await page.goto("http://localhost:3000/", { waitUntil: "domcontentloaded" });
    await page.evaluate(() => localStorage.setItem("svw_auth_token", "test-session"));
    await page.reload({ waitUntil: "domcontentloaded" });
    const ask = async () => {
      const n = histories.length + 1;
      await page.getByLabel("Ask Voice Soul by voice").click();
      await page.waitForTimeout(850);
      await page.getByLabel("Stop recording and send").click();
      await page.getByText("Reply " + n, { exact: true }).waitFor();
    };
    await page.getByLabel("Sign out", { exact: true }).waitFor();
    await ask();
    await ask();
    await page.getByLabel("Sign out", { exact: true }).click();
    await page.locator(".svw-hero-reply").waitFor({ state: "detached" });
    await ask();
    assert.equal(await page.getByText("Clear chat", { exact: true }).count(), 0);
    await Promise.all([
      page.waitForResponse("**/api/health"),
      page.reload({ waitUntil: "domcontentloaded" }),
    ]);
    await ask();
    assert.deepEqual(histories, [false, true, false, false]);
    await page.goto("http://localhost:3000/demo", { waitUntil: "domcontentloaded" });
    await page.locator("#svw-fab").click();
    for (const n of [5, 6, 7]) {
      await page.locator("#svw-input").fill("Question " + n);
      await page.locator("#svw-input").press("Enter");
      await page.getByText("Reply " + n, { exact: true }).waitFor();
      if (n === 6) {
        await page.locator("#svw-close").click();
        await page.locator("#svw-fab").click();
        assert.equal(await page.locator(".svw-msg.user").count(), 0);
      }
    }
    assert.deepEqual(histories.slice(4), [false, true, false]);
    console.log("Conversation isolation passed");
  } finally {
    await browser.close();
  }
})();
