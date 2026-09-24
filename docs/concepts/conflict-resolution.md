# Commands and conflict resolution

The platform exists so that several applications can act on the same network. That is also its central hazard: applications reason independently, and two of them can conclude opposite things about the same access point within the same second. One decides a lightly used radio should power down, another decides it should stay up to absorb an expected load. Both are correct in their own terms, and an access point that receives both in quick succession behaves worse than one that received neither.

Command dispatch is therefore not a pass through. Every command is checked before it is queued.

## What happens when a command is sent

An application sends a command naming an agent and a command string. Before anything is dispatched, the platform performs five checks and steps in order.

**The agent must exist.** The agent is looked up by identifier and an unknown agent is rejected outright.

**The agent must have commands configured.** An agent that onboarded without a command list is rejected, since there is no vocabulary to validate against.

**The command must be one the agent declared.** The command string is checked against the list the agent supplied at onboarding, and anything outside it is rejected. This is what stops an application inventing an instruction that the access point has no way to execute, and it is why the command list in the agent configuration matters as much as the geolocation.

**A job number is generated.** A universally unique identifier is created for this request, which becomes the thread tying the request, the queued message and any result together.

**The conflict resolution layer decides.** If it allows the command, the command is recorded, published to the queue with its job number, and the job number is returned to the caller. If not, the request is refused.

## How conflicts are resolved today

The current implementation resolves conflicts with a cooldown. When a command is allowed, it is saved against the agent with a timestamp. When the next command for that agent arrives, the layer reads the most recent stored command and compares its timestamp with the present moment. If the previous command was sent less than the cooldown period ago, the new command is refused with a conflict response and discarded. The cooldown defaults to ten seconds.

The reasoning is simple and worth stating in its own terms: an access point that has just been told to do something should be given time to do it, and the effect should appear in telemetry, before it is told to do something else. A cooldown converts a race between applications into a queue in time, and it does so without the platform needing to understand what any command means.

Three properties follow, and anyone writing an application against this platform should know all three.

**Refusal is by recency, not by merit.** The first command through wins for the duration of the cooldown, regardless of which application sent it or how important it was. There is no notion of priority between applications in the current implementation.

**Refusal is explicit.** A rejected command returns a conflict status and a message saying a command was recently sent and the new one was discarded. An application should treat that as a normal outcome rather than an error, and decide for itself whether to retry after the cooldown or to abandon the instruction because its reasoning has already gone stale.

**The cooldown is per agent.** Commands to different access points do not interact, so an application coordinating several radios is not slowed by its own traffic to other agents.

## After dispatch

Once allowed, the command is published to the queue and the response returns immediately with the job number. The command subscriber consumes the message and calls the agent's own endpoint on the access point, at the base URL the agent declared when it onboarded, with the agent identifier appended.

The consequence is that a job number means the command was accepted and queued, not that the access point executed it. Execution happens on hardware, out of the platform's sight, and the evidence of it is what subsequently appears in telemetry.

Commands are stored with a status field alongside their timestamp, which is what a richer view of command outcomes would build on.

## Where this is heading

The cooldown is a deliberate first implementation rather than the final word. It is stateless in the sense that matters, requiring no model of what commands mean, and it prevents the worst behaviour cheaply. A fuller layer would weigh the commands themselves: priorities between applications, an understanding of which instructions genuinely conflict and which are independent, and perhaps a policy in which a later command supersedes an earlier one rather than being discarded.

Anyone extending this should know that the decision lives in one place, the conflict resolution layer, and that the dispatch route calls it in exactly two ways: to ask whether a command is allowed, and to register the command once it is. Replacing the policy means changing what those two methods do, not changing the route.