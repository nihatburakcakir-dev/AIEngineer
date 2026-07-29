import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const input = JSON.parse(fs.readFileSync(0, "utf8"));
const provider = String(input.provider || "chatgpt").trim().toLowerCase();
const providerConfigs = {
  chatgpt: {
    url: "https://chatgpt.com/",
    prompts: ["#prompt-textarea", 'div[contenteditable="true"][data-lexical-editor="true"]', 'div[contenteditable="true"].ProseMirror'],
    assistants: ['[data-message-author-role="assistant"]'],
    sends: ['[data-testid="send-button"]', 'button[aria-label="Send prompt"]', 'button[aria-label="Send message"]', 'button[aria-label="Gönder"]'],
  },
  gemini: {
    url: "https://gemini.google.com/app",
    prompts: ['rich-textarea .ql-editor[contenteditable="true"]', '.ql-editor[contenteditable="true"]', 'textarea'],
    assistants: ['message-content', '.model-response-text', '[data-test-id="response-content"]'],
    sends: ['button[aria-label*="Send"]', 'button[aria-label*="Gönder"]', 'button.send-button'],
  },
  claude: {
    url: "https://claude.ai/new",
    prompts: ['div[contenteditable="true"].ProseMirror', 'div[contenteditable="true"]'],
    assistants: ['[data-is-streaming="false"]', '.font-claude-response', '[data-testid="assistant-message"]'],
    sends: ['button[aria-label*="Send"]', 'button[aria-label*="Gönder"]'],
  },
  grok: {
    url: "https://grok.com/",
    prompts: ['textarea', 'div[contenteditable="true"]'],
    assistants: ['[data-testid="message-bubble"]:not([data-author="user"])', '.message-bubble'],
    sends: ['button[aria-label*="Submit"]', 'button[aria-label*="Send"]', 'button[type="submit"]'],
  },
  qwen: {
    url: "https://chat.qwen.ai/",
    prompts: ['textarea', 'div[contenteditable="true"]'],
    assistants: ['.response-message-content', '[data-role="assistant"]', '.markdown-body'],
    sends: ['button[aria-label*="Send"]', 'button[aria-label*="发送"]', 'button[type="submit"]'],
  },
};
const providerConfig = providerConfigs[provider];
if (!providerConfig) {
  process.stdout.write(JSON.stringify({ ok: false, error: `unsupported_provider:${provider}` }));
  process.exit(2);
}
const profile = input.profileDir || path.join(
  process.env.LOCALAPPDATA || path.join(os.homedir(), "AppData", "Local"),
  "AIEngineer",
  "ChatGPTBrowserProfile",
);
fs.mkdirSync(profile, { recursive: true });
const conversationStatePath = path.join(profile, `ai-engineer-${provider}-conversation.json`);

function savedConversationUrl() {
  if (input.action === "login" || !fs.existsSync(conversationStatePath)) return "";
  try {
    const state = JSON.parse(fs.readFileSync(conversationStatePath, "utf8"));
    const candidate = String(state.url || "");
    const expectedOrigin = new URL(providerConfig.url).origin;
    return new URL(candidate).origin === expectedOrigin ? candidate : "";
  } catch {
    return "";
  }
}

function saveConversationUrl(page) {
  try {
    const current = page.url();
    const expectedOrigin = new URL(providerConfig.url).origin;
    if (new URL(current).origin !== expectedOrigin) return;
    fs.writeFileSync(conversationStatePath, JSON.stringify({
      provider,
      url: current,
      updatedAt: new Date().toISOString(),
    }, null, 2));
  } catch {
    // Conversation persistence is helpful but must never fail the actual request.
  }
}

function reply(value) {
  process.stdout.write(JSON.stringify(value));
}

async function promptLocator(page) {
  for (const selector of providerConfig.prompts) {
    const matches = page.locator(selector);
    const count = await matches.count();
    for (let index = 0; index < count; index += 1) {
      const candidate = matches.nth(index);
      if (await candidate.isVisible().catch(() => false)) return candidate;
    }
  }
  return null;
}

function assistantLocator(page) {
  return page.locator(providerConfig.assistants.join(", "));
}

async function waitForPromptLocator(page, timeoutMs = 15000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const locator = await promptLocator(page);
    if (locator) return locator;
    await page.waitForTimeout(500);
  }
  return null;
}

async function submitPrompt(page, composer) {
  const userMessages = page.locator('[data-message-author-role="user"]');
  const before = await userMessages.count();
  const sendButtons = providerConfig.sends.map((selector) => page.locator(selector));
  let submitted = false;
  const buttonDeadline = Date.now() + 15000;
  while (Date.now() < buttonDeadline && !submitted) {
    for (const buttons of sendButtons) {
      if (await buttons.count() < 1) continue;
      const button = buttons.first();
      if (!await button.isVisible().catch(() => false)) continue;
      if (!await button.isEnabled().catch(() => false)) continue;
      await button.click();
      submitted = true;
      break;
    }
    if (!submitted) await page.waitForTimeout(400);
  }
  if (!submitted) {
    await composer.press("Enter");
    submitted = true;
  }
  if (provider !== "chatgpt") {
    await page.waitForTimeout(800);
    return;
  }
  const confirmationDeadline = Date.now() + 15000;
  while (Date.now() < confirmationDeadline) {
    if (await userMessages.count() > before) return;
    const stopButton = page.locator('[data-testid="stop-button"]').first();
    if ((await stopButton.count()) > 0 && await stopButton.isVisible().catch(() => false)) return;
    await page.waitForTimeout(400);
  }
  throw new Error("prompt_submit_failed");
}

