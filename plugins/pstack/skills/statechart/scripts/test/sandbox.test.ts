import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { test } from "node:test";
import { pathToFileURL } from "node:url";

const entry = path.join(import.meta.dirname, "../statechart.ts");
const clean = path.join(import.meta.dirname, "lean-corpus/Clean");

test("a Lean extractor completes when the sandbox closes child pipes", { skip: process.platform === "win32" }, () => {
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "statechart-pipes-"));
  const out = path.join(tmp, "out");
  const log = path.join(tmp, "cli.log");
  const fd = fs.openSync(log, "w");
  try {
    const preload = path.join(tmp, "closed-pipes.mjs");
    fs.writeFileSync(preload, `
      import cp from "node:child_process";
      import { syncBuiltinESMExports } from "node:module";
      const { spawn } = cp;
      cp.spawn = (cmd, args, options) => spawn(cmd, args, {
        ...options,
        stdio: Array.isArray(options.stdio)
          ? options.stdio.map(mode => mode === "pipe" ? "ignore" : mode)
          : options.stdio,
      });
      syncBuiltinESMExports();
    `);
    const extractor = path.join(tmp, "extract.mjs");
    fs.writeFileSync(extractor, `
      import fs from "node:fs";
      process.stdout.write(fs.readFileSync(new URL("facts.json", import.meta.url)));
    `);
    fs.copyFileSync(path.join(clean, "facts.json"), path.join(tmp, "facts.json"));
    const result = spawnSync(
      process.execPath,
      ["--import", pathToFileURL(preload).href, entry, path.join(clean, "Clean.lean"), "main", "--out", out],
      {
        env: { ...process.env, STATECHART_LEAN_EXTRACT_CMD: extractor, STATECHART_LEAN_REPLAY: "" },
        stdio: ["ignore", fd, fd],
        timeout: 15_000,
      },
    );
    assert.ifError(result.error);
    assert.equal(result.status, 0, fs.readFileSync(log, "utf8"));
    for (const name of ["report.md", "proof.mmd", "lemmas.mmd", "facts.json"])
      assert.deepEqual(fs.readFileSync(path.join(out, name)), fs.readFileSync(path.join(clean, name)));
  } finally {
    fs.closeSync(fd);
    fs.rmSync(tmp, { recursive: true, force: true });
  }
});
