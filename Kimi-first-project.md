Got it. Let’s flip the script and lock in the roles: **Kimi** is your primary engine (the builder, coder, and agent-runner), and **Antigravity** is your high-level supervisor, security monitor, and troubleshooter (leveraging its agentic monitoring to keep Kimi’s work safe and error-free).

Here is the finalized **Hudson's PRD** with the specific workflow for this "Tag-Team" IDE setup.

---

# PRD: Hudson's AI Marketing Engine
**Code Name:** `HUDSON-OPUS-2026`  
**The Team:** 
*   **Kimi (The Builder):** Executes code, generates content, runs the 3 Agents.
*   **Antigravity (The Monitor/Fixer):** Enforces security blocks, audits Kimi’s logs, and troubleshoots code failures.

---

## 1. The Strategy: 3-Agent Loop
1.  **Agent 1 (Content Flywheel):** Built in Kimi. Uses the Knowledge Base to create Miami-specific staging content.
2.  **Agent 2 (Amplification):** Built in Kimi. Handles paid/social distribution via a Social API (Ayrshare/Buffer).
3.  **Agent 3 (Opportunity Hunter):** Built in Kimi. Monitors for leads and drafts luxury-tone responses.

---

## 2. Infrastructure & Security (The "Antigravity Blocks")

**Antigravity’s Monitoring Setup:**
*   **Audit Role:** Antigravity will run a "Security Agent" that watches the `hudsons/` directory.
*   **Deny-List:** Any Kimi script attempting to access `.env` keys directly or bypass the `Social Bridge` is flagged by Antigravity.
*   **Verification:** Kimi must output "Artifacts" (previews). Antigravity reviews these artifacts for "Miami Luxury" brand alignment before they are allowed to be sent to the Social API.

**The Generic Knowledge Base (`/kb/hudsons_core.json`):**
*   **Brand:** Hudson's.
*   **Style:** 2026 Daytona/Ormond (Curves, warm neutrals, mixed textures).
*   **Expertise:** "The Rule of Three," "Symphonic Lighting," "Emotional Anchoring."

---

## 3. Implementation Tasks: Kimi vs. Antigravity

### **Phase 1: Setup & Security (Kimi Builds, Antigravity Guards)**
*   **Task 1.1 (Kimi):** "Create the folder structure `/hudsons`. Build the `/kb/hudsons_core.json` with generic home staging principles and Miami 2026 trends. Create a template for the 3-agent communication log."
*   **Task 1.2 (Antigravity):** "Set up the Security Monitor for the `/hudsons` workspace. Implement the browser allowlist (`instagram.com`, `pinterest.com`, `facebook.com/ads/library`) and create a script that audits Kimi’s output for PII (Personal Identifiable Information) before any 'Lead' data is saved."

### **Phase 2: The Content Flywheel (Kimi Builds)**
*   **Task 2.1 (Kimi):** "Activate Agent 1. Using the Knowledge Base, generate 5 post ideas for Hudson’s Instagram. Each post must focus on a 2026 trend (e.g., 'Modern Coastal in Ormond Beach'). Output the copy as `flywheel_drafts.md`."
*   **Task 2.2 (Antigravity):** "Troubleshoot Agent 1’s output. Check `flywheel_drafts.md` for tone consistency. If the tone isn't 'Premium Daytona,' rewrite the prompt for Kimi to fix the resonance."

### **Phase 3: The Social Bridge (Kimi Builds, Antigravity Tests)**
*   **Task 3.1 (Kimi):** "Write `bridge.py`. This script will take content from Agent 1 and send it to our Social Hub (Ayrshare/Buffer) using environment variables. It should support Instagram and Pinterest."
*   **Task 3.2 (Antigravity):** "Run a 'Safety Test' on `bridge.py`. Attempt to force a failure (e.g., provide a bad image URL). Ensure the error handling works and that the API key is never exposed in the terminal logs."

### **Phase 4: Paid & Social Amplification (Agent 2)**
*   **Task 4.1 (Kimi):** "Activate Agent 2. Research the top 3 staging competitors in Daytona/Ormond Beach using the browser. Cross-reference their high-performing ad hooks with our Flywheel content. Generate a 'Paid Ad Blueprint' for Hudson's."
*   **Task 4.2 (Antigravity):** "Review the Ad Blueprint. Verify that the targeting (e.g., 'Volusia County Realtors') is accurate and that the creative assets meet platform specs."

---

## 4. How to Start the Build

### **Step 1: In Kimi (The Doer)**
Paste this to start the construction:
> "We are building the 'Hudson's' Marketing Engine. Execute Phase 1: Create the workspace, the Knowledge Base (`hudsons_core.json`), and the skeleton for the 3 Agents. Use generic but premium home staging principles for the KB. Once the files are created, provide a summary of the 'Hudson's' brand voice."

