import { preview } from "vite";
import { chromium } from "playwright";
import assert from "node:assert/strict";
const server = await preview({
  preview: { host: "127.0.0.1", port: 0, proxy: { "/api": process.argv[2] } },
});

const browser = await chromium.launch({
  args: ["--no-proxy-server"],
  channel: "msedge",
  headless: true,
});
try {
  const page = await browser.newPage();
  page.on("pageerror", (err) => console.error(err.message));
  page.on("response", (r) => {
    if (r.status() >= 400) console.error(r.status(), new URL(r.url()).pathname);
  });
  page.setDefaultTimeout(30000);
  await page.goto(server.resolvedUrls.local[0]);
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await click("Get started");
  await page.getByLabel("Email").fill(crypto.randomUUID() + "@browser.invalid");
  await page.getByLabel("Password").fill(crypto.randomUUID());
  await page.getByLabel("Address").fill("Local test address");
  await click("Continue");
  await page.locator("summary").first().waitFor();
  await page.locator("summary").first().click();
  await page.locator("details[open] article").first().waitFor();
  await click("Genie");
  await page.getByLabel("Message").fill("order spicy food under 700");
  await click("Send");
  await page.getByText("Review the total", { exact: false }).waitFor();
  await click("Confirm order");
  await page.getByText("PLACED", { exact: true }).waitFor();
  await click("Cancel order");
  await page.getByText("CANCELLED", { exact: true }).waitFor();
  await page.setViewportSize({ width: 380, height: 800 });
  await click("Discover");
  assert(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
  );
  console.log("Browser order flow and mobile width passed");
} finally {
  await browser.close();
  server.httpServer.closeAllConnections();
  await server.close();
}
