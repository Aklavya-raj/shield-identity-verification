# 🎨 Design System — GSP Security Platform

> **Theme**: Cyberpunk · Dark-first · Glassmorphism · Neon accents  
> **Stack**: TailwindCSS 4 · Framer Motion 12 · Radix UI · Geist fonts  
> **v1.1 — Updated 2026-09-22 to include PQC Layer design patterns**

---

## 1. Design Philosophy

The GSP platform's visual identity communicates **security, precision, and technological authority**. Every design decision should reinforce:

- **Trust through sophistication**: The UI should feel as rigorous as the cryptographic pipeline it represents
- **Cyberpunk aesthetic**: Deep blacks, neon cyans, purples — evoking digital sovereignty
- **Glassmorphism surfaces**: Translucent panels that layer depth without hiding content
- **Animated feedback**: Every cryptographic operation has a visual counterpart (pipeline animations, scan overlays, entropy counters)

---

## 2. Color Palette

### 2.1 Base Colors (CSS Variables)

| Token | Value | Usage |
|---|---|---|
| `--background` | `oklch(0.08 0.02 240)` | Page background (near-black with blue tint) |
| `--foreground` | `oklch(0.95 0.01 240)` | Primary text |
| `--muted` | `oklch(0.15 0.02 240)` | Card backgrounds, surface 1 |
| `--muted-foreground` | `oklch(0.55 0.02 240)` | Secondary text, labels |
| `--border` | `oklch(0.22 0.03 240)` | Borders, dividers |

### 2.2 Brand Accent Colors

| Color | Hex Approx | Tailwind Class | Usage |
|---|---|---|---|
| **Cyber Cyan** | `#06B6D4` | `cyan-500` | Primary CTAs, active states, pipeline highlights |
| **Sovereign Purple** | `#9333EA` | `purple-600` | Secondary accents, 7-layer mode indicator |
| **Neon Green** | `#22C55E` | `green-500` | Success states, verified badges |
| **Alert Red** | `#EF4444` | `red-500` | Errors, failures, tampered state |
| **Warning Amber** | `#F59E0B` | `amber-500` | Warnings, simulated mode indicator |

### 2.3 Gradient Palette

```css
/* Primary CTA gradient */
background: linear-gradient(135deg, theme('colors.cyan.500'), theme('colors.purple.600'));

/* Pipeline stage active gradient */
background: linear-gradient(90deg, theme('colors.cyan.900/30'), theme('colors.purple.900/30'));

/* Card glassmorphism */
background: rgba(255, 255, 255, 0.03);
backdrop-filter: blur(12px);
border: 1px solid rgba(255, 255, 255, 0.08);
```

---

## 3. Typography

### 3.1 Font Stack

| Role | Font | Class / Variable |
|---|---|---|
| **UI / Body** | Geist Sans | `font-sans` (via `next/font/google`) |
| **Monospace / Hashes** | Geist Mono | `font-mono` |
| **Display (optional)** | Source Serif 4 | Applied selectively for editorial headings |

### 3.2 Type Scale

| Level | Tailwind | Size | Weight | Usage |
|---|---|---|---|---|
| Display | `text-4xl font-bold` | 36px | 700 | Page titles, GSP ID display |
| Heading 1 | `text-2xl font-semibold` | 24px | 600 | Section titles |
| Heading 2 | `text-xl font-semibold` | 20px | 600 | Card headers |
| Body | `text-sm` | 14px | 400 | General content |
| Label | `text-xs font-medium` | 12px | 500 | Badge labels, metadata |
| Mono | `text-xs font-mono` | 12px | 400 | Hash values, stage outputs |

### 3.3 Hash Display Rule

All cryptographic hashes MUST be displayed in `font-mono text-xs` with `text-cyan-400` color and a `truncate` or `break-all` wrapper depending on context.

```tsx
<code className="font-mono text-xs text-cyan-400 break-all">{hashValue}</code>
```

---

## 4. Component Design Patterns

### 4.1 Cards

All cards use a glassmorphism surface:

```tsx
<div className="
  rounded-xl
  border border-white/[0.06]
  bg-white/[0.03]
  backdrop-blur-sm
  p-6
">
```

### 4.2 Status Badges

| Status | Style |
|---|---|
| Success / REAL | `bg-green-500/20 text-green-400 border border-green-500/30` |
| Simulated / SIM | `bg-amber-500/20 text-amber-400 border border-amber-500/30` |
| Failure / TAMPERED | `bg-red-500/20 text-red-400 border border-red-500/30` |
| Pending | `bg-cyan-500/20 text-cyan-400 border border-cyan-500/30` |
| Info | `bg-purple-500/20 text-purple-400 border border-purple-500/30` |

```tsx
<Badge className="bg-green-500/20 text-green-400 border border-green-500/30">
  REAL
</Badge>
```

### 4.3 Primary Button

```tsx
<Button className="
  bg-gradient-to-r from-cyan-500 to-purple-600
  hover:from-cyan-400 hover:to-purple-500
  text-white font-semibold
  transition-all duration-200
  shadow-lg shadow-cyan-500/25
">
```

### 4.4 Stage Indicators (Pipeline)

Each pipeline stage shows:
1. A numbered circle with a gradient ring when active
2. A connecting animated line between stages (Framer Motion `height` animation)
3. A status badge (`SIM` / `REAL` / `PENDING` / `COMPLETE`)

```tsx
// Active stage ring
<div className="w-10 h-10 rounded-full border-2 border-cyan-500 bg-cyan-500/20 flex items-center justify-center">
  <span className="text-cyan-400 font-mono text-sm">{stageIndex}</span>
</div>
```

### 4.5 Scan Overlay (Biometric)

The biometric capture component renders a CSS scan animation over the live video feed:

```css
.scan-line {
  animation: scan 2s ease-in-out infinite;
}
@keyframes scan {
  0% { transform: translateY(-100%); opacity: 0; }
  50% { opacity: 1; }
  100% { transform: translateY(200%); opacity: 0; }
}
```

---

## 5. Animation Guidelines

All animations use **Framer Motion**. Do not use raw CSS keyframes for interactive state changes.

| Pattern | Framer Motion Config |
|---|---|
| Stage enter | `initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.3 }}` |
| Pipeline progress line | `initial={{ height: 0 }} animate={{ height: '100%' }} transition={{ duration: 0.8, ease: 'easeInOut' }}` |
| Stat counter | `useSpring` with `stiffness: 60, damping: 20` |
| Card hover lift | `whileHover={{ y: -2 }} transition={{ duration: 0.15 }}` |
| Badge pulse (active) | `animate={{ scale: [1, 1.05, 1] }} transition={{ repeat: Infinity, duration: 2 }}` |

---

## 6. Iconography

- Use **Lucide React** icons throughout. Do not mix icon libraries.
- Icon size: `w-4 h-4` for inline text icons, `w-5 h-5` for standalone action icons, `w-6 h-6` for section headers.
- Icon color should match the component's accent (e.g., `text-cyan-400` for crypto-related icons).

| Context | Icon |
|---|---|
| Encryption / Hash | `Shield`, `Lock`, `Key` |
| Biometric | `Scan`, `Eye`, `Camera` |
| Success | `CheckCircle2` |
| Failure / Error | `XCircle`, `AlertTriangle` |
| Export / Download | `Download`, `FileText` |
| Copy | `Copy`, `ClipboardCopy` |
| QR Code | `QrCode` |
| Audit | `ClipboardList`, `History` |

---

## 7. Layout

### 7.1 Page Layout

```
┌─────────────────────────────────────────────┐
│  Header: GSP Logo + Platform Title           │
├─────────────────────────────────────────────┤
│  Tab Navigation (horizontal, scrollable)     │
├─────────────────────────────────────────────┤
│                                             │
│  Tab Content Area                           │
│  max-w-7xl mx-auto px-4 sm:px-6 lg:px-8   │
│                                             │
└─────────────────────────────────────────────┘
```

### 7.2 Card Grid

Two-column responsive grid for dashboard stats:

```tsx
<div className="grid grid-cols-2 md:grid-cols-4 gap-4">
  {stats.map(stat => <StatCard key={stat.id} {...stat} />)}
</div>
```

### 7.3 Pipeline Layout

Vertical single-column on mobile; side-by-side (stage list + stage detail) on desktop ≥ `lg`.

---

## 8. Responsive Breakpoints

| Breakpoint | Min Width | Usage |
|---|---|---|
| `sm` | 640px | Stack → inline for badge groups |
| `md` | 768px | 2-col grids |
| `lg` | 1024px | Pipeline side-by-side layout |
| `xl` | 1280px | Max content width active |

---

## 9. Dark Mode

The platform is **dark-mode only**. The `theme-provider.tsx` forces `dark` theme. Do not implement light mode variants unless explicitly requested.

All color values in CSS variables assume the dark context. Never use raw `white` or `black`; always use design tokens or `white/opacity` utilities.

---

## 10. Accessibility

- Minimum contrast ratio: **4.5:1** for body text, **3:1** for large text and UI components (WCAG AA)
- Focus rings: Visible on all interactive elements (`focus-visible:ring-2 focus-visible:ring-cyan-500`)
- Motion: Provide `prefers-reduced-motion` alternatives for pipeline animations
- Screen reader: Status changes in the pipeline MUST use `role="status"` or `aria-live="polite"`

---

## 11. PQC Layer Design Patterns

The `⚛ PQC Layer` tab follows all general design rules plus these specific conventions:

### 11.1 Algorithm Identity Badges

Every PQC operation surface MUST display both the algorithm name and NIST standard:

```tsx
// NIST standard badge
<InfoBadge label="NIST" value="FIPS 204" color="cyan" />
// Security level badge  
<InfoBadge label="Level" value="3 (128-bit PQ)" color="purple" />
// Algorithm name badge
<InfoBadge label="Algorithm" value="ML-DSA-65" color="purple" />
```

### 11.2 Step Numbering

Each interactive step gets a numbered circle matching the panel's accent color:

```tsx
// ML-DSA panel — cyan numbered steps
<span className="w-5 h-5 rounded-full bg-cyan-500/20 border border-cyan-500/40 text-cyan-400">
  1
</span>

// ML-KEM panel — purple numbered steps
<span className="w-5 h-5 rounded-full bg-purple-500/20 border border-purple-500/40 text-purple-400">
  1
</span>
```

### 11.3 Result States

| Result | Container | Icon | Text |
|---|---|---|---|
| `VALID ✓` / `MATCH ✓` | `bg-green-500/10 border-green-500/30` | `CheckCircle2` `text-green-400` | `text-green-300 font-bold` |
| `INVALID ✗` / mismatch | `bg-red-500/10 border-red-500/30` | `XCircle` `text-red-400` | `text-red-300 font-bold` |

### 11.4 Panel Switcher

Two full-width toggle buttons select between ML-DSA and ML-KEM panels. Active panel:
- ML-DSA: `bg-cyan-500/15 border-cyan-500/40 shadow-cyan-500/10`
- ML-KEM: `bg-purple-500/15 border-purple-500/40 shadow-purple-500/10`

### 11.5 Secret Key Display

Secret keys MUST always be masked by default with a toggle show/hide button (`Eye` / `EyeOff` icons). Display the mask as bullet dots (`•`) — never show the raw secret key without explicit user action.

### 11.6 Comparison Tables

Classical vs PQC comparison tables use:
- Highlighted active row: `bg-cyan-500/5` (DSA) or `bg-purple-500/5` (KEM) with `text-white font-medium`
- Classical rows: `text-slate-400`
- Monospace font for all algorithm names, sizes, and hex values

### 11.7 Educational Explainer Accordion

Every algorithm panel ends with a collapsible `AlgorithmExplainer` component:
- Collapsed: shows title with `Zap` icon + `ChevronDown`
- Expanded: `motion.div` with `height: 0 → auto` transition at 200ms
- Container: `border border-purple-500/20 bg-purple-500/5`
- Each item: `shrink-0 text-purple-400` icon + `text-xs text-slate-400` text
