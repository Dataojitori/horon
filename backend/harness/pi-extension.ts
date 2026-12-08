// Horon Harness extension for pi (earendil-works/pi coding agent).
//
// pi has no command hooks; it loads TypeScript extensions. This extension turns pi's extension events
// into the same lifecycle events the opencode plugin sends and hands each one, as JSON on stdin, to
// `python run_gateway.py <Event> --adapter pi`. All Horon logic stays in Python
// (backend/harness/adapters/opencode.py documents the payloads and replies).
//
// Install (global, every pi session): add this file's absolute path to "extensions" in
// ~/.pi/agent/settings.json, then restart pi or run /reload.
//
// Where notices go. pi sends every extension message (custom role) to the model as a user message, so
// notices only go where they cannot pass for something the user typed:
//   tool_call                 -> PreToolUse        (deny = block; the reason comes back as the tool's error)
//   tool_result               -> PostToolUse       (banner appended to the tool result)
//   input + before_agent_start -> UserPromptSubmit (banner as a separate "horon" message right after
//                                                   the user's prompt, before the model answers)
//   input while streaming + context
//                             -> UserPromptSubmit  (sent when pi puts the queued steer / follow-up message
//                                                   into the context; banner inserted right behind it in
//                                                   every request and kept as a "horon-banner" entry)
//   agent_before_settle       -> Stop              (block = a "horon" message plus one continuation;
//                                                   the continuation's own Stop does not block again)
//   agent_settled (aborted)   -> Interrupt
//   session_compact           -> next user prompt or tool call carries reset; a compaction in the middle
//                                of a run sends SessionStart(source="compact") and queues its banner
// Every banner starts with 【Horon Harness】.
//
// Tool names and args reach Horon as pi has them (bash, powershell, read, edit, write; paths in "path").
// pi already names MCP tools mcp__<server>__<tool>.
// HORON_PI_SESSION_ID is set in pi's own environment, so frontend/cli.py run from pi's shell tools
// knows which session it belongs to.
//
// Turn it off for one process: HORON_HOOKS=off (e.g. when asking a model for a clean cold read).

import { spawn } from "node:child_process";
import path from "node:path";
import { fileURLToPath } from "node:url";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";
import { Text } from "@earendil-works/pi-tui";

const HORON_ROOT = process.env.HORON_ROOT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..");
const GATEWAY = path.join(HORON_ROOT, "run_gateway.py");
const PYTHON = process.env.HORON_PYTHON || "python";
const DISABLED = /^(0|off|false|no)$/i.test(process.env.HORON_HOOKS ?? "");
const GATEWAY_TIMEOUT_MS = 45_000; // Jev alone may take 20 s
const MESSAGE_TYPE = "horon";
const BANNER_ENTRY = "horon-banner"; // banner of a message sent while the model was working

type GatewayReply = { context?: string; decision?: string; reason?: string } | null;
type Warn = (message: string) => void;

function callGateway(event: string, payload: Record<string, unknown>, warn: Warn): Promise<GatewayReply> {
	return new Promise((resolve) => {
		let out = "";
		let err = "";
		let done = false;
		const finish = (value: GatewayReply) => {
			if (done) return;
			done = true;
			clearTimeout(timer);
			resolve(value);
		};
		let child: ReturnType<typeof spawn>;
		try {
			child = spawn(PYTHON, [GATEWAY, event, "--adapter", "pi"], {
				cwd: HORON_ROOT,
				env: { ...process.env, PYTHONUTF8: "1", PYTHONIOENCODING: "utf-8" },
				windowsHide: true,
			});
		} catch (e) {
			warn(`spawn failed for ${event}: ${e}`);
			resolve(null);
			return;
		}
		const timer = setTimeout(() => {
			warn(`${event} timed out after ${GATEWAY_TIMEOUT_MS} ms`);
			child.kill();
			finish(null);
		}, GATEWAY_TIMEOUT_MS);
		child.stdout!.setEncoding("utf8");
		child.stderr!.setEncoding("utf8");
		child.stdout!.on("data", (d: string) => (out += d));
		child.stderr!.on("data", (d: string) => (err += d));
		child.on("error", (e) => {
			warn(`${event} process error: ${e}`);
			finish(null);
		});
		child.on("close", (code) => {
			if (code !== 0) warn(`${event} exited ${code}: ${err.trim().slice(-1000)}`);
			const text = out.trim();
			if (!text) return finish(null);
			try {
				finish(JSON.parse(text));
			} catch {
				warn(`${event} returned non-JSON: ${text.slice(0, 500)}`);
				finish(null);
			}
		});
		child.stdin!.on("error", () => {});
		child.stdin!.end(JSON.stringify(payload));
	});
}

