import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtemp, readFile, rm, stat } from "node:fs/promises";
import os from "node:os";
import path from "node:path";
import test from "node:test";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("renderer emits a six-slide OOXML PowerPoint from the benchmark brief", async () => {
  const tempDir = await mkdtemp(path.join(os.tmpdir(), "pptx-studio-"));
  const output = path.join(tempDir, "renderer.pptx");
  try {
    const run = spawnSync(
      process.execPath,
      [
        path.join(root, ".claude/skills/powerpoint-generation/scripts/build_deck.mjs"),
        "--spec", path.join(root, "samples/benchmark/deck.json"),
        "--output", output,
      ],
      { cwd: root, encoding: "utf8" },
    );
    assert.equal(run.status, 0, run.stderr);
    const file = await readFile(output);
    assert.equal(file.subarray(0, 2).toString("hex"), "504b");
    assert.ok((await stat(output)).size > 20_000);
    assert.match(run.stdout, /"slides":6/);
  } finally {
    await rm(tempDir, { recursive: true, force: true });
  }
});
