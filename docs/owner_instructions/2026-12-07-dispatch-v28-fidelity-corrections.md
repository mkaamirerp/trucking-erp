# Dispatch screen: V28 fidelity corrections (2026-12-06)

Verbatim:

I compared the actual Demo Dispatch screen against our V28 mockup. The general three-column layout is good, but several components are missing or have been changed.

**Design reference:**
`docs/load_trip/dispatch_mockup_v28_parser_fields.html`

**Business rules:**
`docs/load_trip/MASTER.md` — §0.2, §0.3, §0.4 and §0.5.

### 1. Driver cards — Left panel

The original expanded driver card has four information boxes:

- Truck / Trailer
- Location
- HOS Drive
- Available After

You replaced these with Truck, Trip, Phone and Email. Restore the original four boxes.

Also restore:
- Location and next appointment underneath the driver's name.
- Map, Phone, Email and Message icons.
- The four shortcut buttons: Location, Trip, Messages and Driver.
- Drag-and-drop instruction.
- Drivers tab link.

Phone and email already have their own icons. Do not use them to replace operational information.

Where data is unavailable, display a dash or appropriate unavailable indication. Where functionality is not connected, keep the control disabled.

### 2. Load cards — Middle panel

- Restore the compact Load header height and spacing.
- Restore the pickup appointment date and time in the collapsed Unassigned Load header.
- Preserve the assigned driver's name in the Assigned Load header.
- Display multi-pickup and multi-delivery indicators where applicable.
- Review the column widths so broker names and reference numbers are not unnecessarily truncated.
- Display CAD or USD alongside the broker rate and customer rate, according to MASTER §0.5. Do not guess missing currencies.
- Correct the duplicated trailer size formatting: "53 ft ft".

Use the latest V28 HTML for the exact header colours and styling.

### 3. Messages — Right panel

You removed almost the entire visual structure of the messaging component because the backend is not connected.

Restore the original structure:
- Conversation list.
- Unread count.
- Conversation history area.
- Quick-reply buttons.
- Message input and Send button.

Do not display fake messages or implement messaging functionality. Use an empty state and disabled controls until we connect the backend.

### 4. Top toolbar

- Restore the original Dispatch title styling.
- Remove unnecessary empty space above the toolbar.
- Preserve Search, A−, A+, Full Screen and New Load.

### 5. Important scope restriction

We are correcting the visual design, not building new operational workflows.

A missing backend is not a reason to remove or redesign an approved visual component.

We will wire the remaining buttons and functionality individually as we progress through the Dispatch chain.

Preserve all existing working functionality, including Create Load → Dispatch → Unassigned.

Open the original V28 HTML and Demo side by side in a browser. Compare every component before reporting completion.

Save this instruction verbatim, update the INDEX and deploy the visual corrections to Demo for my review.

Do not mark the design approved until I personally approve it.