function textOf(content: unknown): string {
	if (typeof content === "string") return content;
	if (!Array.isArray(content)) return "";
	return content
		.filter((c: any) => c?.type === "text" && typeof c.text === "string")
		.map((c: any) => c.text)
		.join("\n");
}

// pi expands a typed message after the `input` handlers run. It delivers the same text, the text with
// image hints appended, or for /skill:name the skill's <skill> block (args after it). Prompt templates
// expand to anything; those are paired by queue order instead.
function deliveredAs(typed: string, text: string): boolean {
	if (text === typed || text.startsWith(`${typed}\n\n`)) return true;
	if (!typed.startsWith("/skill:")) return false;
	// Split the way pi does, so two messages for the same skill are told apart by their args.
	const space = typed.indexOf(" ");
	const name = space === -1 ? typed.slice(7) : typed.slice(7, space);
	const args = space === -1 ? "" : typed.slice(space + 1).trim();
	return text.startsWith(`<skill name="${name}" `) && text.endsWith(args ? `</skill>\n\n${args}` : "</skill>");
}

// A message sent while the model was working, waiting in pi's steer / follow-up queue.
type Queued = { text: string; steer: boolean; user: boolean };

export default function horonHarness(pi: ExtensionAPI) {
	if (DISABLED) return;

	let lastCtx: ExtensionContext | undefined;
	const warn: Warn = (message) => {
		const text = `Horon harness: ${message}`;
		if (lastCtx?.hasUI) lastCtx.ui.notify(text, "warning");
		else console.error(text);
	};

	// State of the current session (pi runs one session per process; it is reset when the session changes).
	let sessionId = "";
	let turn = 0; // bumped by every message the user sends: a new user turn
	let pendingPrompt: string | null = null; // raw text of an idle prompt, sensed in before_agent_start
	let queued: Queued[] = []; // messages sent while the model was working, as typed, not yet in the context
	let seen = new Set<number>(); // timestamps of user messages already in the session or already sensed
	let runStarting = false; // before_agent_start sensed a prompt; the run's first new user message is it
	let banners = new Map<number, string>(); // timestamp of a queued user message -> its banner
	let assistantText: string[] = []; // what the model said since the last user message
	let continuing = false; // the run is in our Stop continuation; its Stop must not block again
	let compacted = false; // context was compacted; the next gateway call resets Horon's session state
	let looping = false; // pi's model loop is running: it requests the model again without a new prompt
	let queue: Promise<unknown> = Promise.resolve();

	// Gateway calls run one at a time, in arrival order, so a new turn's UserPromptSubmit cannot interleave
	// with the previous turn's Stop in the database.
	const inOrder = <T>(fn: () => Promise<T>): Promise<T> => {
		const run = queue.then(fn);
		queue = run.catch(() => {});
		return run;
	};
	// The session ID is taken when the call is queued: after /new or /resume, calls still waiting belong to
	// the old session.
	const gateway = (event: string, payload: Record<string, unknown>) => {
		const body = { session_id: sessionId, ...payload };
		return inOrder(() => callGateway(event, body, warn));
	};
	const takeReset = () => {
		if (!compacted) return {};
		compacted = false;
		return { reset: true };
	};
	const bind = (ctx: ExtensionContext) => {
		lastCtx = ctx;
		const id = ctx.sessionManager.getSessionId();
		if (id === sessionId) return;
		sessionId = id;
		process.env.HORON_PI_SESSION_ID = id;
		turn = 0;
		pendingPrompt = null;
		queued = [];
		seen = new Set();
		runStarting = false;
		banners = new Map();
		for (const entry of ctx.sessionManager.getEntries() as any[]) {
			if (entry.type === "message" && entry.message?.role === "user") seen.add(entry.message.timestamp);
			if (entry.type === "custom" && entry.customType === BANNER_ENTRY && entry.data) {
				banners.set(entry.data.timestamp, entry.data.context);
			}
		}
		assistantText = [];
		continuing = false;
		compacted = false;
	};

	pi.on("session_start", async (_event, ctx) => {
		bind(ctx);
	});

	pi.on("input", async (event, ctx) => {
		bind(ctx);
		const steer = event.streamingBehavior !== "followUp";
		if (event.source === "extension") {
			// Not typed by the user. A queued one still takes its place in the queue, so it is not paired
			// with a message the user typed.
			if (event.streamingBehavior || pendingPrompt !== null) queued.push({ text: event.text, steer, user: false });
			return { action: "continue" };
		}
		turn += 1;
		continuing = false;
		// A message sent while the previous prompt is still starting (before_agent_start waits for the gateway)
		// arrives with no streamingBehavior, but pi delivers it like a steer; queue it instead of overwriting.
		if (!event.streamingBehavior && pendingPrompt === null) {
			assistantText = [];
			// Idle: the prompt is not in the session yet. before_agent_start runs after it is, and puts the
			// banner right behind it.
			pendingPrompt = event.text;
			return { action: "continue" };
		}
		// Streaming: the message waits in pi's steer / follow-up queue and no new run starts. Tool calls the
		// model already made were decided without it, so Horon starts the new turn only when pi puts the
		// message into the context (the `context` handler below). What the model said before the message stays in
		// assistantText, so this run's Stop still senses it.
		queued.push({ text: event.text, steer, user: true });
		return { action: "continue" };
	});

	// The queued message pi just delivered as `text`: matched by content, else the first one pi would
	// deliver (steers before earlier follow-ups).
	const takeQueued = (text: string): Queued | undefined => {
		// The exact text first: a short message is a prefix of a longer one that starts with it.
		let k = queued.findIndex((q) => q.text === text);
		if (k < 0) k = queued.findIndex((q) => deliveredAs(q.text, text));
		if (k < 0) k = queued.findIndex((q) => q.steer);
		if (k < 0) k = 0;
		return queued.splice(k, 1)[0];
	};

	// pi puts queued steer / follow-up messages into the context and requests the model without waiting for
	// message_start handlers, but it awaits `context` before every request. So a queued message is sensed here,
	// the first time it shows up, and its banner is inserted right behind it in this and every later request
	// (the same place each time, so the prompt cache holds). The banners are stored as session entries.
	pi.registerEntryRenderer(BANNER_ENTRY, (entry, _options, theme) => {
		const data = entry.data as { context?: string } | undefined;
		return new Text(theme.fg("dim", data?.context ?? ""), 1, 0);
	});

	pi.on("context", async (event, ctx) => {
		bind(ctx);
		const messages = event.messages as any[];
		// Messages pi delivered for this request sit at the end, after the last assistant or tool message.
		let start = messages.length;
		while (start > 0 && messages[start - 1].role !== "assistant" && messages[start - 1].role !== "toolResult") start--;
		for (const m of messages.slice(start)) {
			// A new message is told by its timestamp, not its text: pi delivers /skill: and template messages
			// expanded. Horon still senses what the user typed, not the expanded skill document.
			if (m.role !== "user" || seen.has(m.timestamp)) continue;
			seen.add(m.timestamp);
			if (runStarting) {
				// The prompt that started this run comes before any steer; before_agent_start sensed it.
				runStarting = false;
				continue;
			}
			const q = takeQueued(textOf(m.content));
			if (!q?.user) continue;
			const res = await gateway("UserPromptSubmit", { prompt: q.text, ...takeReset() });
			if (res?.context) {
				banners.set(m.timestamp, res.context);
				pi.appendEntry(BANNER_ENTRY, { timestamp: m.timestamp, context: res.context });
			}
		}
		if (banners.size === 0) return;
		const out: any[] = [];
		for (const m of messages) {
			out.push(m);
			const banner = m.role === "user" ? banners.get(m.timestamp) : undefined;
			if (banner) {
				out.push({ role: "custom", customType: MESSAGE_TYPE, content: banner, display: true, timestamp: m.timestamp });
			}
		}
		if (out.length !== messages.length) return { messages: out };
	});

	pi.on("before_agent_start", async (event, ctx) => {
		bind(ctx);
		runStarting = event.messageType === "user";
		if (event.messageType !== "user") return;
		// A prompt from pi.sendUserMessage() skipped `input` sensing; it still starts a new turn.
		let prompt = pendingPrompt ?? "";
		pendingPrompt = null;
		// A prompt that failed before its run started (no API key, no model) left its text here, and the
		// prompt typed after it went to the queue. Take the one this run starts with.
		if (prompt && prompt !== event.prompt) {
			let k = queued.findIndex((q) => q.user && q.text === event.prompt);
			if (k < 0 && !deliveredAs(prompt, event.prompt)) {
				k = queued.findIndex((q) => q.user && deliveredAs(q.text, event.prompt));
			}
			if (k >= 0) prompt = queued.splice(k, 1)[0].text;
		}
		const res = await gateway("UserPromptSubmit", { prompt, ...takeReset() });
		if (res?.context) {
			return { message: { customType: MESSAGE_TYPE, content: res.context, display: true } };
		}
	});

	pi.on("tool_call", async (event, ctx) => {
		bind(ctx);
		const res = await gateway("PreToolUse", {
			tool_name: event.toolName,
			tool_input: event.input ?? {},
			...takeReset(),
		});
		if (res?.decision === "deny") {
			return { block: true, reason: res.reason || "Blocked by Horon guard policy." };
		}
	});

	pi.on("tool_result", async (event, ctx) => {
		bind(ctx);
		const res = await gateway("PostToolUse", { tool_name: event.toolName, tool_output: textOf(event.content) });
		if (!res?.context) return;
		if (event.parentToolCallId) {
			// A call made by another tool (codemode): its result is not in the transcript, so the model would
			// never see the banner. Hand the notices back; the parent call's result delivers them.
			await gateway("Requeue", { context: res.context });
			return;
		}
		return {
			content: [...event.content, { type: "text", text: res.context }],
			structuredContent: event.structuredContent,
		};
	});

	pi.on("message_end", async (event) => {
		const message: any = event.message;
		if (message?.role !== "assistant") return;
		const text = textOf(message.content).trim();
		if (text) assistantText.push(text);
	});

	pi.on("agent_before_settle", async (event, ctx) => {
		bind(ctx);
		if (event.outcome === "aborted") return; // agent_settled sends Interrupt
		const myTurn = turn;
		const wasContinuing = continuing;
		continuing = false;
		const last = assistantText.join("\n");
		assistantText = [];
		const sid = sessionId;
		const reason = await inOrder(async () => {
			// A user message sent while this Stop waited in the queue has its UserPromptSubmit queued behind
			// us. With stop_hook_active the gateway senses the old reply, ends the old turn and leaves the
			// notices queued for that UserPromptSubmit. pi does not continue after an error response either.
			const stale = turn !== myTurn;
			const res = await callGateway(
				"Stop",
				{
					session_id: sid,
					last_assistant_message: last,
					stop_hook_active: wasContinuing || event.outcome !== "completed" || stale,
				},
				warn,
			);
			if (res?.decision !== "block" || !res.reason) return null;
			if (turn !== myTurn) {
				// The user moved on while the gateway was deciding: do not continue the old turn. Still inside
				// the queue, so the notices are back before the new turn's UserPromptSubmit drains them.
				await callGateway("Requeue", { session_id: sid, context: res.reason }, warn);
				return null;
			}
			if (compacted) {
				// pi compacted after the model stopped and left the reset for the next prompt, but this block
				// continues the model on the compacted context now: reset here and send the notice with it.
				compacted = false;
				const start = await callGateway("SessionStart", { session_id: sid, source: "compact" }, warn);
				if (start?.context) return `${res.reason}\n${start.context}`;
			}
			return res.reason;
		});
		if (!reason) return;
		continuing = true;
		return {
			entries: [
				...event.entries,
				{ type: "custom_message", customType: MESSAGE_TYPE, content: reason, display: true },
			],
			continue: true,
		};
	});

	pi.on("agent_settled", async (event, ctx) => {
		bind(ctx);
		queued = []; // a message the run never took in is not part of it
		runStarting = false;
		if (!event.aborted) return;
		continuing = false;
		assistantText = [];
		await gateway("Interrupt", {});
	});

	pi.on("agent_start", async () => {
		looping = true;
	});
	pi.on("agent_end", async () => {
		looping = false;
	});

	pi.on("session_compact", async (event, ctx) => {
		bind(ctx);
		compacted = true;
		// Outside the model loop (a manual /compact, or a compaction after the model stopped or before a new
		// prompt) the next prompt or tool call carries the reset. A message queued now would make pi run the
		// model again on its own. (ctx.isIdle() is false during any compaction, so it cannot tell these apart.)
		if (!looping && !event.willRetry) return;
		// Compacted in the middle of a run: the model continues without a new prompt from the user.
		compacted = false;
		const res = await gateway("SessionStart", { source: "compact" });
		if (res?.context) {
			pi.sendMessage({ customType: MESSAGE_TYPE, content: res.context, display: true }, { deliverAs: "steer" });
		}
	});
}
