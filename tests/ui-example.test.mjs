import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import vm from "node:vm";

test("Use example fills and focuses the presentation prompt", async () => {
  const html = await readFile(new URL("../ui/index.html", import.meta.url), "utf8");
  assert.doesNotMatch(html, /Complete project workflow|workflow\.svg|workflow-section/);
  assert.doesNotMatch(html, /id="deep-agent-skill"|name="deep_agent_skill"/);
  assert.match(html, /Deep Agent will choose the most useful extra specialist skills/);
  assert.match(html, /skills_comparison_path/);
  const script = html.match(/<script>([\s\S]*?)<\/script>/)?.[1];
  assert.ok(script, "UI script exists");

  const handlers = {};
  const prompt = {
    value: "",
    focused: false,
    selection: null,
    focus() { this.focused = true; },
    setSelectionRange(start, end) { this.selection = [start, end]; },
  };
  const elements = {
    "#status": { className: "", innerHTML: "", textContent: "" },
    "#submit-button": { disabled: false, querySelector: () => ({ textContent: "" }) },
    "#prompt": prompt,
    "#example-prompt": {
      addEventListener(type, callback) { handlers[`example:${type}`] = callback; },
    },
    "#generation-form": {
      addEventListener(type, callback) { handlers[`form:${type}`] = callback; },
    },
  };
  const document = { querySelector: (selector) => elements[selector] };
  const fetch = async () => ({ json: async () => ({ configured: true }) });
  vm.runInNewContext(script, { document, fetch });

  handlers["example:click"]();
  assert.match(prompt.value, /six-slide decision deck/);
  assert.match(prompt.value, /95% MFA adoption target/);
  assert.equal(prompt.focused, true);
  assert.deepEqual(prompt.selection, [prompt.value.length, prompt.value.length]);
});
