# UI design

This document defines the visual language for the LocalWiFi-Sync web app. It takes the layout, typography, color roles, and ornamental motifs from the reference design specification and screenshots, and maps them onto this project's pages, components, and API.

The reference supplies the style only. Do not copy its logos, character art, photographs, copy, or icons. Every image and piece of text in the app is original to this project.

## Direction

The look is print-inspired editorial: a clean off-white canvas with a faint diamond-grid texture, high-contrast serif headings with a calligraphic initial capital, charcoal framing, and magenta used only for interaction and key numbers. Borders are ornamental (notched corners, dotted tracks, chain-link rules) and not soft rounded boxes with drop shadows.

The chain-link rule is the one motif that fits the project directly. A mesh of linked nodes is a chain, so the chain-link divider, the four-point star at each corner, and the hero's seven panels (one per node) all read as network imagery without extra explanation.

## Constraints from the project

- The frontend is Vue 3 with Vite, vue-router, and plain `fetch`. No UI framework is required.
- All API calls use relative URLs under `/api/v1/`. The frontend holds no secrets and does no cryptography.
- The cookie is httponly, so the frontend cannot read it. It learns the current user from `GET /api/v1/auth/me` and treats a `401` on any call as "logged out" and sends the user to the login page.
- The production build is served by Nginx with `try_files $uri /index.html`, so vue-router can use history mode.
- The app must work with no internet. Bundle fonts with npm (`@fontsource/...`), draw ornaments as local SVG, and load no CDN scripts, remote images, or analytics. The project runs on networks without internet, and the VMs reach the internet only for `apt` installs.

## Color tokens

Keep at least 85% of any screen neutral so magenta keeps its weight.

```css
:root {
  /* Surfaces */
  --bg-canvas: #F5F5F5;
  --bg-panel-from: #E2E4E8;
  --bg-panel-to: #D5D8DF;
  --bg-dark: #141414;
  --bg-media: #0A0A0A;

  /* Ink */
  --text-primary: #1A1A1A;
  --text-display: #3A3D45;
  --text-muted: #555555;
  --text-inverse: #FFFFFF;
  --watermark-light: rgba(180, 165, 130, 0.25);
  --watermark-dark: rgba(255, 255, 255, 0.06);

  /* Accents */
  --accent-magenta: #D81B60;
  --btn-magenta-from: #9C144C;
  --btn-magenta-to: #C2185B;
  --accent-gold: #B89F5D;
  --pill-gold: #C5AE6E;
  --accent-slate: #8C92A4;

  /* Rules */
  --rule-dotted: 1px dotted #CCCCCC;
}
```

**Contrast notes.** Check these with a contrast tool before shipping. Magenta on the canvas is close to the 4.5:1 minimum for normal text, so use it for text only at 14px bold or larger. White text on the gold pill is well below 4.5:1, so the spec's white-on-gold label fails. Use `--text-primary` on the gold pill instead. Muted ink on the canvas passes comfortably.

## Typography

| Role | Font | Notes |
|---|---|---|
| Display headings | Playfair Display (`@fontsource/playfair-display`) | Uppercase, `letter-spacing: 0.08em` |
| Calligraphic initial capital | Pinyon Script (`@fontsource/pinyon-script`) | First letter of each section title, about `1.6x` the heading size |
| Body and UI | Inter or Noto Sans (`@fontsource/inter`) | Dates and counts use `font-variant-numeric: tabular-nums` |

Confirm the Fontsource packages exist at install time. If a font is missing, keep the roles and swap the face.

| Element | Size and weight |
|---|---|
| Hero numeral (live peer count) | 56px to 80px, bold, magenta, placed cleanly in the tagline row below the hero lockup |
| Section title (`h2`) | 36px to 44px, display serif, initial at about 64px |
| Lead copy | 16px to 18px, bold, centered, line-height 1.8 |
| Card title (`h3`) | 16px to 18px, bold |
| Row headline link | 15px to 16px, medium; magenta on hover |
| Metadata, dates, badges | 12px to 13px, `YYYY.MM.DD` for dates |