async function generatedCandidates(page, baseline) {
  return await page.locator("img").evaluateAll((images, known) => images
    .map((image) => ({
      src: image.currentSrc || image.src || "",
      alt: image.alt || "",
      width: image.naturalWidth || 0,
      height: image.naturalHeight || 0,
    }))
    .filter((item) =>
      item.src &&
      item.width >= 256 &&
      item.height >= 256 &&
      !known.includes(item.src) &&
      !item.src.startsWith("data:image/svg")
    ), baseline);
}

let context;
try {
  context = await chromium.launchPersistentContext(profile, {
    channel: "chrome",
    headless: false,
    acceptDownloads: true,
    viewport: { width: 1280, height: 900 },
    args: ["--disable-blink-features=AutomationControlled"],
  });
  const pages = context.pages();
  const page = pages[0] || await context.newPage();
  const rememberedConversation = savedConversationUrl();
  const initialUrl = rememberedConversation || providerConfig.url;
  await page.goto(initialUrl, { waitUntil: "domcontentloaded", timeout: 60000 }).catch(async () => {
    await page.goto(providerConfig.url, { waitUntil: "domcontentloaded", timeout: 60000 });
  });

  if (input.action === "login") {
    const deadline = Date.now() + 10 * 60 * 1000;
    while (Date.now() < deadline) {
      if (await waitForPromptLocator(page, 1000)) {
        reply({ ok: true, status: "connected", profileDir: profile });
        await context.close();
        process.exit(0);
      }
      await page.waitForTimeout(1000);
    }
    throw new Error("login_timeout");
  }

  let composer = await waitForPromptLocator(page);
  if (!composer && rememberedConversation) {
    await page.goto(providerConfig.url, { waitUntil: "domcontentloaded", timeout: 60000 });
    composer = await waitForPromptLocator(page);
  }
  if (!composer) {
    const title = await page.title().catch(() => "");
    const currentUrl = page.url();
    throw new Error(`login_required|${currentUrl}|${title}`);
  }
  if (input.action === "status") {
    reply({ ok: true, status: "connected", profileDir: profile });
    await context.close();
    process.exit(0);
  }

  if (input.action === "chat") {
    const assistants = assistantLocator(page);
    const before = await assistants.count();
    if (input.referenceImage) {
      const fileInput = page.locator('input[type="file"]');
      if (await fileInput.count() < 1) throw new Error("upload_control_not_found");
      await fileInput.first().setInputFiles(input.referenceImage);
      await page.waitForTimeout(1200);
    }
    await composer.fill(input.prompt).catch(async () => {
      await composer.click();
      await page.keyboard.insertText(input.prompt);
    });
    await submitPrompt(page, composer);
    const deadline = Date.now() + (input.timeoutMs || 420000);
    let stableText = "";
    let stablePasses = 0;
    while (Date.now() < deadline) {
      const count = await assistants.count();
      if (count > before) {
        const text = (await assistants.nth(count - 1).innerText()).trim();
        if (text && text === stableText) stablePasses += 1;
        else {
          stableText = text;
          stablePasses = 0;
        }
        const stopButton = page.locator('[data-testid="stop-button"]').first();
        const stopVisible =
          (await stopButton.count()) > 0 && (await stopButton.isVisible().catch(() => false));
        if (stableText && stablePasses >= 2 && !stopVisible) break;
      }
      await page.waitForTimeout(1000);
    }
    if (!stableText) throw new Error("chat_timeout");
    saveConversationUrl(page);
    reply({ ok: true, status: "answered", text: stableText, profileDir: profile });
    await context.close();
    process.exit(0);
  }

  if (provider !== "chatgpt") throw new Error(`image_generation_not_supported:${provider}`);

  const baseline = await page.locator("img").evaluateAll((images) =>
    images.map((image) => image.currentSrc || image.src || "").filter(Boolean));

  if (input.referenceImage) {
    const fileInput = page.locator('input[type="file"]');
    if (await fileInput.count() < 1) throw new Error("upload_control_not_found");
    await fileInput.first().setInputFiles(input.referenceImage);
    await page.waitForTimeout(1200);
  }

  const request = [
    input.prompt,
    input.referenceImage
      ? "Use the uploaded image as the visual reference. Preserve unrelated details unless the request explicitly changes them."
      : "",
    input.width && input.height
      ? `Required output aspect ratio: ${input.width}:${input.height}. Generate the highest available quality.`
      : "Generate the highest available quality.",
  ].filter(Boolean).join("\n\n");

  await composer.fill(request);
  await submitPrompt(page, composer);

  const deadline = Date.now() + (input.timeoutMs || 420000);
  let candidates = [];
  while (Date.now() < deadline) {
    candidates = await generatedCandidates(page, baseline);
    if (candidates.length) break;
    await page.waitForTimeout(2000);
  }
  if (!candidates.length) throw new Error("generation_timeout");

  const image = candidates[candidates.length - 1];
  if (!image.src.startsWith("http")) throw new Error("generated_image_url_unavailable");
  const response = await context.request.get(image.src, { timeout: 60000 });
  if (!response.ok()) throw new Error(`image_download_http_${response.status()}`);
  const bytes = await response.body();
  fs.mkdirSync(path.dirname(input.outputPath), { recursive: true });
  fs.writeFileSync(input.outputPath, bytes);
  saveConversationUrl(page);

  reply({
    ok: true,
    status: "generated",
    outputPath: input.outputPath,
    sourceUrl: image.src.split("?")[0],
    naturalWidth: image.width,
    naturalHeight: image.height,
    profileDir: profile,
  });
  await context.close();
} catch (error) {
  reply({ ok: false, error: String(error?.message || error), profileDir: profile });
  if (context) await context.close().catch(() => {});
  process.exitCode = 2;
}
