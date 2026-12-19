# UniFi Access for Home Assistant — advanced edition

Doors, locks, readers, guest passes and users of your [UniFi Access](https://ui.com/door-access) system, in Home Assistant. Everything runs locally against your controller — no cloud, no polling delay.

> A fork of [imhotep/hass-unifi-access](https://github.com/imhotep/hass-unifi-access) (Apache 2.0) with per-reader controls, guest passes, an access log with camera snapshots, and full user management — each with a ready-made dashboard card.

---

## What you get

### Manage users without opening the UniFi app

Create people, hand out PIN codes, teach them an NFC card at any reader, decide which doors they may open, deactivate or delete. Guests and users live in one card with two tabs.

<p>
  <img src="screenshots/Management-Card-Users.png" alt="Management card listing users with their PIN and NFC status" width="420">
  <img src="screenshots/Management-Card-User-Detail.png" alt="A user expanded, showing name fields, access policies and actions" width="420">
</p>

*Left: who exists, what they hold, and whether it is a local or a cloud account. Right: a user opened for editing — nothing is sent until you press Save.*

→ [User management in detail](#user-management)

### Time-limited guest passes

A PIN or QR code that works from Tuesday 13:00 to 15:00 and then stops. Extend it, revoke it, or let it expire.

<img src="screenshots/Guest-Card.png" alt="Guest pass card listing active, revoked and arrived passes" width="460">

*Each pass shows its doors, credential types, validity — and turns green with the arrival time the moment it is first used.*

→ [Guest passes in detail](#guest-passes)

### See who came, when, and how

A merged access log across all doors: person, direction, method, reader, result. Readers with a camera add the snapshot — for granted **and denied** attempts, so a wrong PIN at 3 a.m. comes with a face.

<p>
  <img src="screenshots/Last-Access-Card-Overview.png" alt="Last-access card listing recent accesses and a denied attempt" width="420">
  <img src="screenshots/Doorbell-Ring-With-Recipients.png" alt="A doorbell ring expanded, showing who it was meant for and the camera snapshot" width="420">
</p>

*Left: the log, including doorbell rings and denied attempts. Right: a ring expanded — who it was meant for, and what the camera saw.*

→ [Access log in detail](#access-log)

### Switch unlock methods on and off

Face unlock, NFC, PIN, QR, mobile, hand wave — per reader, from an automation or a dashboard. Only the methods a device actually supports appear.

<img src="screenshots/Control-Entitys-Intercom_ReaderPro.png" alt="Per-reader controls for face unlock, NFC, PIN, QR and more" width="380">

→ [Access method controls in detail](#access-method-controls)

### A popup wherever you are

When it rings, a popup with the camera picture and a door-release button appears on **whichever page you are on** — not only on the one dashboard that holds a card. Configurable per door, per event kind, and per person.

→ [Popup in detail](#popup-on-door-events)

### And also

- **🔔 Ring the doorbell from Home Assistant** — announce a delivery, call a specific room
- **🚪 Garage door / gate** — expose a UGT door as a `cover` instead of a lock, with proper open/close/stop where the wiring allows it
- **🔒 Door lock rules** — keep locked, keep unlocked, or unlocked for the next 20 minutes
- **🚨 Evacuation and lockdown** switches for all doors at once

All three dashboard cards ship **inside the integration** and register themselves — no Lovelace resource to add by hand. They speak German, English, Italian, Dutch and Chinese, following your Home Assistant language.

---

## Will it work with my setup?

**Supported hardware**

| | |
| --- | --- |
| UniFi Access Hub | UAH · UAH-DOOR · UAH-Ent |
| Intercom | UA-Intercom · UA-G3-Intercom |
| Readers | UA-Ultra · UA-G2-* · UA-Hub-Door-Mini |
| Gate | UGT (Unifi Gate Hub) |

**Requirements**

- UniFi Access **1.9.1+** for the basics; **3.3.10+** for reader controls and QR guest passes; **4.0.10+** to trigger a doorbell
- **Websocket mode** (the default) for events, the access log and reader controls
- Camera feeds are **not** offered by the API and are therefore not supported

> **UniFi Identity Enterprise is not supported.** Ubiquiti switches off the local developer API when Access is upgraded to Identity Enterprise, and this integration works exclusively through it. The free UniFi Identity is unaffected.

Undecided between this and the [core UniFi Access integration](#core-integration-vs-this-one)? The core one is the more official, reviewed choice; this one exists for the features listed above, which do not fit core's architectural rules.

---

## Installation

**Via the Marketplace** (Home Assistant 2026.11 and newer) — open **Settings → Marketplace**, choose **Add from link** and enter `Si-Al-Ri/hass-unifi-access-advanced`. Adding a repository this way needs the Marketplace connected to GitHub; it then checks for new versions every 48 hours. Install and restart Home Assistant.

**Via HACS** (Home Assistant 2026.10 and older) — add `https://github.com/Si-Al-Ri/hass-unifi-access-advanced` as a custom repository, then install and restart.

**Manually** — copy `custom_components/unifi_access` into your `config/custom_components` folder and restart.

## Setting up

**1 · Create an API token** at `http(s)://<your-console>/access/settings/system`.

Pick **all permissions** — at the very least *Space*, *Device* and *System Log*. [User management](#user-management) additionally needs *User* and *Credential*; nothing else does.

**2 · Add the integration** under **Settings → Devices & Services → Add integration → Unifi Access**.

| Field | Note |
| --- | --- |
| Host | Controller IP or hostname (`unifi`, `UDMPRO`, …). No port, no scheme. |
| API token | The one you just created |
| Verify SSL certificate | Only with a valid certificate, e.g. behind a reverse proxy. Otherwise leave it off. |
| Use polling | Only for UniFi Access below 1.90. Leaving it off gives instant updates and more features. |

**3 · Optionally enable user management** under **⋮ → Configure** on the integration card. It is off by default — see the warning in [User management](#user-management).

## Adding the cards

Add a card to a dashboard and pick it from the list, or paste the YAML:

| Card | Type |
| --- | --- |
| Users and guests | `custom:unifi-access-management-card` |
| Guest passes only | `custom:unifi-access-guest-card` |
| Access log | `custom:unifi-access-last-access-card` |

The management and access-log cards have a **visual editor** — every option is a form field, no YAML needed.

## What you get per door

- **Lock** — unlock or open. Locking is not supported by the UniFi API and only logs a warning.
- **Binary sensors** — door position (always *closed* without a DPS device) and doorbell pressed
- **Events** — `Door Event` and `Doorbell Press` (websocket mode only), see [Events](#events)
- **Last Access sensor** — timestamp plus who/how/where, with a rolling history
- **Image** — thumbnail of the last access
- **Door lock rule** select, interval number and two sensors — [see below](#door-lock-rules)

Per reader you additionally get the [access-method switches and selects](#access-method-controls), and an *All Doors* device carries the evacuation and lockdown switches.

---

# In detail

## User management

Create UniFi Access users, give them a PIN or an NFC card, decide which doors they may open, and deactivate or delete them again.

> **⚠️ Switched off by default, and for good reason.** These actions can grant somebody access to a door. They are only registered once you enable them for the config entry under **Settings → Devices & Services → UniFi Access → Configure**. Home Assistant cannot restrict an action to admin users, so the only real boundary is *which dashboard the card sits on and who may see it*. Put it somewhere the wrong people cannot reach.

The API token needs the **User** and **Credential** permissions for this; the rest of the integration does not.

### The management card

`custom:unifi-access-management-card` puts users and guest passes into one card with two tabs. The guests tab is the existing [guest-pass card](#guest-passes) embedded as-is, so nothing about guest passes changes.

```yaml
type: custom:unifi-access-management-card
tabs: [users, guests]     # which tabs, in which order — the first one opens
default_tab: users        # optional: open a tab other than the first
users:
  allow_create: true
  allow_delete: false     # deleting is opt-in
  allow_pin: true
  allow_nfc: true
  show_policies: true
guests: {}                # passed through to the guest-pass card
```

The visual editor offers the tab combinations as one setting — *Users, guests* / *Guests, users* / *Users only* / *Guests only* — so which tabs exist and in which order they sit is a single decision. Configure just one and the tab bar disappears; the card then simply is a users card or a guests card.

The per-action switches decide what this particular dashboard may do: a card on a shared dashboard can list users without being able to change anything. **Deleting is off by default** and has to be enabled deliberately.

Each user carries a small icon showing what kind of account it is: **local** (`mdi:lan-connect`) for a UniFi OS account with a user name, **cloud** (`mdi:cloud-outline`) for one identified by its mail address. The user name itself never leaves the controller — it is a login.

### Editing a user

<img src="screenshots/Management-Card-New-User.png" alt="The new-user form with name fields and access policies" width="440">

Expanding a user opens their first name, last name and mail address alongside the access-policy checkboxes. **Nothing is sent until you press Save** — and the Save button only appears once something actually changed. On a wall-mounted tablet a stray tap can otherwise alter somebody's access without anyone noticing.

Collapsing the row discards unsaved changes, and a background refresh never overwrites them.

### PIN codes

A PIN can be **generated** or typed in yourself. Generating is the better default: the controller issues a code of exactly the length your readers expect.

That length matters more than it looks. **The API validates nothing at all** — it happily accepts a four-digit PIN on a system configured for six, and that PIN then simply never works at the door. The integration therefore checks the length itself (measured from a generated code), and rejects PINs that are one repeated digit or a run like `123456`.

A PIN is shown **once**, right after it is set. UniFi stores only a hash, so no card and no API call can ever display it again.

### NFC cards

Learning a card works the way you would expect from HA tags — except at the reader instead of the phone:

1. Pick the user, press **Learn card**, choose a reader
2. Hold the card against that reader
3. It is assigned, and the card confirms it

Any reader that reports the ability works — intercom, G2 Pro, G2 Mini, whichever. The list only offers readers that actually can.

> **⚠️ The reader is out of service while it waits.** It blinks and grants nobody access until the enrollment ends. It is released automatically after a minute, by a **Cancel** button, and — should Home Assistant restart mid-enrollment — on the next start. Still: don't do this at your front door at lunchtime.

If the card already belongs to someone else, the card says so **by name** and refuses. Moving a card to a new owner is possible, but only through an explicit confirmation.

> **What does not work: enrolling via the phone.** The Home Assistant Companion app does not read a card's hardware UID — it reads a Home Assistant URL that it wrote to the tag itself. UniFi cards cannot be written that way, so the phone never learns a usable identifier. This is a [long-standing HA limitation](https://github.com/home-assistant/architecture/issues/489), not something the integration can work around.

### Access policies

The checkboxes in a user's row show the policies assigned **directly to that user**.

Policies a user inherits from a **user group** are deliberately not shown. The per-user assignment cannot remove them, so a checkbox for them would offer a change that silently does nothing. Manage those in the UniFi console.

### Deleting a user

Deleting is deliberately two steps: **deactivate**, then **delete**. That is the controller's own rule — it refuses to delete an active user, and only answers with a bare "Server system error" when you try. Deactivating is the reversible everyday case anyway: credentials stay, but no door opens.

### Actions

| Action | Purpose |
| --- | --- |
| `list_users` | Everything the card needs in one call — users, policies, readers, PIN length |
| `create_user` / `update_user` / `delete_user` | Manage the user record |
| `set_user_status` | Activate or deactivate |
| `set_user_pin` / `remove_user_pin` | PIN codes; returns the new PIN |
| `set_access_policies` | Which doors, and when |
| `start_nfc_enrollment` / `cancel_nfc_enrollment` | Learn a card at a reader |
| `remove_nfc_card` | Unassign a card |

A diagnostic sensor **NFC Enrollment** follows the state (`idle`, `waiting`, `assigned`, `conflict`, `timeout`, `failed`, `cancelled`), so an automation can react — for example a push notification to your phone once a card has been learned.

---

## Guest passes

Create time-limited visitor passes (PIN and/or QR) without sharing your main credentials. A pass can cover one door or several, and can be extended or revoked at any time.

<p>
  <img src="screenshots/Create-New-Guest-Menu.png" alt="Create-guest-pass form" width="360">
  <img src="screenshots/Guest-QR_PIN-View.png" alt="Expanded pass showing PIN and QR code" width="300">
</p>

*Left: the create form — name, doors, validity window, PIN/QR. Right: an active pass expanded to show its PIN and QR code.*

Add the card with:

```yaml
type: custom:unifi-access-guest-card
```

<img src="screenshots/Guest-Extend_Revoke-Function.png" alt="Extend and revoke actions on a pass" width="440">

*Tap a pass to extend, revoke or delete it; credentials are hidden once a pass is no longer active.*

**Revoke vs. delete:** revoking disables the PIN/QR immediately but keeps the pass in the list (shown as revoked), so you can reactivate it later with *Extend*. Deleting removes it from UniFi Access for good — useful for clearing out old passes that have piled up.

### Passes that only exist in UniFi

The guest list is built from a local registry, because the controller cannot say which door a visitor belongs to and hands out the PIN only once, at the moment it is created. That registry holds those PINs in plain text, so it is deleted together with the config entry — which is why guests disappear after a reinstallation while the passes are still live in the controller.

Such visitors now appear as ordinary guest rows, with an empty door and no PIN: that emptiness is the signal. Expand one and two icons sit in the middle — a check mark takes it over, a cross deletes it after a confirmation.

Taking one over opens the familiar form with the name filled in and editable, doors and credentials empty, and the validity window starting now. The old window is deliberately not reused: the controller rejects an update that lies entirely in the past, which is exactly the case for an expired pass. The original PIN and the original door cannot be restored — the API does not reveal either.

**Actions** (domain `unifi_access`):

- `create_guest_pass` — `name`, `door_id` (one id or a list), `valid_from`, `valid_until`, `credentials` (`pin`, `qr` or both). Returns the generated **PIN in plaintext** and/or the **QR code image**.
- `adopt_guest_pass` — `visitor_id`, plus the same fields as `create_guest_pass` (takes a controller-only visitor into Home Assistant and issues fresh credentials)
- `extend_guest_pass` — `visitor_id`, `valid_from`, `valid_until` (reactivate / prolong an existing pass, keeping its PIN/QR)
- `revoke_guest_pass` — `visitor_id` (disables the pass; it stays listed as revoked)
- `delete_guest_pass` — `visitor_id` (**permanently** removes the pass — cannot be undone)
- `list_guest_passes` — returns the available doors and all passes

Requirements: API token with `edit:visitor` + `view:credential` permissions; QR passes need UniFi Access **3.3.10 or later**.

---

## Access log

For each door (websocket mode only) a `Last Access` sensor exposes the most recent access: the timestamp as its state, plus `actor`, `method`, `direction`, `result` and `reader` attributes, and a rolling `events` history.

<img src="screenshots/Last-Acces-Detail-View.png" alt="Access log with an entry expanded" width="440">

*An entry expanded: time, person, direction, method, reader, door and result.*

Add the card with:

```yaml
type: custom:unifi-access-last-access-card
max_logs: 5               # number of entries to show (default 5)
# doorbell_title: with_guard  # name the recipient in the heading
# show_guard_detail: false    # hide the "Ringing for" detail row
# doorbell_guards:            # only rings meant for these people
#   - <unifi user id>
# entities:                   # optional — restrict to specific sensors
#   - sensor.front_door_last_access
```

### Camera snapshots

<img src="screenshots/Last-Access-Detail-With-Picture.png" alt="Expanded access entry showing the captured snapshot" width="440">

Readers and intercoms with a camera capture a snapshot at the moment of the event. Expanding an entry shows it as a **Picture** row; clicking the thumbnail opens it full size. This works for granted accesses, **denied attempts** and doorbell rings alike.

There is **nothing to configure**. Snapshots are kept as a ring buffer of the 25 most recent events **per door** — the same bound as the card's history, so every entry the card can display still has its image at any `max_logs` value, and older images are deleted automatically. They survive a restart and are removed with the integration.

Images are stored as files under `.storage/`, never in state attributes, so the recorder database stays small. They are served through an authenticated endpoint — unlike `config/www/`, they are **not** reachable without a Home Assistant login.

> Doors whose reader has no camera simply show no Picture row.

### Who the ring was for

An intercom reports which users a ring notifies. The integration resolves them to names, so the card can show **who was rung for** — and, more usefully, show **only the rings meant for one person**.

That last part is what makes a personal dashboard work: a screen at the reception can list every ring, while a screen at someone's desk lists only theirs. Accesses are never filtered — they have an actor and are not meant "for" anyone.

| Option | Effect |
| --- | --- |
| `doorbell_title: with_guard` | Heading becomes *"Someone rang for Jane Doe"* instead of *"Someone rang the doorbell"* |
| `show_guard_detail: false` | Hides the *Ringing for* row in the expanded view — useful on a screen others can see |
| `doorbell_guards: [<id>, …]` | Lists only rings meant for these people |

In the visual editor the people are offered by name. The list is the door's actual recipients, which the controller reports over the websocket — so it needs no extra API permission, and someone deleted in UniFi Access drops out of the list on their own.

> **⚠️ A recipient needs an Access admin role.** UniFi only reports a ring to the API when the person it is meant for holds an admin role in Access — the lowest one, **View Only**, is enough. Without it the controller stays silent: no event, no card entry, no name. The person can still use the app completely normally, accept the call, see the video and open the door — the ring just never reaches Home Assistant.
>
> This is how Ubiquiti's API behaves and nothing the integration can work around. Grant the role in the UniFi console under **Admins → *person* → Access**.

> **First ring after installing:** the name is looked up *after* the ring, so a doorbell is never delayed by an API call. Until the controller has sent its first guard list, a ring can therefore still read *"Someone rang the doorbell"*; from then on the names are known and kept across restarts.
>
> A ring the controller cannot attribute stays visible even when a filter is set — hiding what cannot be checked would silently drop events.

---

## Access method controls

For every reader / intercom the controller reports, this integration creates entities to enable or disable each unlock method. Only the methods a device actually supports are created.

**Switches** (per reader):

| Entity | Method |
| --- | --- |
| `Face Unlock` | Biometric face unlock |
| `NFC Card` | NFC / UA card |
| `PIN` | PIN code on the keypad |
| `QR Code` | QR code |
| `Mobile Button` | UniFi Identity app button |
| `Mobile Tap` | Bluetooth tap-to-unlock |
| `Hand Wave` | Wave-to-unlock gesture |
| `Touch Pass` | Apple/Google wallet pass |

**Selects** (per reader):

- `Face Anti-Spoofing` — mirrors the Face Unlock security slider: `Off (long range)`, `Off (medium range)`, `Medium (short range)`, `High (short range)`
- `PIN Keypad Layout` — `Standard` or `Randomized` (shuffled keypad)

Requires UniFi Access **3.3.10 or later** and websocket mode. Changes made in the UniFi Access app are picked up automatically.

> **Anti-spoofing while Face Unlock is off:** the level only takes effect when Face Unlock is enabled, and the controller reports a placeholder value while it is disabled. The integration remembers the configured level instead, so switching Face Unlock off overnight and on again keeps your security setting — across restarts too.

---

## Popup on door events

A popup that appears **wherever you happen to be** in Home Assistant — not only on the dashboard that happens to hold a card. It shows the camera snapshot, who rang or who came in, and up to four buttons of your choosing, for instance the door release.

This is the piece that normally takes a kiosk browser and a pile of automations loading dashboard URLs. Here it is a checkbox.

### Configured per door

**Settings → Devices & Services → UniFi Access → Configure → Popup on door events → *pick a door***

Everything belongs to one door, and deliberately so: on a site with several door hubs, a ring at one entrance has no business popping up on a tablet that belongs to another.

| Setting | |
| --- | --- |
| On a doorbell ring / denied access / granted access | Three independent switches |
| Only for these recipients | Rings only. Empty means every ring at this door. |
| Only show to these Home Assistant users | Empty means everyone. This is how a tablet shows only what belongs to its room. |
| Live camera instead of the snapshot | Optional. Empty means the picture the reader captured. |
| Buttons in the popup | Up to four entities — a lock is *opened* where the hardware allows it, otherwise unlocked |
| Close automatically after | 5 to 300 seconds |

The recipient filter applies to rings alone. A granted or denied access has an *actor*, not somebody it was meant for, so filtering it by person would be meaningless.

### Three things worth knowing

> **It cannot wake a sleeping screen.** The popup lives in the Home Assistant frontend: if the tablet's display is off or the app is closed, nothing happens. A screen-wake automation is still needed; what goes away is juggling dashboard URLs. For a locked phone, a push notification remains the right tool.

> **It works for restricted users too.** Home Assistant only lets an *administrator* subscribe to a custom event, so the popup travels as a state change of a per-door `Popup` event entity instead. That matters: a kiosk browser is usually signed in as a restricted user, and a bus event would never reach it.

> **It reads an undocumented part of the frontend** to reach Home Assistant's own state — every popup of this kind does. It is written defensively: if a future Home Assistant version changes that structure, the module does nothing at all rather than breaking your dashboard.

The snapshot travels a different path than the access record and can land a moment later, so the popup opens immediately and fills the picture in when it arrives. At a doorbell, a second matters more than a complete picture.

### Live video instead of the snapshot

Point the popup at a camera entity and it shows a **live stream** rather than the captured still. It uses Home Assistant's own player, so it picks **WebRTC** where the camera supports it and falls back to HLS otherwise — the same behaviour you get from a picture card.

Snapshot and stream start together. The snapshot fills the gap while the stream is still negotiating, and the live picture takes over the moment it actually has a frame; if it never gets one, the snapshot simply stays. When there is neither, the popup says so instead of showing an empty frame.

The stream is torn down the moment the popup closes, on every device that saw it.

## Trigger the doorbell

The `unifi_access.trigger_doorbell` action makes an intercom or reader ring, so Home Assistant can announce something at the door — for example when a delivery is expected, or to call a specific room from an automation.

The easiest way is to **pick the door or reader from the device list** in the UI (Developer tools → Actions, or the automation editor) — no IDs needed. Selecting several devices rings each of them.

```yaml
action: unifi_access.trigger_doorbell
data:
  device_id: <picked in the UI>
```

Options:

- `room_name` — optional intercom directory entry to call
- `cancel` — stop a doorbell that is still ringing instead of starting one

You can also address a door or device directly instead of using the picker:

```yaml
action: unifi_access.trigger_doorbell
data:
  door_id: <UniFi door id>     # an intercom is preferred when a door has several readers
  # device_id: <UniFi device id>
```

Requires UniFi Access **4.0.10 or later** and an API token with `edit:device` permission.

---

## Garage door / gate (UGT)

A **UGT** (Unifi Gate Hub) door can be modeled as a `cover` instead of a lock. An `Entity Type` select is created for UGT doors with the options `Lock (Door)` (default), `Garage Door` and `Gate`.

Switching to `Garage Door` or `Gate` replaces the lock entity with:

- a `cover` entity,
- a `Gate control mode` select (see below),
- `Opening Timeout` and `Closing Timeout` number helpers (used to infer travel state and expose an `obstruction_detected` attribute),
- a `Clear Obstruction` button.

The change is applied in place without reloading the whole integration.

### Gate control mode

How the gate is driven depends on how it is wired, and the API does not report which wiring is in use — so it is selected per door:

| Mode | Behaviour |
| --- | --- |
| `Momentary pulse` **(default)** | Sends the single unlock trigger every gate accepts. Open and close pulse the same trigger, and travel is inferred from the timeouts above. |
| `Three-button (open/close/stop)` | Sends the directional `open` / `close` / `stop` commands and adds a **stop** button to the cover. |

Only a UA Hub Gate wired for three-button mode honours the directional commands, which is why the momentary pulse remains the default: an existing installation keeps working exactly as before until the mode is changed.

### Door lock rules

Only applies to UAH. A select, a number and two sensors (current rule and end time) are created:

- **keep_lock** — locked indefinitely
- **keep_unlock** — unlocked indefinitely
- **custom** — unlocked for a given interval (set by the number, default 10 minutes)
- **reset** — clear all lock rules
- **lock_early** — lock the door if it is currently on an unlock schedule
- **lock_now** — lock it if it is on an unlock schedule *or* temporarily unlocked by a rule

### Evacuation / lockdown

The evacuation (unlock all doors) and lockdown (lock all doors) switches apply to all doors and gates and **will sound the alarm** no matter which configuration you have in your terminal settings. The status does not update (known issue).

---

## Events

In websocket mode each door gets two `event` entities.

### Doorbell Press

Event types: `unifi_access_doorbell_start`, `unifi_access_doorbell_stop`.

Attributes: `door_name`, `door_id`, `type`, and `guard_ids` — the intercom directory entries the ring notifies, present only when the controller reports them, so doors without an intercom are unaffected. `guard_names` resolves them where the names are known.

For hardware doorbells the integration may emit `unifi_access_doorbell_stop` automatically after a short delay if no explicit stop event arrives.

### Door Event

Event types: `unifi_access_entry`, `unifi_access_exit`, `unifi_access_access` (when the controller gives no clear direction).

Attributes: `door_name`, `door_id`, `actor`, `authentication`, `method`, `type`, `result` (`ACCESS`, `BLOCKED`, `INCOMPLETE`).

> Door events use an undocumented API. In September 2025 UniFi Access introduced bugs that are worked around here, but these events are still not 100 % reliable on every hub. For something more dependable, consider [Alarm Manager webhooks](https://github.com/imhotep/hass-unifi-access/issues/185#issuecomment-3895814140).

---

## Example automations

**Unlock a door on motion**

```yaml
alias: Unlock Front Gate when motion is detected in Entryway
triggers:
  - platform: state
    entity_id: binary_sensor.entryway_motion_detected
actions:
  - action: lock.unlock
    target:
      device_id: <your device>
mode: single
```

**Announce who opened a door**

```yaml
alias: Announce person having opened a Unifi door
triggers:
  - platform: event
    event_type:
      - unifi_access_entry
      - unifi_access_access
variables:
  actor: "{{ trigger.event.data.actor or 'Unknown' }}"
  door_name: "{{ trigger.event.data.door_name or 'Unknown' }}"
actions:
  - action: notify.mobile_app_my_phone
    data:
      title: Door opened
      message: "{{ actor }} has opened {{ door_name }}."
mode: single
```

**Disable Face Unlock at night**

```yaml
alias: Disable Face Unlock at night
triggers:
  - platform: time
    at: "22:00:00"
actions:
  - action: switch.turn_off
    target:
      entity_id: switch.front_door_face_unlock
mode: single
```

**Create a 3-hour PIN pass**

```yaml
action: unifi_access.create_guest_pass
data:
  name: Cleaner
  door_id: <your_door_id>
  valid_from: "{{ now() }}"
  valid_until: "{{ now() + timedelta(hours=3) }}"
  credentials: [pin]
```

---

## Limitations

- **Locking a door is not supported by the UniFi Access API.** You probably have automatic locking after a short delay configured anyway.
- **A doorbell ring only reaches the API when its recipient holds an Access admin role** ("View Only" suffices) — see [Who the ring was for](#who-the-ring-was-for).
- **Two-step authentication** for unlock modes is not exposed by the API and can only be changed in the UniFi console.
- **Camera feeds** are not offered by the API. Snapshots at the moment of an event are, and are used.
- **UniFi Identity Enterprise** disables the developer API entirely — the integration cannot work there.

## Core integration vs. this one

Home Assistant now ships a core UniFi Access integration. For most people it is the recommended starting point: it meets the Platinum quality requirements, its changes are reviewed by core maintainers, and it follows the Home Assistant entity model more strictly.

This fork will keep being maintained. It exists for people who need something core does not offer:

| | Core | This fork |
| --- | --- | --- |
| Door operations | Button entities / actions | `lock` entities (unlock and open; locking is unsupported by the API either way) |
| Auto-discovery | ✅ | ❌ |
| Per-reader unlock-method switches | ❌ | ✅ |
| Face anti-spoofing / PIN keypad layout | ❌ | ✅ |
| Guest passes + card | ❌ | ✅ |
| Access log + card, with camera snapshots | ❌ | ✅ |
| User management + card | ❌ | ✅ |

## Troubleshooting

**"Invalid API key"** — you have most likely created a UniFi *Protect* token. Access needs its own.

**The management card says user management is switched off** — enable it under **Settings → Devices & Services → UniFi Access → ⋮ → Configure**, and make sure the API token carries the *User* and *Credential* permissions.

**A card does not appear in the picker** — restart Home Assistant fully after updating; the cards register themselves once per start.

## Removing the integration

1. **Settings → Devices & Services → Unifi Access**
2. Three-dot menu (⋮) on the integration card → **Delete**
3. Restart Home Assistant
4. If you installed it through the Marketplace or HACS, you can remove the repository there afterwards

---

Feature requests and pull requests are welcome — [open an issue](https://github.com/Si-Al-Ri/hass-unifi-access-advanced/issues). Full version history in the [changelog](CHANGELOG.md).
