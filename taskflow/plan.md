# TaskFlow implementation plan

## Product
TaskFlow is a premium SaaS-style project management workspace for authenticated users to manage projects, tasks, team members, deadlines, progress, activity, and analytics.

## Implementation
- `frontend/`: React + Vite + TypeScript single-page app. `App.tsx` owns protected workspace navigation and dialogs; `api.ts` wraps authenticated REST calls; `styles.css` provides the visual system.
- `backend/`: FastAPI REST API with SQLite, PBKDF2 password hashing, signed JWTs, relational tables for users/projects/tasks/team members/project members/activity logs, and dashboard/analytics aggregations.
- Root scripts build the frontend and run FastAPI. FastAPI serves `frontend/dist` in production and exposes `/api/*` routes.
- `public/manus-routes.json` declares the page route set for preview/publishing tooling.

## Design
Three possible directions: **Soft command center** (0.07), **Editorial operations desk** (0.05), **Midnight control room** (0.04). Chosen: **Soft command center**.

- **Design movement:** premium B2B SaaS with calm white surfaces, ink typography, and indigo-violet instrumentation.
- **Core principles:** glanceable hierarchy, generous breathing room, purposeful color, and immediate feedback.
- **Color philosophy:** indigo signals focus and trust, violet adds momentum, mint marks healthy progress, and warm amber/red only flag urgency.
- **Layout paradigm:** persistent left rail plus a wide, asymmetric work canvas with a compact utility header and stacked insight modules.
- **Signature elements:** gradient brand mark, pill status language, and progress bars with subtle glow.
- **Interaction philosophy:** every action has a clear destination, hover affordance, and optimistic-feeling feedback without hiding errors.
- **Animation:** short ease-out transitions on cards, buttons, dialogs, and progress fills; respect reduced motion.
- **Typography:** Inter/system sans for UI, strong 700–800 headings, compact eyebrow labels, and tabular numerals for metrics.
- **Brand essence:** a calmer, faster way for small teams to move work forward. Personality: focused, reassuring, capable.
- **Brand voice:** concise and encouraging. “Keep the handoffs moving.” “You’re close to a clear week.”
- **Wordmark/logo:** linked nodes inside a rounded square, paired with a compact TaskFlow wordmark.
- **Signature brand color:** Focus Indigo `#5b5ce2`.

## Project structure
```text
frontend/src/{App.tsx,api.ts,main.tsx,styles.css}
backend/main.py
public/manus-routes.json
package.json, requirements.txt, .env.example, README.md
```
