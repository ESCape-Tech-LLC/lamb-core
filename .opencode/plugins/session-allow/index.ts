// .opencode/plugins/session-allow/index.ts
//
// Restores V1 behavior for the target agents listed below:
// - "allow once" opens the tool for the remainder of the session;
// - works around the fact that in V2 pressing "allow always" rewrites the
//   rule for ALL agents at the project level.
//
// OpenCode V2 plugin shape: default export { id, setup(ctx) } via Plugin.define.
// Permission replies are observed through ctx.event.subscribe — V2 has no
// event.hook. PermissionEvaluation carries no request id, so requests are
// correlated through the permission.asked event (which carries Permission.ID).

// @ts-ignore
import { Plugin } from "@opencode/plugin";

// Names of the target agents from your opencode.jsonc
const TARGET_AGENTS = new Set(["architect", "agents-maintainer"]);
const ALLOWED_ACTIONS = new Set(["websearch", "webfetch"]);

export default Plugin.define({
  id: "session-allow-web",
  async setup(ctx: any) {
    // "sessionID:agent:action" -> auto-allowed for the remainder of THIS session.
    const sessionApproved = new Set<string>();
    // "sessionID:action" -> agent currently waiting at a permission prompt.
    const awaitingAgent = new Map<string, string>();
    // Permission request id -> "sessionID:agent:action".
    const requestIndex = new Map<string, string>();

    await ctx.permission.hook("evaluate", async (event: any) => {
      if (event.effect === "deny") return;

      const agent = event.agent;
      if (!agent || !TARGET_AGENTS.has(agent)) return;
      if (!ALLOWED_ACTIONS.has(event.action)) return;

      const signature = `${event.sessionID}:${agent}:${event.action}`;

      if (sessionApproved.has(signature)) {
        event.effect = "allow";
        return;
      }

      // Note the pending prompt so permission.asked can index its request id
      // under the signature above.
      if (event.effect === "ask") {
        awaitingAgent.set(`${event.sessionID}:${event.action}`, agent);
      }
    });

    const controller = new AbortController();
    void (async () => {
      try {
        for await (const event of ctx.event.subscribe({
          types: ["permission.asked", "permission.replied"],
          signal: controller.signal,
        })) {
          if (event.type === "permission.asked") {
            const { sessionID, action, id: requestID } = event.data;
            const key = `${sessionID}:${action}`;
            const agent = awaitingAgent.get(key);
            if (!agent) continue; // Not for a target agent.
            awaitingAgent.delete(key);
            requestIndex.set(requestID, `${sessionID}:${agent}:${action}`);
            continue;
          }

          // permission.replied: data = { sessionID, requestID, reply }
          const { requestID, reply } = event.data;
          const signature = requestIndex.get(requestID);
          if (!signature) continue;
          requestIndex.delete(requestID);

          // "once" unlocks the session as intended; "always" would rewrite the
          // project-wide rule for every agent, so we also treat it as a
          // session-scoped approval instead of relying on that rewrite.
          if (reply === "once" || reply === "always") {
            sessionApproved.add(signature);
          }
        }
      } catch (error) {
        // The stream is aborted during plugin cleanup — normal termination.
        if (!controller.signal.aborted) {
          console.error("session-allow-web: event stream error", error);
        }
      }
    })();

    // Lifecycle contract: stop the event stream when the plugin unloads.
    return () => controller.abort();
  },
});