## Layout

- Content sits in a `1140px` to `1200px` container with `8%` to `12%` side padding on desktop.
- The header is fixed to the top with `padding: 24px 32px`. The brand lockup is on the left and the navigation is on the right with a `28px` gap. The active item has a `5px` magenta star to its left and `aria-current="page"`.
- Section rhythm from top to bottom: hero (seven-panel stage, title lockup, tagline with live peer numeral), intro and activity panel, networks grid, asymmetric split records feed, conflict resolution preview, account and arched utility cards, auth views (`/login`, `/register`), stippled transition, dark footer.
- Ambient margin ornaments stay anchored outside the `1200px` content container so they never cross behind body copy. Below `768px`, the hero panels drop from seven to three, the grid becomes one column, the split feed stacks, the arched cards stack, and the margin ornaments are hidden.

## Mapping the reference sections to this project

| Reference section | LocalWiFi-Sync section | Content and data |
|---|---|---|
| Hero with seven silhouette panels and a central emblem | Home hero | Seven vertical panels, each with a monochrome hardware silhouette (laptop, monitor, phone, tablet, tower, NAS, router) drawn at true proportions and anchored into an organic stipple fade, joined by an interlocking chain-link rule. The center emblem holds the LocalWiFi-Sync crest and wordmark. Below the fade sits the title lockup ("On Your Own Network") and the tagline featuring the large magenta live peer count. |
| Intro paragraph and media player | Intro and activity panel | A short paragraph on what the app does, then a letterboxed terminal in a double-bordered perforated frame (`1px` hairline inside a dotted slate outer track) with structured log columns and a calligraphic "Pause"/"Play" control over a bottom-right scrim. |
| Contents list grid with a "View all" button | Networks grid | One card per network the user belongs to, each with an SVG-outlined scalloped frame, a distinct per-network node graph, a gold `StatusPill` with the user's role, the network name, and metadata below. |
| News split feed | Records feed | The left silver half-capsule panel (`border-radius: 0 999px 999px 0`) holds the title "Records", a ribbon tag, and an "Add record" button. The right column lists the user's encrypted form records (`title` and masked `phone` preview, since backend records store `title` and Fernet-encrypted `phone`). |
| Official account with ring buttons and arched cards | Account, conflicts, and utilities | Circular ring medallions (`96px × 96px`) with SVG icons for "Log out" and "Password". Clean arched cards (concentric dotted inner arch, no embedded inputs) for "Join a network" and "Invite someone" (admins only) that open an inline token drawer on action, plus the admin `ConflictCompare` resolution panel. |
| Stipple transition and dark footer | Footer | The stipple fade, the logo, navigation with sub-captions, the repository link, the license, and a chain-link border at the bottom edge. |

The Home hero and the intro are the only sections shown to logged-out visitors, along with the login and register buttons.

## Pages and routes

| Route | View | Access | Status |
|---|---|---|---|
| `/` | Home | Everyone | Delivered |
| `/register` | Register | Logged out | Delivered |
| `/login` | Login | Logged out | Delivered |
| `/account` | Change password and log out | Logged in | Delivered |
| `/records` | Record form and records list | Logged in | Kept until submission |
| `/networks` | Networks grid, create, join, and discover | Logged in | Delivered |
| `/networks/:id` | Network details, members, and the activity log for every member; admins can edit details, remove members, and handle requests and conflicts | Logged in; edit, removal, requests and conflicts are admin only | Delivered |
| `/forbidden` and `*` | `403` page and not found page | Everyone | Delivered |

The first five are the pages the Phase 2 handout requires. Match the backend `RecordIn` schema in `backend/schemas.py` and `docs/API.md`, which accepts `title` (required, 1 to 200 characters) and `phone` (optional, 7 to 15 digits with optional leading `+`). The `phone` field is Fernet-encrypted at rest.

## Components