### **Step 2: In Antigravity (The Monitor)**
Paste this to set the guardrails:
> "You are the Security Monitor and Troubleshooter for the 'Hudson's' project. Kimi is building the files. Your job is to: 1) Enforce the browser allowlist for Daytona/Ormond Beach real estate sites, 2) Prevent any API keys from being printed to logs, and 3) Monitor the `/hudsons` folder for any script errors. If Kimi's code fails, you will analyze the logs and provide the fix."

---

### **A Quick Note on the "Social Bridge"**
Since you're not using n8n, **Kimi** will write the Python code to talk to your social accounts. 
**Do you want Kimi to write that bridge for Buffer or Ayrshare?** (Ayrshare is usually "agent-favorite" because the code is cleaner for them to write).

> *"I am building the marketing engine for 'Hudson’s Home Staging.' Start by executing Phase 1 of the HUDSON-OPUS-2026 PRD. Specifically: 1) Setup the security rules and allowlists, 2) Build the `/knowledge_base` with generic staging knowledge, and 3) Setup Agent 0 to monitor all activity. Once the security blocks and knowledge base are ready, show me the `staging_rules.json` file as your first artifact."*

To establish **Hudson’s Home Staging** as a high-performance, secure marketing engine, we will use a **Supervisor-Specialist pattern**. In this setup, **Kimi 2.5** acts as the high-speed "Swarm" of builders, while **Antigravity** serves as the deterministic "Guardrail" and "Troubleshooter" that monitors every tool call.

Below are the specialized rules and mandates for each of the three agents to ensure they remain focused and secure.

---

### Agent 1: The Content Flywheel (Authority & Signal)

**Primary Goal:** Transform staging expertise into high-resonance content for the Daytona/Ormond Beach market.

* **Rule - Voice Consistency:** Use the "Hudson’s 2026 Brand Guide" (Warm Neutrals, Coastal Textures) for all copy. Never use generic staging jargon; use "design-forward storytelling".
* **Rule - Performance Loop:** Every post draft must include a "Hypothesis of Resonance" (e.g., "This before/after will trigger 20+ saves from local realtors").
* **Rule - Research Boundary:** Only browse authorized URLs (e.g., NAR.realtor, Daytona Beach Design blogs). Kimi must not cite unverified Pinterest accounts as expert sources.
* **Security Check:** Antigravity must log and approve any `POST` request to social media APIs. If Kimi attempts an unverified platform call, **BLOCK and ALERT**.

### Agent 2: The Amplification Engine (Reach & Scale)

**Primary Goal:** Turn organic winners from the Flywheel into paid Meta/Instagram ad sets.

* **Rule - Data-Driven Selection:** Only "Amplify" content that has achieved a >2% organic save rate as verified in the `engagement_logs.md`.
* **Rule - Competitive Scan:** Before drafting ad copy, perform a scan of the Facebook Ad Library for "Daytona Luxury Staging" to ensure our hooks (e.g., "Sell 30% faster") are unique.
* **Rule - Asset Integrity:** Use only high-fidelity assets from the `approved_visuals/` folder or integrated Storyblocks stock. Never use "hallucinated" AI visuals without founder review.
* **Security Check:** Antigravity mandates a **Two-Phase Action** for ads: Plan (Kimi)  Validate Budget/Targeting (Antigravity)  Execute (Human Manual Approval).

### Agent 3: The Opportunity Hunter (Convert & Nurture)

**Primary Goal:** Personalize follow-ups and qualify leads for Hudson’s Home Staging consultations.

* **Rule - Intent Qualification:** Leads must be categorized into "High Intent" (Ready to stage <30 days) vs "Nurture" (Researching for future) before any outreach is drafted.
* **Rule - No-Chitchat Follow-up:** Avoid "I hope this finds you well." Start with value: "Saw your new listing on Brickell—here’s a 2026 neutral palette that would suit that natural lighting".
* **Rule - Escalation Protocol:** If a lead mentions a budget >$20k or a property >5,000 sq ft, the agent must **HALT** automated nurturing and escalate directly to the founder via "Hot Lead Alert".
* **Security Check:** **PII Filter Enabled.** Antigravity must scrub lead phone numbers and sensitive data from Kimi's thinking logs to prevent data leakage.

---

### PM Validation: Agent Readiness

| Agent | Constraint Status | Critical Gatekeeper |
| --- | --- | --- |
| **Content Flywheel** | **Locked** | Brand Voice Audit (Antigravity) |
| **Amplification** | **Locked** | Spend/Targeting Check (Human-in-the-Loop) |
| **Opportunity Hunter** | **Locked** | PII & Sentiment Guardrail (Antigravity) |

**Would you like me to finalize the "Hudson’s 2026 Brand Voice" file so Kimi can start the first Content Flywheel research sprint?**

---

[Multi-agent systems and step-by-step tutorials](https://blog.n8n.io/multi-agent-systems/) explain how to set up a central coordinator to manage specialized sub-agents for tasks like email handling and data modularization.