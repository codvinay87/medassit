---
name: "MedQuick Clinical"
description: "Clean clinical mobile web design system for quick-commerce medicine ordering, area updates, and medical check-in."
---

## Overview

MedQuick Clinical is a calm, high-legibility mobile web design system built for urgent and everyday pharmacy needs. It pairs crisp white surfaces and high-contrast slate typography with a single clinical teal accent (`#0F766E`), reserving red (`#DC2626`) strictly for emergency actions and amber for warnings.

Every interactive control is sized for one-thumb reach (minimum 48px height), every status indicator pairs color with an explicit text label, and all timestamps are formatted in IST.

## Colors

The palette uses a pure white ground (`#FFFFFF`) with slate text (`#0F172A` and `#475569`) for maximum clinical clarity. Teal (`#0F766E`) anchors all primary actions and active navigation states. Semantic colors are strictly functional: red (`#DC2626`) appears only on emergency banners and ambulance triggers, amber marks warnings and advisories, and green confirms safe or delivered states.

- **Primary (`#0F766E`):** Primary actions, active tab indicators, and wallet highlights.
- **Surface & Text:** Pure white (`#FFFFFF`) ground, subtle slate containers (`#F8FAFC`, `#F1F5F9`), and dark slate text (`#0F172A`).
- **Emergency (`#DC2626`):** Reserved exclusively for emergency 112 banners and ambulance dispatch actions.
- **Warning & Success:** Amber and green paired with dark-on-tint container pairs for status pills and advisories.

```yaml
colors:
  primary: "#0F766E"
  on-primary: "#FFFFFF"
  primary-container: "#E8F3F0"
  on-primary-container: "#003733"
  secondary: "#475569"
  on-secondary: "#FFFFFF"
  secondary-container: "#F1F5F9"
  on-secondary-container: "#0F172A"
  surface: "#FFFFFF"
  surface-container-low: "#F8FAFC"
  surface-container: "#F1F5F9"
  surface-container-high: "#E2E8F0"
  on-surface: "#0F172A"
  on-surface-variant: "#475569"
  outline: "#CBD5E1"
  outline-variant: "#E2E8F0"
  error: "#DC2626"
  on-error: "#FFFFFF"
  error-container: "#FFEDEA"
  on-error-container: "#690005"
  warning: "#B45309"
  on-warning: "#FFFFFF"
  warning-container: "#FFEDE3"
  on-warning-container: "#4D2600"
  success: "#006D30"
  on-success: "#FFFFFF"
  success-container: "#DCFCE7"
  on-success-container: "#003916"
```

## Typography

**Inter** is used across all headings, body copy, and UI labels for crisp legibility on mobile screens, with **JetBrains Mono** for order numbers (`BLK-240117`), session codes (`MA-7F3K`), and tabular currency/IST timestamps. Body text defaults to `16px` (`body-md`) so prescriptions, prices, and medical instructions are effortless to read.

```yaml
typography:
  headline-lg:
    fontFamily: "Inter"
    fontSize: 28px
    fontWeight: 700
    lineHeight: 34px
    letterSpacing: -0.5px
  headline-md:
    fontFamily: "Inter"
    fontSize: 22px
    fontWeight: 700
    lineHeight: 28px
    letterSpacing: -0.25px
  title-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 600
    lineHeight: 24px
    letterSpacing: 0px
  title-md:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 22px
    letterSpacing: 0px
  body-lg:
    fontFamily: "Inter"
    fontSize: 18px
    fontWeight: 400
    lineHeight: 26px
    letterSpacing: 0px
  body-md:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 400
    lineHeight: 24px
    letterSpacing: 0px
  body-sm:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 400
    lineHeight: 20px
    letterSpacing: 0px
  label-lg:
    fontFamily: "Inter"
    fontSize: 16px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
  label-md:
    fontFamily: "Inter"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 18px
    letterSpacing: 0px
  label-sm:
    fontFamily: "Inter"
    fontSize: 12px
    fontWeight: 500
    lineHeight: 16px
    letterSpacing: 0.1px
  mono-md:
    fontFamily: "JetBrains Mono"
    fontSize: 14px
    fontWeight: 600
    lineHeight: 20px
    letterSpacing: 0px
```

## Layout & Spacing

Mobile-first single-column fluid layout (`390px` viewport) built on a strict **8px spacing grid** (with a `4px` micro-step). Page gutters are `16px`, card internal padding is `16px`, and primary touch targets maintain at least `48px` height (`touch-target`) for comfortable one-thumb reach.

```yaml
spacing:
  xs: 4px
  sm: 8px
  md: 16px
  lg: 24px
  xl: 32px
  2xl: 48px
```

## Elevation & Depth

Clean, flat clinical surfaces separated by `1px` `outline-variant` borders and subtle tonal shifts (`surface` -> `surface-container-low` -> `surface-container`). No heavy drop shadows or frosted-glass blurs; only sticky bottom cart sheets and tab bars use a crisp top hairline border and subtle surface contrast.

## Shapes

Measured, approachable clinical radii: `8px` (`DEFAULT`) for inputs and small cards, `12px` (`md`) for buttons and medicine cards, `16px` (`lg`) for sheets and auth containers, and `9999px` (`full`) for status pills and wallet chips.

```yaml
rounded:
  sm: 4px
  DEFAULT: 8px
  md: 12px
  lg: 16px
  xl: 24px
  full: 9999px
```

## Motion & Micro-interaction

Motion is immediate and purposeful. Button presses settle in `100ms`, bottom sheets slide in smoothly over `200ms`, and the Refresh button icon spins continuously only while fetching updates.

```yaml
motion:
  state-change:
    duration: 100ms
    delay: 0ms
    timingFunction: ease-out
  surface-enter:
    duration: 200ms
    delay: 0ms
    timingFunction: cubic-bezier(0.2, 0, 0, 1)
  surface-exit:
    duration: 150ms
    delay: 0ms
    timingFunction: cubic-bezier(0.3, 0, 1, 1)
```

## Voice & Content Strategy

- **Tone:** Calm, clear, reassuring, and direct. No marketing fluff.
- **Capitalisation:** Sentence case across all headings, buttons, and status labels.
- **Terminology:** Always use "Wallet", "Place order", "Pay from wallet", "Refresh", and "Medical support".
- **Status & Time:** Every coloured status badge includes a clear text label. All timestamps are displayed in IST (e.g., `Updated 3:42 PM IST`).
- **Currency:** Indian Rupee symbol `₹` with two decimal places for wallet balances and totals (e.g., `₹1,000.00`).

## Components

Component implementations live as individual HTML sticker sheet files in
`components/`. Each file contains the canonical, styled HTML components with
`<!-- COMPONENT: name -->` comment markers. Read each file before use.

- **Badge** → `@components/badge.html` — `badge-numeric`, `badge-dot`
- **Banner** → `@components/banner.html` — `banner-info`, `banner-with-action`, `banner-dismissible`
- **Button** → `@components/button.html` — `button-primary`, `button-icon`, `button-with-icon`
- **Card** → `@components/card.html` — `card-elevated`, `card-action`, `card-interactive`, `card-interactive-2`
- **Input Field** → `@components/input-field.html` — `input-field-text`, `input-field-icon`