| Component | Description |
|---|---|
| `SiteHeader` | Fixed bar with the brand lockup, navigation, and the active-item star. Shows "Log in" and "Register" when logged out, and "Account" when logged in. |
| `SectionHeader` | Display title with a calligraphic initial, optionally followed by a `RibbonTag`. |
| `RibbonTag` | Solid magenta arrow tag with three score lines on the left edge and a pointed tip on the right. White text at `11px` to `12px`. |
| `ScallopedButton` | Magenta gradient, `min-width: 220px`, `height: 48px`, concave corners, a thin translucent white inner border (drawn via an SVG/inner layer so the corner mask does not clip it), no diffuse drop shadow, and a right-aligned arrow. On hover the gradient brightens toward `--accent-magenta` and the arrow moves `4px` right. |
| `ScallopedFrame` | Wrapper that gives a card or thumbnail concave corners with an inline SVG notched outline and a four-point star at each corner. |
| `PerforatedFrame` | `1px` hairline inner border separated by a small gap from a dotted slate outer track (`5px–6px`), with no drop shadow. Used for the activity panel and record thumbnails. |
| `NetworkCard` | `16:10` scalloped thumbnail showing a distinct inline SVG node graph matching the network's topology and conflict status, a gold `StatusPill` with the user's role, the network name in bold, and the creation date and member count below. |
| `RecordRow` | Dark date badge, a record title and masked encrypted-phone summary, and a perforated thumbnail badge (`FERNET` / `#ID`). Separated from the next row by `--rule-dotted`. On hover the headline turns magenta. |
| `ArchedCard` | Vertical arch (`border-radius: 999px 999px 0 0`), silver gradient, concentric dotted inner arch (`::after` inset element rather than `outline`), a star sunburst at the apex, a `64px` icon, a heading, two or three lines of copy, and a full-width `ScallopedButton`. Form inputs open in an inline drawer on click instead of sitting permanently inside the arch. |
| `RingButton` | `96px × 96px` circular dark medallion with an inset dotted ring, crisp SVG icon, and a single-line label (`Log out`, `Password`). |
| `StatusPill` | Gold rectangle with vertical double lines at each edge. Dark text. |
| `FormField` | Label in `12px` uppercase sans, white input with a slate hairline, and a dotted magenta focus ring. Errors appear below in magenta with an icon and text. |
| `ConflictCompare` | Two framed panels side by side labeled "Main" and "Other", each showing the `node_id`, `base_version`, and shortened SHA-256 hash, with a `ScallopedButton` under each ("Keep main", "Keep other"). |
| `StippleDivider` | Full-width wavy halftone fade from `--bg-canvas` to `--bg-dark`, built from an inline SVG noise pattern without `preserveAspectRatio="none"` distortion so grain stays round across all viewport widths. |
| `ChainRule` | Repeating interlocking chain-link inline SVG (`data:image/svg+xml`) used as horizontal/vertical dividers and the footer's bottom border. |

### Notched corners

Use a four-gradient mask for the concave corners. A mask clips the element's own border, so draw the outline with an inline SVG or a second masked layer.

```css
.scalloped {
  --notch: 10px;
  -webkit-mask:
    radial-gradient(circle var(--notch) at 0 0, #0000 98%, #000) top left,
    radial-gradient(circle var(--notch) at 100% 0, #0000 98%, #000) top right,
    radial-gradient(circle var(--notch) at 0 100%, #0000 98%, #000) bottom left,
    radial-gradient(circle var(--notch) at 100% 100%, #0000 98%, #000) bottom right;
  -webkit-mask-size: 51% 51%;
  -webkit-mask-repeat: no-repeat;
  mask:
    radial-gradient(circle var(--notch) at 0 0, #0000 98%, #000) top left,
    radial-gradient(circle var(--notch) at 100% 0, #0000 98%, #000) top right,
    radial-gradient(circle var(--notch) at 0 100%, #0000 98%, #000) bottom left,
    radial-gradient(circle var(--notch) at 100% 100%, #0000 98%, #000) bottom right;
  mask-size: 51% 51%;
  mask-repeat: no-repeat;
}
```

## State and status mapping

