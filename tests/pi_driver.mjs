// Drives bridge/pi/flipper-bridge.ts with a fake pi: `node pi_driver.mjs <extension.ts> [slow]`.
// Fires one session's worth of events (a turn with two tool calls, one failing; a dialog; a
// message from the Flipper while idle; an aborted run; a failed run; quit) and exits. The daemon
// is whatever listens on $FZ_HOME/bridge.sock; tests/test_hooks_pi.py records what it gets.
import { pathToFileURL } from "node:url";

const ext = await import(pathToFileURL(process.argv[2]).href);
const handlers = {};
const sent = [];
let idle = true;
const pi = {
	on: (event, handler) => {
		handlers[event] = handler;
	},
	sendUserMessage: (text, options) => sent.push({ text, options: options ?? null }),
};
const ctx = {
	cwd: "/work/space/my-proj",
	hasUI: false,
	model: { id: "openrouter/~x-ai/grok-latest" },
	isIdle: () => idle,
	getContextUsage: () => ({ tokens: 11200, contextWindow: 200000, percent: 5.6 }),
	sessionManager: {
		getSessionId: () => "0123456789abcdef",
		getBranch: () => [
			{ type: "message", message: { role: "user" } },
			{ type: "message", message: { role: "assistant", usage: { cost: { total: 0.5 } } } },
		],
	},
};
const fire = (event, payload = {}) => handlers[event]?.({ type: event, ...payload }, ctx);
const assistant = (text, extra = {}) => ({
	message: {
		role: "assistant",
		content: [{ type: "text", text }],
		usage: { output: 1500, cost: { total: 0.25 } },
		stopReason: "stop",
		...extra,
	},
});
const pause = (ms) => new Promise((r) => setTimeout(r, ms));

ext.default(pi);
await fire("session_start", { reason: "startup" });

if (process.argv[3] === "slow") {
	// a daemon that takes the calls and never answers: pi must not wait for the backlog of tool calls
	idle = false;
	for (let i = 0; i < 20; i++) await fire("tool_execution_start", { toolName: "bash", args: { command: `step ${i}` } });
	idle = true;
	let t = Date.now();
	await fire("agent_settled", { aborted: false });
	const settled = Date.now() - t;
	t = Date.now();
	await fire("session_shutdown", { reason: "quit" });
	console.log(JSON.stringify({ settled, shutdown: Date.now() - t }));
	process.exit(0);
}

idle = false;
await fire("before_agent_start", { messageType: "user", prompt: "fix the\nbug" });
await fire("tool_execution_start", { toolName: "bash", args: { command: "cd /work && make test" } });
await fire("tool_execution_end", { toolName: "bash", isError: false, result: {} });
await fire("tool_execution_start", { toolName: "mcp__flipper__flipper_ask", args: { path: "/a/b/notes.md" } });
await fire("tool_execution_end", {
	toolName: "mcp__flipper__flipper_ask",
	isError: true,
	result: { content: [{ type: "text", text: "no\nanswer" }] },
});
await fire("ui_prompt_start", { kind: "confirm", title: "Allow rm -rf?" });
await fire("ui_prompt_end");
await fire("message_end", assistant("## Fixed\n\n```sh\nmake\n```\nAll **green** now."));
idle = true;
await fire("agent_settled", { aborted: false }); // nothing queued yet: Done

// the poll finds the Flipper's message: wait for it, not for a fixed time (a slow CI machine)
for (let i = 0; i < 1000 && sent.length === 0; i++) await pause(10);
await fire("before_agent_start", { messageType: "user", prompt: sent[0]?.text ?? "" });
await fire("message_end", assistant("partial"));
await fire("agent_settled", { aborted: true }); // Escape: Stopped

await fire("before_agent_start", { messageType: "user", prompt: "again" });
await fire("message_end", assistant("", { stopReason: "error", errorMessage: "429 rate limited" }));
await fire("agent_settled", { aborted: false }); // Failed

await fire("session_shutdown", { reason: "quit" });
console.log(JSON.stringify(sent));
