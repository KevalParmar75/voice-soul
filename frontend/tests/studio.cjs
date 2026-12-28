// Run against an isolated API with a disposable account. See docs/STUDIO.md.
const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const api = process.env.TEST_API;
const token = process.env.TEST_TOKEN;
assert(api && token);
(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage();
  page.on("pageerror", (e) => console.log(e.message));
  page.setDefaultTimeout(12000);
  try {
    await page.addInitScript(
      (value) => localStorage.setItem("svw_auth_token", value),
      token,
    );
    await page.route("**/api/**", async (route) => {
      const url = new URL(route.request().url());
      const response = await route.fetch({ url: api + url.pathname });
      if (
        process.env.TEST_CLONE_UI === "1" &&
        url.pathname === "/api/studio" &&
        route.request().method() === "GET"
      ) {
        await route.fulfill({
          response,
          json: { ...(await response.json()), available: true },
        });
        return;
      }
      await route.fulfill({ response });
    });
    await page.route("https://fonts.**", (r) => r.abort());
    await page.goto("http://localhost:3000/studio", {
      waitUntil: "domcontentloaded",
      timeout: 90000,
    });
    const click = (name) =>
      page.getByRole("button", { name, exact: true }).last().click();
    const openMenu = (label) =>
      page
        .locator(".svw-dropdown")
        .filter({
          has: page.getByText(label, { exact: true }),
        })
        .locator(".svw-dropdown-control")
        .click();
    const select = async (label, name) => {
      await openMenu(label);
      await page.getByRole("option", { name, exact: true }).click();
    };
    await page.locator(".studioHero").waitFor();
    await click("Create assistant");
    await page.getByLabel("Assistant name").fill("North");
    await click("Create assistant");
    await select("Source type", "FAQ");
    await page.getByLabel("Question", { exact: true }).fill("Refund policy");
    await page
      .getByLabel("Answer", { exact: true })
      .fill("Refunds take thirty days.");
    await click("Add source");
    await page.getByText("Index updated").waitFor();
    await click("Overview");
    await click("Content");
    assert.equal(await page.locator('[name="name"]').inputValue(), "Refund policy");
    assert.equal(await page.locator('[name="text"]').inputValue(), "Refunds take thirty days.");
    await page.locator('[name="text"]').fill("Refunds take up to thirty days.");
    await click("Save changes");
    await page.getByText("Index updated").waitFor();
    await select("Saved source", "Add another source");
    assert.equal(await page.locator('[name="name"]').inputValue(), "");
    await click("Overview");
    await page.locator(".compactHero").waitFor();
    await click("Clone my voice");
    await page.locator(".customVoices").waitFor();
    await click("Voice identity");
    await openMenu("Voice and language");
    await page.getByPlaceholder("Search voices or languages").fill("Simran");
    await page.keyboard.press("ArrowDown");
    await page.keyboard.press("Enter");
    await page.getByText("English · Simran", { exact: true }).first().waitFor();
    if (process.env.TEST_CLONE_UI === "1") {
      await click("Clone my voice");
      await page.getByLabel("Voice name").fill("My test voice");
      await click("Show my reading script");
      await page.locator(".customVoices blockquote").first().waitFor();
      for (const width of [1280, 390]) {
        await page.setViewportSize({ width, height: 850 });
        assert(
          await page.evaluate(
            () => document.documentElement.scrollWidth <= innerWidth,
          ),
        );
      }
      await page.getByText("Upload a WAV file instead").click();
      const submit = page.getByRole("button", {
        name: "Verify and create voice",
      });
      assert.equal(await submit.count(), 0);
      await page.locator(".customVoices input[type=file]").setInputFiles({
        name: "sample.wav",
        mimeType: "audio/wav",
        buffer: Buffer.from("invalid"),
      });
      assert(await submit.isDisabled());
      await page.locator(".customVoices input[type=checkbox]").check();
      await submit.click();
      await page
        .getByText(/Use a 10.*second mono|Sarvam is not configured/)
        .waitFor();
      await click("Cancel");
      await page.setViewportSize({ width: 1280, height: 850 });
    }
    await click("Save profile");
    await page.getByText("Saved", { exact: true }).waitFor();
    await click("Agent");
    await page.getByLabel("Welcome message").fill("Welcome to North");
    await click("Save agent");
    await page.getByText("Saved", { exact: true }).waitFor();
    await page.getByLabel("Question", { exact: true }).fill("Refund policy");
    await click("Ask assistant");
    await page
      .locator("section strong")
      .filter({ hasText: /thirty days/i })
      .waitFor();
    await click("Widget");
    const frame = page.frameLocator("iframe[title='Live widget preview']");
    await frame.getByText("Welcome to North").waitFor();
    await select("Theme", "Dark");
    await frame.locator("#svw-panel").waitFor();
    await click("Save widget");
    await page.getByText("Saved", { exact: true }).waitFor();
    const snippet = await page.locator("article code").innerText();
    assert(!snippet.includes(token));
    for (const width of [1280, 390]) {
      await page.setViewportSize({ width, height: 850 });
      assert(
        await page.evaluate(
          () => document.documentElement.scrollWidth <= innerWidth,
        ),
      );
    }
    if (process.env.TEST_CLONE_UI === "1") {
      // Simulate successful enrollment without sending recordings to a provider.
      let profile;
      await page.route("**/api/studio/voices", (route) =>
        route.fulfill({ json: { speaker: "custom-test" } }),
      );
      await page.route("**/api/studio/*/profile", (route) => {
        profile = route.request().postDataJSON();
        return route.fulfill({ json: profile });
      });
      await page.route("**/api/studio", async (route) => {
        const response = await route.fetch({ url: api + "/api/studio" });
        const data = await response.json();
        data.available = true;
        data.custom["custom-test"] = { name: "North voice", language: "en-IN" };
        if (profile) Object.assign(data.assistants[0], { profile, voice: profile.speaker });
        await route.fulfill({ response, json: data });
      });
      await click("Overview");
      await click("Clone my voice");
      await page.getByLabel("Voice name").fill("North voice");
      await click("Show my reading script");
      await page.getByText("Upload a WAV file instead").click();
      await page.locator(".customVoices input[type=file]").setInputFiles({
        name: "sample.wav", mimeType: "audio/wav", buffer: Buffer.from("fixture"),
      });
      await page.locator(".customVoices input[type=checkbox]").check();
      await click("Verify and create voice");
      assert.equal(profile, undefined);
      await click("Use voice for North");
      await page.getByText("Your voice is active").waitFor();
      assert.equal(profile.speaker, "custom-test");
      await click("Test assistant");
      await page.getByText("Test saved assistant").waitFor();
    }
    await page.setContent(snippet);
    await page.locator("#svw-fab").click();
    await page.getByText("Welcome to North").waitFor();
    assert.equal(
      await page
        .locator("#svw-panel")
        .evaluate((el) => getComputedStyle(el).backgroundColor),
      "rgb(15, 17, 21)",
    );
    console.log("Studio and embedded widget passed");
  } catch (e) {
    console.log((await page.locator("body").innerText()).slice(0, 550));
    throw e;
  } finally {
    await browser.close();
  }
})().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