| Meaning | Treatment |
|---|---|
| Neutral status (role, resolved conflict) | Gold `StatusPill` |
| Needs attention (open conflict, error) | Magenta ribbon or text, always with an icon and a word |
| Offline or inactive | Slate text and a dotted outline |
| Loading | Slate dotted placeholder with no animation if reduced motion is set |
| Empty list | Centered serif line and one primary button |
| `401` | Redirect to `/login` |
| `403` | Show the `/forbidden` page in the same frame style |

Never use color alone to carry a state.

## Data and API mapping

| UI element | Request | Note |
|---|---|---|
| Header user state | `GET /auth/me` | Returns the user and `memberships: [{network_id, role}]`. |
| Register form | `POST /auth/register` | Show field errors from the `fields` object in the `400` response. |
| Login form | `POST /auth/login` | On `200`, reload `/auth/me`. |
| Log out button | `POST /auth/logout` | |
| Change password card | `POST /auth/change-password` | `401` means the current password is wrong. |
| Record form and list | `/records` routes | Match the fields the backend schema defines. |
| Create network button | `POST /networks` | The creator becomes admin. Sends `name`, optional `description`, `folder`, and `visible`. |
| Join card | `POST /networks/join` | Sends the invite token and the folder whose name must match. |
| Discover list | `GET /networks/discover` | Visible networks you are not in; `requested` marks a pending request. |
| Request to join | `POST /networks/{id}/join-requests` | Folder name must match; an admin approves or denies. |
| Admin requests | `GET`/`POST /networks/{id}/admin/requests[/{rid}]` | Pending list; approving adds the member as `user`. |
| Conflict list | `GET /networks/{id}/admin/conflicts` | `403` for non-admins. |
| Resolve buttons | `POST /networks/{id}/admin/conflicts/{cid}/resolve` | Body is `{"keep": "main"}` or `{"keep": "other"}`. |

`GET /auth/me` returns `memberships` (`network_id` and `role`), and `GET /networks` now returns each network's name, creation date, the caller's role, and the member and open-conflict counts for the Networks grid.

The peer list and file list are not in the API contract, so the hero's live peer count and the activity panel stay as clean static placeholders until the sync engine exists.

Footer links to API documentation must point at the repository docs or an external page. Nginx on VM1 forwards only `/api/`, so `/docs` falls through to the Vue app. To offer in-app docs, proxy `/docs` and `/openapi.json` to VM2 as well.

Resolving a conflict creates the file's next version. When both edits produced v5, the admin's resolution returns `new_version` 6.

## Fonts to install

Bundle the fonts with npm so the app works offline:

```bash
npm i @fontsource/playfair-display @fontsource/pinyon-script @fontsource/inter
```

Import them once in `src/main.js`:

```js
import '@fontsource/playfair-display/400.css';
import '@fontsource/playfair-display/600.css';
import '@fontsource/playfair-display/700.css';
import '@fontsource/pinyon-script/400.css';
import '@fontsource/inter/400.css';
import '@fontsource/inter/500.css';
import '@fontsource/inter/600.css';
import '@fontsource/inter/700.css';
```

The standalone HTML preview only names the fonts, so to see them there, install the same three families on your system. On NixOS, `google-fonts.override { fonts = [ "Playfair Display" "Pinyon Script" "Inter" ]; }` in `fonts.packages` provides them (check the exact names with `nix search`).

## Hero mesh

Each silhouette has its own `viewBox` and is sized by width, so heights differ. A script reads each device's position and draws a dotted line and a dot above each one, so the mesh stays aligned at any width. Every second dot is magenta. On each new activity-log row, a short magenta pulse runs along the line. The mesh lines are hidden below `768px`, where only three devices show. The silhouettes are `0.36` opacity (`0.30` for the dark panel), and the hero chip uses a `0.62` dark fill with white text.

## Texture and depth

- A paper-noise layer (SVG `feTurbulence`, about 3% effective opacity) sits under the diamond grid in the body background. It is a data URI, so it loads nothing from the network.
- The notch mask clips shadows on the button itself, so every `ScallopedButton` sits inside a `.btn-wrap` element that carries `filter: drop-shadow(...)`. The shadow grows on hover. Full-width buttons in arched cards and conflict panes use a block wrapper.

