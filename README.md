# Unifi Access Custom Integration for Home Assistant

> This is a fork of [imhotep/hass-unifi-access](https://github.com/imhotep/hass-unifi-access) (Apache License 2.0) with additional features, including per-reader access-method controls, time-limited guest passes with a bundled Lovelace card, and a "last access" sensor and card with camera snapshots.

- This is a basic integration of [Unifi Access](https://ui.com/door-access) in [Home Assistant](https://homeassistant.io). 
- If you have Unifi Access set up with UID this will likely *NOT* work although some people have reported success using the free version of UID. 
- _Camera Feeds are currently not offered by the API and therefore **NOT** supported_.

# ✨ Advanced features

This is the **advanced** edition of the integration. In addition to doors, locks and events, it exposes controls and dashboards that the core and upstream integrations do not:

- **🔘 Per-reader access-method switches** — turn each unlock method on or off per reader, straight from Home Assistant (automations or dashboard): **Face Unlock**, **NFC Card**, **PIN**, **QR Code**, **Mobile Button**, **Mobile Tap**, **Hand Wave** and **Touch Pass**. Only the methods a device actually supports are shown.
- **🎚️ Face Anti-Spoofing** and **PIN Keypad Layout** selects — tune the Face Unlock security level and switch the PIN pad between standard and randomized layout.
- **🎟️ Time-limited guest passes** — create, extend and revoke visitor **PIN / QR** passes (single or multi-door) from Home Assistant, with a **bundled Lovelace card** that shows the PIN and QR code while the pass is active.
- **🕓 "Last Access" sensor + Lovelace card** — see who entered/left which door, with which method, and when, merged across all doors.
- **📸 Camera snapshots in the access log** — readers and intercoms with a camera capture the moment of the event; the picture appears right in the expanded entry, for granted **and denied** accesses as well as doorbell rings. Kept as a self-limiting ring buffer, served behind Home Assistant's authentication, nothing to configure.
- **🔔 Trigger the doorbell from Home Assistant** — make an intercom or reader ring on demand, optionally calling a specific intercom directory entry.
- **🚪 Garage door / gate mode (UGT)** — expose a UGT door as a `cover` (garage door or gate) instead of a lock, switchable per door.
- **👥 User management** — create users, hand out **PIN codes**, **learn NFC cards at any reader**, assign access policies, deactivate and delete — from a card with tabs for users and guests. Off by default, because it can grant door access.

All three dashboard cards are **bundled and auto-registered** (no manual Lovelace resource setup) and ship with built-in translations (`de`, `en`, `it`, `nl`, `zh-Hans`). Jump to [Access method controls](#access-method-controls-nfc-face-unlock-pin-qr-), [Guest passes](#guest-passes), [Last Access](#last-access) and [User management](#user-management) for details.

## Core integration vs. this HACS integration

Home Assistant now includes a core UniFi Access integration. For most users, the core integration is the recommended starting point.

The core integration has met Home Assistant's Platinum quality requirements and any changes to it are reviewed by Home Assistant core maintainers. This provides stronger long-term stability, consistency with Home Assistant architecture, and better alignment with the Home Assistant entity model.

This HACS integration will continue to be maintained for the foreseeable future. It exists for users who prefer its current behavior, need features that are not yet available in core, or want functionality that does not fit easily into the architectural rules required for Home Assistant core integrations.

In short:

Use the core integration if you want the most official, reviewed, and Home Assistant-native experience.
Use this HACS integration if you specifically need one of the differences listed below.

Current differences
The core integration uses button entities/actions for door operations. This follows Home Assistant's entity model more strictly, especially because the UniFi Access API does not currently support locking doors.
This HACS integration exposes doors as lock entities for convenience. You can unlock/open a door, but locking is unsupported by the UniFi Access API and will only log a warning.
The core integration supports auto-discovery. This HACS integration does not.
The core integration may require additional Home Assistant helpers/templates or automations for some workflows that this HACS integration exposes more directly.
This HACS integration exposes **per-reader access-method switches** (Face Unlock, NFC, PIN, QR, mobile, hand wave, touch pass) and Face-Anti-Spoofing / PIN-Keypad-Layout selects that are not available in core.
This HACS integration adds **time-limited guest passes** and a **"Last Access"** sensor, each with a bundled Lovelace dashboard card. The access card also shows the **camera snapshot** each event was captured with.

# Supported hardware
- Unifi Access Hub (UAH) :white_check_mark:
- Unifi Access Hub (UAH-DOOR) :white_check_mark:
- Unifi Access Intercom (UA-Intercom) :white_check_mark:
- Unifi Access G3 Intercom (UA-G3-Intercom) :white_check_mark:
- Unifi Access Hub Enterprise (UAH-Ent) :white_check_mark:
- Unifi Gate Hub (UGT) :white_check_mark:
- Unifi Access Ultra (UA-Ultra) :white_check_mark:
- Unifi Access Door Mini (UA-Hub-Door-Mini) :white_check_mark:

# Getting Unifi Access API Token
- Go to http(s)://{unifi_access_console}/access/settings/system
- Create a new token and pick all permissions (this is *IMPORTANT*). At the very least pick: Space, Device and System Log.
- [User management](#user-management) additionally needs the User and Credential permissions. Everything else works without them.

# Installation (HACS)
- You can just add this integration to HACS by searching for Unifi Access. If you can't find it, follow the steps below.

- Add this repository as a custom repository in HACS and install the integration.
- Restart Home Assistant
- Add new Integration -> Unifi Access
- Enter your Unifi Access controller IP or Hostname (default is `unifi` or `UDMPRO`). No need to enter port or scheme
- Enter your API Token that you generated in Unifi Access
- Select `Verify SSL certificate` only if you have a valid SSL certificate. For example: If your Unifi Access API server is behind a reverse proxy. Selecting this will fail otherwise.
- Select `Use polling` if your Unifi Access version is < 1.90. Default is to use websockets for instantaneous updates and more features.
- It should find all of your doors and add the following entities for each one
    - Door Position Sensor (binary_sensor). If you don't have one connected, it will always be **off** (closed).
    - Doorbell Pressed (binary_sensor). Requires **Unifi Access Reader Pro G1/G2** otherwise always **off**. Only appears when **Use polling** is not selected!
    - Door Lock (lock). You can unlock or open a door, but locking is unsupported and only logs a warning.
    - Event entities (`event`): Door Event and Doorbell Press. These are only created when `Use polling` is not selected.
    - `Last Access` sensor (websocket mode) — see [Last Access](#last-access).
    - Per-reader **access-method switches and selects** (Face Unlock, NFC, PIN, QR, …) — see [Access method controls](#access-method-controls-nfc-face-unlock-pin-qr-).
- **Guest pass** actions and the two **bundled dashboard cards** are also available — see [✨ Advanced features](#-advanced-features).


# Installation (manual)
- Clone this repository
- Copy the `custom_components/unifi_access` to your `config/custom_components` folder in Home Assistant.
- Restart Home Assistant
- Add new Integration -> Unifi Access
- Enter your Unifi Access controller IP or Hostname (default is `unifi` or `UDMPRO`). No need to enter port
- Enter your API Token that you generated in Unifi Access
- Select `Verify SSL certificate` only if you have a valid SSL certificate. For example: If your Unifi Access API server is behind a reverse proxy. Selecting this will fail otherwise.
- Select `Use polling` if your Unifi Access version is < 1.90. Default is to use websockets for instantaneous updates and more features.
- It should find all of your doors and add the following entities for each one
    - Door Position Sensor (binary_sensor). If you don't have one connected, it will always be **off** (closed).
    - Doorbell Pressed (binary_sensor). Requires **Unifi Access Reader Pro G1/G2** otherwise always **off**. Only appears when **Use polling** is not selected!
    - Door Lock (lock). You can unlock or open a door, but locking is unsupported and only logs a warning.
    - Event entities (`event`): Door Event and Doorbell Press. These are only created when `Use polling` is not selected.
    - `Last Access` sensor (websocket mode) — see [Last Access](#last-access).
    - Per-reader **access-method switches and selects** (Face Unlock, NFC, PIN, QR, …) — see [Access method controls](#access-method-controls-nfc-face-unlock-pin-qr-).
- **Guest pass** actions and the two **bundled dashboard cards** are also available — see [✨ Advanced features](#-advanced-features).

# Events
When websocket mode is enabled (`Use polling` is **not** selected), this integration creates two Home Assistant `event` entities for each door:

- `Door Event`
- `Doorbell Press`

## Doorbell Press
One `Doorbell Press` entity is created per door. It updates when the integration receives a doorbell start or stop event.

### Event types
- `unifi_access_doorbell_start`
- `unifi_access_doorbell_stop`

### Event metadata
- `door_name`
- `door_id`
- `type`
- `guard_ids` — IDs of the intercom directory entry that was rung. **UA-Intercom only**, and only present when the controller reports one, so doors without an intercom are unaffected. Cross-reference with the UniFi Access Users API to resolve them to names.

For hardware doorbells, the integration may emit `unifi_access_doorbell_stop` automatically after a short delay if no explicit stop event is received.

## Door Event
One `Door Event` entity is created per door. It updates whenever the integration receives an access event for that door.

### Event types
- `unifi_access_entry`
- `unifi_access_exit`
- `unifi_access_access` (generic access event when the controller does not provide a clear entry/exit direction)

### Event metadata
- `door_name`
- `door_id`
- `actor` # the user tied to the event, when available
- `authentication` # authentication source reported by the controller
- `method` # opened method, when provided by the controller
- `type`
- `result` # examples: `ACCESS`, `BLOCKED`, `INCOMPLETE`

#### Warning regarding Door Events
Door events are using an undocumented API. Sadly, in September 2025, the Unifi Access API introduced some bugs that we have worked around but these events are still not 100% reliable depending on your hub. I recommend using the [Alarm Manager webhooks](https://github.com/imhotep/hass-unifi-access/issues/185#issuecomment-3895814140) if you need a more reliable way to automate based on door events.

### Evacuation/Lockdown
The evacuation (unlock all doors) and lockdown (lock all doors) switches apply to all doors and gates and **will sound the alarm** no matter which configuration you currently have in your terminal settings. The status will not update currently (known issue).

### Thumbnail 
A thumbnail of when the door is last accessed/locked/unlocked.

### Door lock rules (only applies to UAH)
The following entities will be created: `input_select`, `input_number` and 2 `sensor` entities (end time and current rule).
You are able to select one of the following rules via the `input_select`:
- **keep_lock**: door is locked indefinitely
- **keep_unlock**: door is unlocked indefinitely
- **custom**: door is unlocked for a given interval (use the input_number to define how long. Default is 10 minutes).
- **reset**: clear all lock rules
- **lock_early**: locks the door if it's currently on an unlock schedule.
- **lock_now**: locks the door if it's currently on an unlock schedule OR if it's unlocked temporarily via a locking rule.

# Access method controls (NFC, Face Unlock, PIN, QR, …)

For every reader / intercom the controller reports, this integration creates entities to enable or disable each unlock method directly from Home Assistant — no need to open the UniFi Access app. Only the methods a device actually supports are created.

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

- `Face Anti-Spoofing` — mirrors the Face Unlock security slider: `Off (long range)`, `Off (medium range)`, `Medium (short range)`, `High (short range)`.
- `PIN Keypad Layout` — `Standard` or `Randomized` (shuffled keypad).

Requirements: UniFi Access **3.3.10 or later**, websocket mode (i.e. `Use polling` **not** selected). Changes made in the UniFi Access app are picked up automatically.

> **Anti-spoofing while Face Unlock is off:** the level only takes effect when Face Unlock is enabled, and the controller reports a placeholder value while it is disabled. The integration remembers the configured level instead, so switching Face Unlock off (as in the example below) and on again keeps your security setting — across restarts too.

<img src="screenshots/Control-Entitys-Intercom_ReaderPro.png" alt="Access-method control entities for an Intercom / Reader Pro" width="420">

*Per-reader controls: Face Unlock, Anti-Spoofing level, Mobile Button/Tap, NFC, PIN, PIN keypad layout and QR code.*

### Example: disable Face Unlock at night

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

# Guest passes

Create time-limited visitor passes (PIN and/or QR) from Home Assistant without sharing your main credentials. Passes can cover a single door or several doors, and can be extended or revoked at any time.

<img src="screenshots/Guest-Card.png" alt="Guest pass card listing active, revoked and arrived passes" width="460">

*The guest pass card: each pass shows its doors, credential types, validity or arrival time, and status.*

**Actions** (domain `unifi_access`):

- `create_guest_pass` — `name`, `door_id` (one id or a list), `valid_from`, `valid_until`, `credentials` (`pin`, `qr` or both). Returns the generated **PIN in plaintext** and/or the **QR code image**.
- `extend_guest_pass` — `visitor_id`, `valid_from`, `valid_until` (reactivate / prolong an existing pass, keeping its PIN/QR).
- `revoke_guest_pass` — `visitor_id` (disables the pass; it stays listed as revoked).
- `delete_guest_pass` — `visitor_id` (**permanently** removes the pass from UniFi Access and the card — cannot be undone).
- `list_guest_passes` — returns the available doors and all passes.

### Bundled Lovelace card

Add the card `custom:unifi-access-guest-card` to a dashboard to create, view, extend, revoke and delete passes from a UI. It shows the **PIN and QR code while a pass is active**, offers a multi-door checklist, and updates itself when a guest arrives.

```yaml
type: custom:unifi-access-guest-card
```

<p>
  <img src="screenshots/Create-New-Guest-Menu.png" alt="Create-guest-pass form" width="360">
  <img src="screenshots/Guest-QR_PIN-View.png" alt="Expanded pass showing PIN and QR code" width="300">
</p>

*Left: the create form (name, doors, validity window, PIN/QR). Right: an active pass expanded to show its PIN and QR code.*

<img src="screenshots/Guest-Extend_Revoke-Function.png" alt="Extend and revoke actions on a pass" width="440">

*Tap a pass to extend, revoke or delete it; credentials are hidden once a pass is no longer active.*

**Revoke vs. delete:** revoking disables the PIN/QR immediately but keeps the pass in the list (shown as revoked), so you can reactivate it later with *Extend*. Deleting removes it from UniFi Access for good — useful for clearing out old passes that have piled up.

Requirements: API token with `edit:visitor` + `view:credential` permissions; QR passes need UniFi Access **3.3.10 or later**.

### Example: create a 3-hour PIN pass

```yaml
action: unifi_access.create_guest_pass
data:
  name: Cleaner
  door_id: <your_door_id>
  valid_from: "{{ now() }}"
  valid_until: "{{ now() + timedelta(hours=3) }}"
  credentials: [pin]
```

# Last Access

For each door (websocket mode only) a `Last Access` sensor exposes the most recent access: the timestamp as its state, plus `actor`, `method`, `direction`, `result` and `reader` attributes, and a rolling `events` history of the most recent accesses.

### Bundled Lovelace card

Add `custom:unifi-access-last-access-card` to a dashboard to see recent accesses across all doors — who, direction, method, reader and time — with an expandable detail view. Doorbell rings appear as their own entries.

The card has a **visual editor** — add it from the dashboard's card picker and every option below is a form field, no YAML needed.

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

<p>
  <img src="screenshots/Last-Access-Card-Overview.png" alt="Last-access card overview" width="440">
  <img src="screenshots/Last-Acces-Detail-View.png" alt="Last-access card with an entry expanded" width="440">
</p>

*Left: recent accesses across all doors, including doorbell rings and denied attempts. Right: an entry expanded to show time, person, direction, method, reader, door and result.*

### Camera snapshots

Readers and intercoms with a camera capture a snapshot at the moment of the event. Expanding an entry shows it as a **Picture** row; clicking the thumbnail opens it full size. This works for granted accesses, **denied attempts** and doorbell rings alike — so a wrong PIN at 3 a.m. comes with a face.

<p>
  <img src="screenshots/Last-Access-Detail-With-Picture.png" alt="Expanded access entry showing the captured snapshot" width="440">
</p>

There is **nothing to configure**. Snapshots are kept as a ring buffer of the 25 most recent events **per door** — the same bound as the card's history, so every entry the card can display still has its image at any `max_logs` value, and older images are deleted automatically. They survive a Home Assistant restart and are removed with the integration.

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

# Trigger the doorbell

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

# Garage door / gate (UGT)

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

Only a UA Hub Gate wired for three-button mode honours the directional commands, which is why the momentary pulse remains the default: an existing installation keeps working exactly as before until the mode is changed. If your gate is wired for three buttons, select the second mode to gain proper directional control and the ability to stop it mid-travel.

# Example automations

## Unlock door

```yaml
alias: Unlock Front Gate when motion is detected in Entryway
description: ""
trigger:
  - platform: state
    entity_id:
      - binary_sensor.entryway_motion_detected
condition: []
action:
  - service: lock.unlock
    data: {}
    target:
      device_id: xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
mode: single
```

## Use event as automation trigger

Listen to Unifi Access events and use the event data to send a notification whenever someone accesses a door.

```yaml
alias: Announce person having opened a Unifi door
description: ""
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
# API Limitations
The Unifi Access API does *NOT* support door locking at the moment. You probably already have it set to automatically lock after a small delay anyway.

A doorbell ring is only reported to the API when the person it is meant for holds an admin role in Access (**View Only** suffices). Rings for anyone else never leave the controller — see [Who the ring was for](#who-the-ring-was-for).

Whether an unlock mode requires two authentication steps is not exposed by the API, so that setting can only be changed in the UniFi console.

# User management

Create UniFi Access users, give them a PIN or an NFC card, decide which doors they may open, and deactivate or delete them again — without opening the UniFi Access app.

> **⚠️ Switched off by default, and for good reason.** These actions can grant somebody access to a door. They are only registered once you enable them for the config entry under **Settings → Devices & Services → UniFi Access → Configure**. Home Assistant cannot restrict an action to admin users, so the only real boundary is *which dashboard the card sits on and who may see it*. Put it somewhere the wrong people cannot reach.

The API token needs the **User** and **Credential** permissions for this; the rest of the integration does not.

## The management card

`custom:unifi-access-management-card` puts users and guest passes into one card with two tabs. The guests tab is the existing [guest-pass card](#bundled-lovelace-card) embedded as-is, so nothing about guest passes changes.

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

The per-action switches decide what this particular dashboard may do: a card in the hallway can list users without being able to change anything. **Deleting is off by default** and has to be enabled deliberately.

Each user carries a small icon showing what kind of account it is: **🔗 local** (`mdi:lan-connect`) for a UniFi OS account with a user name, **☁ cloud** (`mdi:cloud-outline`) for one identified by its mail address. The user name itself never leaves the controller — it is a login.

## PIN codes

A PIN can be **generated** or typed in yourself. Generating is the better default: the controller issues a code of exactly the length your readers expect.

That length matters more than it looks. **The API validates nothing at all** — it happily accepts a four-digit PIN on a system configured for six, and that PIN then simply never works at the door. The integration therefore checks the length itself (measured from a generated code), and rejects PINs that are one repeated digit or a run like `123456`.

A PIN is shown **once**, right after it is set. UniFi stores only a hash, so no card and no API call can ever display it again.

## NFC cards

Learning a card works the way you would expect from HA tags — except at the reader instead of the phone:

1. Pick the user, press **Learn card**, choose a reader
2. Hold the card against that reader
3. It is assigned, and the card confirms it

Any reader that reports the ability works — intercom, G2 Pro, G2 Mini, whichever. The list only offers readers that actually can.

> **⚠️ The reader is out of service while it waits.** It blinks and grants nobody access until the enrollment ends. It is released automatically after a minute, by a **Cancel** button, and — should Home Assistant restart mid-enrollment — on the next start. Still: don't do this at your front door at lunchtime.

If the card already belongs to someone else, the card says so **by name** and refuses. Moving a card to a new owner is possible, but only through an explicit confirmation.

> **What does not work: enrolling via the phone.** The Home Assistant Companion app does not read a card's hardware UID — it reads a Home Assistant URL that it wrote to the tag itself. UniFi cards cannot be written that way, so the phone never learns a usable identifier. This is a [long-standing HA limitation](https://github.com/home-assistant/architecture/issues/489), not something the integration can work around.

## Editing a user

Expanding a user opens their first name, last name and mail address alongside the access-policy checkboxes. **Nothing is sent until you press Save** — and the Save button only appears once something actually changed. On a wall-mounted tablet a stray tap can otherwise alter somebody's access without anyone noticing.

Collapsing the row discards unsaved changes, and a background refresh never overwrites them.

## Access policies

The checkboxes in a user's row show the policies assigned **directly to that user**.

Policies a user inherits from a **user group** are deliberately not shown. The per-user assignment cannot remove them, so a checkbox for them would offer a change that silently does nothing. Manage those in the UniFi console.

## Deleting a user

Deleting is deliberately two steps: **deactivate**, then **delete**. That is the controller's own rule — it refuses to delete an active user, and only answers with a bare "Server system error" when you try. Deactivating is the reversible everyday case anyway: credentials stay, but no door opens.

## Actions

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

# Removing the integration
1. Go to **Settings → Devices & Services → Unifi Access**
2. Click on the three-dot menu (⋮) on the integration card
3. Select **Delete**
4. Restart Home Assistant
5. If you installed via HACS you can also uninstall the repository from HACS afterwards

# Wishlist

Nothing outstanding right now — [open an issue](https://github.com/Si-Al-Ri/hass-unifi-access-advanced/issues) if you are missing something.

# Troubleshooting

## Invalid API Key 

You have likely created a Unifi Protect token and you need to create a Unifi Access token

Please create an issue if you have a feature request and pull requests are always welcome!
