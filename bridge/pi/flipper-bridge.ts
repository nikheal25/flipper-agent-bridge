/**
 * Flipper agent bridge: the pi extension. Every pi session shows up on the Flipper like a Claude
 * Code or Cursor session does.
 *
 * pi loads this file in its own process (`flipper-bridge pi install` adds its path to pi's settings.json),
 * so it talks to the bridge daemon's socket directly: no process per event, and it knows more than
 * a hook does:
 *
 *   - a message picked on the Flipper's Queue tab reaches pi within POLL_MS: it starts a turn in
 *     an idle session and steers a running one (hooks can only hand it over when a turn ends);
 *   - model, context use, cost and output tokens come from pi itself, not from a transcript;
 *   - the row says "Needs you" while pi waits on a dialog, "Stopped" after Escape, "Failed" with
 *     the provider's error.
 *
 * Rules: nothing here may slow pi down or break it. Every daemon call is fire-and-forget on a
 * queue, every handler swallows its errors, and no handler is registered on an event whose
 * failure blocks a tool (`tool_call`).
 *
 * Dependencies: Node built-ins only. The row logic mirrors bridge/cli.py (cmd_hook) and
 * bridge/hooks_cursor.py; tests/test_hooks_pi.py runs this file against a fake daemon.
 */

import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { connect } from "node:net";
import { homedir } from "node:os";
import { basename, dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const AGENT = "pi";
const HOME = process.env.FZ_HOME || join(homedir(), ".config", "flipper-agent-bridge");
const SOCKET = join(HOME, "bridge.sock");
const POLL_MS = Math.max(20, Number(process.env.FZ_PI_POLL_MS) || 2000); // how often the Queue tab's outbox is checked
const CALL_MS = Number(process.env.FZ_PI_CALL_MS) || 5000; // a call not answered this long after it was made is dropped
const SHORT_MS = Math.min(3000, CALL_MS); // the calls pi waits for at the end of a turn and on quit
const BODY_MAX = 600; // characters of a body (BODY_LEN on the device)
const DETAIL_MAX = 80; // characters of one tool call on the feed
const DONE_FALLBACK = "Turn finished. Waiting for you.";

// ---- text for a 128x64 screen (the same rules as bridge/cli.py) ---------------------------------

export function oneLine(v: unknown, limit = 200): string {
	if (v === null || v === undefined) return "";
	const s = typeof v === "string" ? v : typeof v === "object" ? JSON.stringify(v) : String(v);
	return s.split(/\s+/).filter(Boolean).join(" ").slice(0, limit);
}

/** An agent reply made readable: code blocks dropped, markdown marks removed, line breaks kept. */
export function tidyReply(text: unknown, limit = BODY_MAX): string {
	if (typeof text !== "string") return "";
	const plain = text
		.replace(/```[\s\S]*?```/g, " ")
		.replace(/^[ \t]*(?:#{1,6}|>+)[ \t]*/gm, "")
		.replace(/[`*]+|__+/g, "")
		.replace(/\|/g, " ");
	return plain
		.split("\n")
		.map((line) => line.split(/\s+/).filter(Boolean).join(" "))
		.filter(Boolean)
		.join("\n")
		.slice(0, limit);
}

/** The tool's name as pi gives it; an MCP tool (`mcp__server__name`) is shown as its own name. */
export function toolLabel(tool: unknown): string {
	let name = oneLine(tool, 200);
	if (name.startsWith("mcp__")) {
		const parts = name.split("__").filter(Boolean);
		if (parts.length > 1) name = parts[parts.length - 1];
	}
	return name.slice(0, 40);
}

/** One line on what a tool call is about: its description, else its main argument. */
export function toolDetail(args: unknown): string {
	const a = (args && typeof args === "object" ? args : {}) as Record<string, unknown>;
	const cut = (v: unknown) => oneLine(v, DETAIL_MAX);
	const path = String(a.file_path || a.path || "");
	const command = oneLine(a.command, 2000).replace(/^cd\s+(?:"[^"]*"|'[^']*'|\S+)\s*(?:&&|;)\s*/, "");
	return (
		cut(a.description) ||
		cut(command) ||
		cut(path.includes("/") ? path.slice(path.lastIndexOf("/") + 1) : path) ||
		cut(a.pattern) ||
		cut(a.url || a.query || a.prompt || a.code)
	);
}

export function fmtTokens(n: number): string {
	if (n < 1000) return String(Math.round(n));
	if (n < 1_000_000) return `${Math.round(n / 1000)}k`;
	return `${(n / 1_000_000).toFixed(1)}M`;
}

/** Model name for the Stats tab, <= 12 chars: 'openrouter/~x-ai/grok-latest' -> 'grok-latest'. */
export function modelLabel(id: unknown): string {
	const s = oneLine(id, 200);
	return s.slice(s.lastIndexOf("/") + 1).replace(/^~/, "").slice(0, 12);
}

function textOf(content: unknown): string {
	if (typeof content === "string") return content;
	if (!Array.isArray(content)) return "";
	return content
		.filter((c) => c && c.type === "text" && typeof c.text === "string")
		.map((c) => c.text)
		.join("\n");
}

// ---- the daemon socket ---------------------------------------------------------------------------

/** One request, one JSON line back. Rejects on any trouble; callers decide what that means. */
function request(op: string, params: Record<string, unknown>, timeoutMs = CALL_MS): Promise<any> {
	return new Promise((resolve, reject) => {
		const sock = connect(SOCKET);
		let buf = "";
		let settled = false;
		const finish = (err: Error | null, value?: unknown) => {
			if (settled) return;
			settled = true;
			clearTimeout(timer);
			sock.destroy();
			if (err) reject(err);
			else resolve(value);
		};
		const timer = setTimeout(() => finish(new Error("bridge daemon did not answer")), timeoutMs);
		sock.on("connect", () => sock.write(`${JSON.stringify({ op, ...params })}\n`));
		sock.on("data", (chunk) => {
			buf += chunk.toString("utf8");
			const end = buf.indexOf("\n");
			if (end < 0) return;
			try {
				const resp = JSON.parse(buf.slice(0, end));
				if (resp && resp.ok) finish(null, resp.result);
				else finish(new Error(String((resp && resp.error) || "daemon error")));
			} catch {
				finish(new Error("bridge daemon sent a corrupt reply"));
			}
		});
		sock.on("error", (e) => finish(e));
		sock.on("close", () => finish(new Error("daemon closed the connection")));
	});
}

/** Start the daemon when nothing listens (a machine without the login service). Once per process. */
let spawned = false;
function spawnDaemon(): void {
	if (spawned) return;
	spawned = true;
	try {
		// bridge/pi/ -> the repo; pi's loader gives __dirname, plain Node (the tests) import.meta
		const here = typeof __dirname === "string" ? __dirname : dirname(fileURLToPath(import.meta.url));
		const repo = dirname(dirname(here));
		const python = join(repo, ".venv", "bin", "python3");
		if (!existsSync(python)) return;
		const child = spawn(python, ["-m", "bridge.cli", "daemon", "start"], {
			cwd: repo,
			env: { ...process.env, PYTHONPATH: repo },
			detached: true,
			stdio: "ignore",
		});
		child.on("error", () => {});
		child.unref();
	} catch {
		// no daemon: the row stays away, pi works as before
	}
}

// ---- the extension -------------------------------------------------------------------------------

export default function flipperBridge(pi: any) {
	let ctx: any; // the newest context pi handed us; replaced on every event
	let common: Record<string, unknown> = {}; // sid, agent, project, cwd: on every call
	let queue: Promise<unknown> = Promise.resolve(); // daemon calls go out in the order they were made
	let poll: ReturnType<typeof setInterval> | undefined;
	let popping = false;
	let turns = 0; // prompts in this session (Stats tab)
	let cost = 0; // USD spent in this session, summed from the assistant messages' usage
	let runOut = 0; // output tokens since the last prompt
	let lastText = ""; // the last assistant text of the run: the Done body
	let lastError = ""; // the provider's error when the run ended on one
	let fromFlipper = ""; // a Queue-tab message just handed to pi: its "New task" was already shown
	let live = false; // the daemon answered at least once: show it in pi's footer

	const send = (op: string, params: Record<string, unknown>, timeoutMs = CALL_MS): Promise<any> => {
		// the row key as it is now (a call queued before a session switch stays with its session), and
		// a limit counted from now, not from when the call's turn in the queue comes: behind a slow
		// daemon the queue drains within timeoutMs of the last call, and an awaited call
		// (session_start, agent_settled, session_shutdown) never holds pi longer than its own limit
		const body = { ...params, ...common };
		const deadline = Date.now() + timeoutMs;
		const run = () => {
			const left = deadline - Date.now();
			return left > 0 ? request(op, body, left) : Promise.reject(new Error("bridge daemon too slow: dropped"));
		};
		const result = queue.then(run, run);
		queue = result.catch(() => undefined);
		return result;
	};

	/** Fire-and-forget: the row follows pi, pi never waits for the row. */
	const post = (op: string, params: Record<string, unknown>): void => {
		send(op, params).then(
			() => footer(true),
			() => footer(false),
		);
	};

	const footer = (up: boolean): void => {
		if (up === live) return;
		live = up;
		try {
			if (ctx?.hasUI) ctx.ui.setStatus("flipper", up ? "flipper" : undefined);
		} catch {
			// a stale context after a session switch: the next event brings a fresh one
		}
	};

	const stats = (): Record<string, unknown> => {
		const keys: Record<string, unknown> = {};
		try {
			const usage = ctx?.getContextUsage?.();
			if (usage && typeof usage.percent === "number") {
				keys.ctx_pct = Math.max(0, Math.min(100, Math.round(usage.percent)));
			}
			if (usage && typeof usage.tokens === "number" && usage.tokens > 0) {
				// used / limit, e.g. "11k/200k": the Stats tab's Context tokens row
				const limit = Number(usage.contextWindow) > 0 ? `/${fmtTokens(Number(usage.contextWindow))}` : "";
				keys.meta = fmtTokens(usage.tokens) + limit;
			}
			const model = modelLabel(ctx?.model?.id);
			if (model) keys.model = model;
			if (cost > 0) keys.cost = `$${cost.toFixed(2)}`;
			if (runOut > 0) keys.tok = fmtTokens(runOut);
			if (turns > 0) keys.turns = turns;
		} catch {
			// stats are a bonus
		}
		return keys;
	};

	const quiet = (title: string, body = "", extra: Record<string, unknown> = {}): void =>
		post("notify", { title, body, state: "running", quiet: true, fire: true, ev: "tool", ...stats(), ...extra });

	/** A message the owner picked on the Flipper becomes pi's next instruction, now. */
	const deliver = async (): Promise<boolean> => {
		if (popping || !common.sid) return false;
		popping = true;
		try {
			const r = await send("outbox_pop", {}, SHORT_MS);
			const text = r && typeof r.text === "string" ? r.text.trim() : "";
			if (!text) return false;
			fromFlipper = text;
			const idle = ctx.isIdle();
			quiet("Message", text, { activity: true, ev: "task" }); // the daemon puts "> " before a Feed entry
			if (idle) pi.sendUserMessage(text);
			else pi.sendUserMessage(text, { deliverAs: "steer" });
			return true;
		} catch {
			return false; // no daemon, or pi refused the message: nothing to do
		} finally {
			popping = false;
		}
	};

	const on = (event: string, handler: (event: any) => unknown): void => {
		pi.on(event, async (e: any, c: any) => {
			ctx = c || ctx;
			try {
				await handler(e);
			} catch {
				// the bridge must never break pi
			}
		});
	};

	on("session_start", async (e) => {
		const cwd = String(ctx.cwd || process.cwd());
		const project = basename(cwd.replace(/\/+$/, "")) || "home";
		const id = String(ctx.sessionManager?.getSessionId?.() || "").trim();
		common = { sid: `${AGENT}:${(id || project).slice(0, id ? 8 : 24)}`, agent: AGENT, project, cwd };
		turns = 0;
		cost = 0;
		for (const entry of ctx.sessionManager?.getBranch?.() || []) {
			const m = entry && entry.type === "message" ? entry.message : undefined;
			if (m?.role === "user") turns += 1;
			if (m?.role === "assistant") cost += Number(m.usage?.cost?.total) || 0;
		}
		const open = { title: "Session open", body: "Waiting for a task", state: "idle", quiet: true, fire: true, ev: "session" };
		if (e.reason !== "reload") {
			try {
				await send("notify", { ...open, ...stats() });
				footer(true);
			} catch (err: any) {
				if (err?.code === "ENOENT" || err?.code === "ECONNREFUSED") {
					spawnDaemon();
					setTimeout(() => post("notify", { ...open, ...stats() }), 4000).unref();
				}
			}
		}
		if (poll) clearInterval(poll);
		poll = setInterval(() => void deliver(), POLL_MS);
		poll.unref(); // never keeps `pi -p` alive
	});

	on("before_agent_start", (e) => {
		if (e.messageType !== "user") return;
		turns += 1;
		runOut = 0;
		lastText = "";
		lastError = "";
		const prompt = oneLine(e.prompt, 120);
		if (fromFlipper && prompt.startsWith(oneLine(fromFlipper, 120))) {
			fromFlipper = "";
			return; // deliver() already put "Message" on the row
		}
		post("notify", { title: "New task", body: prompt, state: "running", quiet: true, fire: true, ev: "task", ...stats() });
	});

	on("tool_execution_start", (e) => {
		quiet(toolLabel(e.toolName), toolDetail(e.args), { activity: true });
	});

	on("tool_execution_end", (e) => {
		if (!e.isError) return;
		const tool = toolLabel(e.toolName);
		const error = oneLine(textOf(e.result?.content), DETAIL_MAX);
		quiet(tool, (error ? `x ${tool}: ${error}` : `x ${tool}`).slice(0, DETAIL_MAX), { activity: true });
	});

	on("message_end", (e) => {
		const m = e.message;
		if (m?.role !== "assistant") return;
		cost += Number(m.usage?.cost?.total) || 0;
		runOut += Number(m.usage?.output) || 0;
		const text = textOf(m.content).trim();
		if (text) lastText = text;
		lastError = m.stopReason === "error" ? oneLine(m.errorMessage, BODY_MAX) || "Ended with an error." : "";
	});

	on("ui_prompt_start", (e) => {
		// pi waits on a dialog (an extension's question, a permission gate): the Needs you event
		post("notify", { title: "Needs you", body: oneLine(e.title, BODY_MAX) || "Check the terminal", state: "idle", fire: true });
	});

	on("ui_prompt_end", () => {
		if (!ctx.isIdle()) quiet("Working");
	});

	on("session_before_compact", () => {
		quiet("Compacting", "Summarising the conversation");
	});

	on("session_compact", () => {
		post("stats", { fire: true, ...stats() });
	});

	on("model_select", () => {
		post("stats", { fire: true, ...stats() });
	});

	on("agent_settled", async (e) => {
		if (!e.aborted && !lastError && (await deliver())) return; // the owner's next instruction runs instead
		let title = "Done";
		let state = "done";
		let body = tidyReply(lastText) || DONE_FALLBACK;
		if (lastError) [title, state, body] = ["Failed", "failed", lastError];
		else if (e.aborted) [title, body] = ["Stopped", "Aborted. Waiting for you."];
		post("notify", { title, body, state, fire: true, ...stats() });
	});

	on("session_shutdown", async (e) => {
		if (poll) clearInterval(poll);
		poll = undefined;
		if (e.reason === "reload") return; // the same session comes straight back
		try {
			await send("remove", {}, SHORT_MS); // quit, or a switch to another session: this row goes
		} catch {
			// a row that stays is cleaned up by the daemon's session expiry
		}
	});
}