## Interface states

All three states use the same dotted slate frame, serif heading, and one primary action.

| State | Treatment |
|---|---|
| Loading | `role="status"` and `aria-busy="true"`, a rotating star, a dotted shimmer skeleton, and a visually hidden "Loading" sentence |
| Empty | A diamond icon, a short serif heading, one line of copy, and a single "Add" button |
| Error | `role="alert"`, a magenta dotted frame, an icon with a heading that names the failure, one line of cause and fix, and a "Try again" button |

Never show the spinner without text, and never use color alone to mark the error state. The reveal, shimmer, and spinner animations stop under reduced motion.

## Motion

Hover effects are small: the button arrow moves `4px` and a thumbnail scales to `1.03` with `transition: 0.2s ease`. Wrap all motion in `@media (prefers-reduced-motion: no-preference)`. The live activity log is not CSS motion, so check `matchMedia('(prefers-reduced-motion: reduce)')` in script and start the stream paused when it matches. Section reveals (a fade with a 12px rise), the slow device drift, and the pulse along the hero mesh are also skipped or switched off under reduced motion.

## Accessibility

- Ornaments are decorative: mark inline SVGs `aria-hidden="true"` and give them no focus.
- Keep every interactive target at least `44px` tall.
- Keep the footer watermark at or below `6%` opacity.
- Every input has a visible label. Errors are announced with `aria-live="polite"`.
- Use real headings in order, with one `h1` per page.
- Small labels on magenta (ribbons, alert pills) use `--btn-to` (`#C2185B`) behind white text at 12px bold or larger. `#D81B60` behind white text at 11px is too close to the 4.5:1 limit.
- Every status message under a field has `role="status"` and `aria-live="polite"`, and its input points to it with `aria-describedby`. Set `aria-invalid="true"` on a field while its message shows an error.
- Buttons that open an inline drawer carry `aria-expanded` and `aria-controls`. Opening moves focus to the first editable field, and closing returns focus to the button.
- Draw each hero silhouette in its own `viewBox` at the device's real aspect ratio, and size it by width only (`height: auto`). Setting both width and height on a shared tall box stretches the shapes.
- In-page links scroll with an eased `requestAnimationFrame` animation (about `700ms`), offset for the fixed header, and jump instantly when `prefers-reduced-motion: reduce` is set. Any wheel, touch, or key input cancels the animation.
- Add `scroll-padding-top` (about `96px`) to `html` so anchor links do not land under the fixed header.
- If login and register share a tabbed preview, give the tabs a roving `tabindex` and arrow-key navigation. In the Vue app they are two routes, so use plain links.

## Suggested structure

```
frontend/src/
  api/client.js          fetch wrapper: relative URLs, 401 handling
  router/index.js
  styles/tokens.css      the variables above
  styles/base.css
  styles/ornaments.css   scalloped, perforated, arched, chain rule
  assets/ornaments/      local SVG files
  components/            the components in the table above
  views/                 Home, Register, Login, Account, Records, Networks,
                         Conflicts, Forbidden, NotFound
```

## Build order

1. Tokens, base styles, `SiteHeader`, `SiteFooter`, and the notched and perforated utilities.
2. `ScallopedButton`, `FormField`, and `SectionHeader`.
3. The five Phase 2 pages, tested against the backend through the Vite `/api` proxy.
4. The production build, copied to VM1.
5. After Phase 2: Networks, Conflicts, and the live activity panel.

Phase 2 is delivered in `frontend/`: Home, Register, Login, Account, Records, Forbidden, and NotFound are built and wired to the backend. Networks, Conflicts, and the live activity panel remain.

## Adaptation checklist

- All brand imagery is replaced with original project art.
- At least 85% of each screen uses the neutral tokens.
- Notched corners and dotted tracks come from shared utilities, not one-off styles.
- No external requests: fonts, SVG, and noise are all local.
- Text contrast is checked, including the gold pill and magenta text.
- Footer watermark text is at or below `6%` opacity.