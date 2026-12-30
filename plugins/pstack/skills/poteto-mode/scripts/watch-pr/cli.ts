import { setTimeout as delay } from "node:timers/promises";
import { parseArgs as parseOptions } from "node:util";
import {
  GhGitHubReader,
  WatcherQueryError,
  discoverStack,
  resolveContext,
} from "./github.ts";
import {
  runQueued,
  runSimple,
  statusQueryVerdict,
  verdictFactory,
  type WatchClock,
} from "./policy.ts";
import { renderJson, renderPretty } from "./render.ts";
import type * as T from "./types.ts";
import { nonEmpty, parsePrNumber } from "./types.ts";
export type CliOptions = {
  readonly owner: string | null;
  readonly repo: string | null;
  readonly pr: T.PrNumber | null;
  readonly stackPrs: readonly T.PrNumber[];
  readonly statusOnly: boolean;
  readonly pretty: boolean;
  readonly polling: T.PollingOptions;
} & (
  | { readonly mode: "queued-stack"; readonly trunk: string }
  | { readonly mode: "single" | "stack"; readonly trunk?: never }
);
const help = `Usage: watch-pr [--owner NAME --repo NAME] [--pr N] [options]
Watch one PR, a connected stack or a frozen queue. JSON (NDJSON while polling) is the default.
  --stack                       Watch the connected open stack
  --queued-stack --trunk BRANCH Wait for merges into BRANCH
  --stack-prs N,N,...           Frozen bottom-to-top list required for queued mode
  --interval SECONDS            Poll interval (60)
  --sweep-interval SECONDS      Whole-stack sweep interval (300)
  --timeout SECONDS             Deadline (0 disables it)
  --max-query-errors N          Consecutive query-error budget (5)
  --status-only                 Print one snapshot without polling
  --allow-draft                 Ignore the draft gate
  --pretty                      Render human-readable output
  -h, --help                    Show this help
`;

function seconds(name: string, value: string, allowZero = false): number {
  const parsed = Number(value);
  if (!value.trim() || !Number.isFinite(parsed) || parsed < 0 || (!allowZero && parsed === 0))
    throw new Error(`option '--${name} <seconds>' argument '${value}' is invalid`);
  return parsed;
}
function prNumber(value: string): T.PrNumber {
  return parsePrNumber(Number(value.replace(/^#/, "")));
}
function stackPrList(value: string): T.PrNumber[] {
  const numbers = value.split(",").map((part) => prNumber(part.trim()));
  if (new Set(numbers).size !== numbers.length)
    throw new Error("--stack-prs contains a duplicate PR");
  return numbers;
}

export function parseArgs(argv: readonly string[]): CliOptions {
  const { values } = parseOptions({
    args: [...argv],
    options: {
      owner: { type: "string" },
      repo: { type: "string" },
      pr: { type: "string" },
      stack: { type: "boolean" },
      "queued-stack": { type: "boolean" },
      trunk: { type: "string" },
      "stack-prs": { type: "string" },
      interval: { type: "string", default: "60" },
      "sweep-interval": { type: "string", default: "300" },
      timeout: { type: "string", default: "0" },
      "max-query-errors": { type: "string", default: "5" },
      "status-only": { type: "boolean" },
      "allow-draft": { type: "boolean" },
      pretty: { type: "boolean" },
    },
  });
  if (values.stack && values["queued-stack"])
    throw new Error("--stack conflicts with --queued-stack");
  if (!values["queued-stack"] && (values["stack-prs"] !== undefined || values.trunk !== undefined))
    throw new Error("--stack-prs and --trunk require --queued-stack");
  const maxQueryErrors = Number(values["max-query-errors"]);
  if (!Number.isSafeInteger(maxQueryErrors) || maxQueryErrors <= 0)
    throw new Error("--max-query-errors must be a positive integer");
  const common = {
    owner: values.owner ?? null,
    repo: values.repo ?? null,
    pr: values.pr === undefined ? null : prNumber(values.pr),
    stackPrs: values["stack-prs"] === undefined ? [] : stackPrList(values["stack-prs"]),
    statusOnly: values["status-only"] ?? false,
    pretty: values.pretty ?? false,
    polling: {
      interval: seconds("interval", values.interval),
      sweepInterval: seconds("sweep-interval", values["sweep-interval"]),
      timeout: seconds("timeout", values.timeout, true),
      maxQueryErrors,
      allowDraft: values["allow-draft"] ?? false,
    },
  };
  if (values["queued-stack"]) {
    if (!values.trunk?.trim())
      throw new Error("--queued-stack requires --trunk <branch>");
    if (common.stackPrs.length === 0)
      throw new Error("--queued-stack requires --stack-prs <n,...>");
    return { ...common, mode: "queued-stack", trunk: values.trunk };
  }
  return { ...common, mode: values.stack ? "stack" : "single" };
}
export interface CliRuntime {
  readonly reader: T.GitHubReader;
  readonly clock: WatchClock;
  readonly stdout: (value: string) => void;
  readonly stderr: (value: string) => void;
}
function realRuntime(): CliRuntime {
  return {
    reader: new GhGitHubReader(),
    clock: {
      now: () => performance.now() / 1_000,
      observedAt: () => new Date().toISOString(),
      sleep: async (seconds) => {
        await delay(seconds * 1_000);
      },
    },
    stdout: (value) => process.stdout.write(value),
    stderr: (value) => process.stderr.write(value),
  };
}
export async function main(
  argv: readonly string[],
  runtime: CliRuntime = realRuntime()
): Promise<number> {
  if (argv.includes("--help") || argv.includes("-h")) {
    runtime.stdout(help);
    return 0;
  }
  let options: CliOptions;
  try {
    options = parseArgs(argv);
  } catch (error) {
    runtime.stderr(`error: ${error instanceof Error ? error.message : String(error)}\n`);
    return 64;
  }
  const render = options.pretty ? renderPretty : renderJson;
  const emit = (verdict: T.ProgressVerdict): void =>
    runtime.stdout(render(verdict));
  let contexts: T.NonEmpty<T.PrContext>;
  try {
    const seed = await resolveContext({
      reader: runtime.reader,
      owner: options.owner,
      repo: options.repo,
      pr: options.pr ?? options.stackPrs[0] ?? null,
    });
    contexts =
      nonEmpty(options.stackPrs.map((number) => ({ ...seed, number }))) ??
      (options.mode === "single"
        ? [seed]
        : await discoverStack(runtime.reader, seed));
  } catch (error) {
    if (!(error instanceof WatcherQueryError)) throw error;
    const verdict = statusQueryVerdict(
      verdictFactory(runtime.clock, options.mode),
      1,
      error.failure
    );
    runtime.stdout(render(verdict));
    return verdict.exitCode;
  }
  const dependencies = { reader: runtime.reader, clock: runtime.clock, emit };
  const verdict =
    options.mode === "queued-stack" && !options.statusOnly
      ? await runQueued({
          dependencies,
          contexts,
          trunk: options.trunk,
          options: options.polling,
        })
      : await runSimple({
          dependencies,
          contexts,
          mode: options.mode,
          trunk: options.trunk,
          statusOnly: options.statusOnly,
          options: options.polling,
        });
  runtime.stdout(render(verdict));
  return verdict.exitCode;
}
