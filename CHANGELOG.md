# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Nothing yet.

---

# Fork releases

Releases of this fork ([Si-Al-Ri/hass-unifi-access-advanced](https://github.com/Si-Al-Ri/hass-unifi-access-advanced)).

## [3.3.3] - 2026-12-19

This release carries everything since 3.3.0, including the changes listed under
3.3.1 and 3.3.2 below, which were never published on their own.

### Added
- **Popup on door events.** A popup that appears wherever you are in Home
  Assistant — not only on the dashboard that holds a card. It shows the camera
  snapshot, who rang or who came in, and up to four buttons of your choosing,
  for instance the door release. Configured **per door** under
  **Settings → Devices & Services → UniFi Access → Configure → Popup**, with
  independent switches for a ring, a denied access and a granted access, an
  optional recipient filter for rings, and an optional list of Home Assistant
  users it should be shown to — which is how a tablet only shows what belongs
  to its room. It cannot wake a sleeping screen; for that a push notification
  is still the right tool.
- **A live camera can replace the snapshot in the popup.** Pick a camera entity
  per door and the popup shows a live stream instead of the captured still,
  using Home Assistant's own player — WebRTC where the camera supports it, HLS
  otherwise. The snapshot stands in until the stream has its first frame, and
  stays if the stream never starts. The stream is torn down when the popup
  closes.
- **Guest passes that only exist in UniFi can be taken over.** After a
  reinstallation the guest list was empty even though the passes were still
  live in the controller: the list comes from a local registry that holds the
  plain-text PINs, and that registry dies with the config entry. Visitors the
  controller knows but Home Assistant does not now appear as ordinary guest
  rows — with an empty door and no PIN, because neither can be read back. Open
  such a row and two icons offer to adopt it or delete it. Adopting opens the
  usual form with the name filled in and editable, so doors, validity and
  credentials can be set anew.
- **Doorbell events name the intercom room.** Where an intercom reports which
  room was rung, the event now carries it, so an automation can tell two
  entrances apart.

### Fixed
- **Changed timer values fell back to the old one.** The opening and closing
  times for a gate or garage, and the lock-rule interval, kept showing their
  previous value after a change until Home Assistant was restarted.

## [3.3.2] - 2026-08-25

### Fixed
- **The picture of an access could show the previous one.** When two events
  followed each other within about a minute, the second entry in the access log
  sometimes showed the moment of the first. Every entry now shows its own
  picture.

## [3.3.1] - 2026-08-25

### Changed
- **Telling a granted access from a refused one no longer relies on a plain
  substring match.** A result such as `ACCESS_DENIED` or `TOKEN_INVALID` was read
  as an entry, because the word "access" appears in both outcomes. Refusal is now
  matched explicitly and wins, and anything neither expression recognises counts
  as a refusal.
- **The API token is entered and shown as a password.** It was a plain text field
  in setup, re-authentication and reconfiguration — and the reconfiguration form
  pre-filled it with the stored token in readable form.

### Fixed
- **An access never goes without a picture any more.** The picture shown for an
  access used to come from the door thumbnail alone. That thumbnail only travels
  with a location update, and those follow a change of door state — a refused
  entry changes nothing, so it regularly ended up with no picture at all. It also
  only refreshes about once a minute, so what an event did get was often the
  previous one's picture.
  An access additionally references a recording of its own, and its still is now
  fetched from there. The door thumbnail stays the first choice, because it shows
  the whole frame; the still fills in whenever the thumbnail has nothing newer to
  offer, and is replaced as soon as a genuinely newer thumbnail arrives. A
  doorbell ring carries no such reference and keeps using the thumbnail alone.
- **The API token no longer blocks Home Assistant's event loop** while a config
  entry is set up or reconfigured. Without an SSL context of its own the client
  built one, which reads the certificate store from disk.
- **A config entry update listener is no longer combined with reloading methods
  in the config flow.** Home Assistant deprecated that combination in 2026.6 —
  it can reload the integration twice and race — and rejects it from 2026.12.
  The options flow now reloads the entry itself.
- **Removing the integration now deletes the guest-pass registry too.** That file
  holds the guests' names and their PIN codes in plain text, and it was the one
  per-entry store left behind, staying in `.storage` indefinitely.
- **Removing a door device no longer fails while the integration is unloaded.**
  Home Assistant keeps offering device removal after an entry is unloaded, and the
  check for "does this door still exist" ran into missing runtime data. It now
  declines instead, so a door that is merely offline cannot lose its history.

## [3.3.0] - 2026-08-24

### Added
- **User management.** Create UniFi Access users, hand out PIN codes, learn NFC
  cards at any reader, assign access policies, deactivate and delete — all from
  Home Assistant. Off by default: the actions can grant somebody access to a
  door, so they are only registered once enabled for the config entry under
  **Settings → Devices & Services → UniFi Access → Configure**. Needs the
  **User** and **Credential** permissions on the API token.
- **New dashboard card `custom:unifi-access-management-card`** with tabs for
  users and guests. The guests tab embeds the existing guest-pass card, so
  nothing about guest passes changes. Which tabs are shown, in which order, and
  which actions this particular dashboard may perform are all configurable in
  the visual editor — a card on a shared dashboard can list users without being able
  to change anything, and deleting is opt-in.
- **NFC cards are learned at the reader.** Pick a user, press *Learn card*,
  choose a reader, hold the card against it. Any reader that reports the
  ability works. The reader grants no access while it waits and is released
  automatically after a minute, by the cancel button, or on the next start if
  Home Assistant restarted mid-enrollment. A card that already belongs to
  somebody else is refused **by name**; transferring it needs a confirmation.
- **PIN codes are validated.** The API accepts any PIN at all — including one
  of the wrong length, which then never works at the door. The length is
  measured from a code the controller issues, and PINs of one repeated digit or
  a run like `123456` are rejected. A PIN is shown once; UniFi stores only a
  hash.
- **Changes are staged, not sent on touch.** Editing a user's name, mail
  address or access policies only shows a *Save* button; nothing is sent until
  it is pressed. On a wall-mounted tablet a stray tap must not alter anybody's
  access.
- **Diagnostic sensor "NFC Enrollment"** so an automation can react when a card
  has been learned.
- **A doorbell recipient's account type** is shown as a small icon: local UniFi
  OS account or cloud account.

### Changed
- **Doorbell recipients now come from the websocket.** The controller reports
  each door's guard list with names, so the recipients are known without the
  permission that reading users needs — and somebody deleted in UniFi drops out
  of the choice on their own. The card editor offers the door's real recipients
  instead of every account.
- The action `list_users` was renamed to **`list_guards`** (response key
  `guards`) to make room for the new user-management action of that name.
- The guest-pass card's **extend form now opens inside the guest's own block**
  instead of at the bottom of the card, so it is obvious who is being extended.

### Fixed
- **Italian, Dutch and Chinese translations completed** — 43 entity and action
  strings were still falling back to English.

### Documented
- A doorbell ring only reaches the API when the person it is meant for holds an
  **admin role in Access** ("View Only" is enough). Without it the controller
  stays silent: no event, no card entry, no name. This is how Ubiquiti's API
  behaves and nothing the integration can work around.
- Two-step authentication for unlock modes is not exposed by the API and can
  only be changed in the UniFi console.

## [3.2.5] - 2026-08-19

### Fixed
- **The Face Anti-Spoofing level is no longer lost on restart.** While Face
  Unlock is disabled the controller reports a placeholder rather than the
  configured value, which was adopted on every start and showed up as the
  highest setting. The configured level is now stored and restored, and it is
  only taken from the controller while Face Unlock is enabled — so it also
  keeps working when Face Unlock is switched off nightly by an automation.
  Re-enabling Face Unlock now writes the level that was actually configured
  instead of the placeholder.
- **The temporary-lock-rule interval no longer resets to 10 minutes** on every
  restart; the restored value was read but never applied.
- **The door-lock-rule select no longer breaks under a scheduled rule.** The
  controller reports rule types that cannot be selected (`schedule`,
  `lock_now`); these were missing from the option list, so the current state was
  rejected as invalid. The active one is now listed, and `schedule` was added to
  all six translations.
- Entity removal when a door's entity type changes no longer starts a coroutine
  that is never awaited, which left the entity in place.
- The config flow no longer builds the SSL context on the event loop.
- Snapshot images that no event claims are released instead of being held for
  the lifetime of the integration.
- A guest pass whose QR code cannot be downloaded is now rolled back like a
  failed credential assignment, and the rollback deletes the unusable visitor
  outright instead of leaving a cancelled entry behind.
- Both dashboard cards no longer leak an event subscription when they are
  removed while subscribing, and the last-access card bounds its cache of
  signed image URLs to the entries it currently shows.
- Garage/gate covers track their trigger rate limit on a monotonic clock, so a
  clock change cannot disable or block it, and the debounce task is handed to
  Home Assistant instead of being started detached.

## [3.2.4] - 2026-08-13

### Added
- **Camera snapshots in the last-access card.** Readers and intercoms with a
  camera capture a snapshot at the moment of the event; expanding an entry shows
  it as a *Picture* row, and clicking the thumbnail opens it full size. Works for
  granted accesses, denied attempts and doorbell rings alike.
  - Kept as a ring buffer of the 25 most recent events **per door**, matching the
    sensor's history length, so every entry the card can display still has its
    image at any `max_logs` value. No new configuration option.
  - Images are stored as files under `.storage/` and referenced from the event by
    id only, keeping image data out of the recorder database. They survive a
    restart and are deleted with the integration.
  - Served through an authenticated endpoint — unlike `config/www/`, snapshots
    are not reachable without a Home Assistant login.

### Changed
- The three door-thumbnail code paths were merged into a single helper.

### Fixed
- An unusable thumbnail timestamp reported by the controller can no longer
  interrupt the websocket connection.

## [3.2.3] - 2026-08-03

### Added
- **Delete guest passes permanently**, so expired and revoked passes no longer
  pile up: a *Delete* button in the guest pass card (with confirmation) and a new
  `unifi_access.delete_guest_pass` action. Removes the visitor from UniFi Access
  itself, not just from Home Assistant.
  *Revoke* still disables the credentials while keeping the pass reactivatable;
  *delete* cannot be undone.

## [3.2.2] - 2026-07-31

### Changed
- `trigger_doorbell` offers a **device picker**: choose the door or reader from a
  dropdown instead of looking up UniFi IDs. Selecting several devices rings each
  of them; the existing `door_id` / `device_id` fields keep working.
  Supersedes 3.2.1, which used a service target that Home Assistant does not
  allow to be filtered by integration.

## [3.2.1] - 2026-07-31

### Changed
- First attempt at device-picker support for `trigger_doorbell` (superseded by
  3.2.2).

## [3.2.0] - 2026-07-31

### Added
- **New action `unifi_access.trigger_doorbell`** — makes an intercom or reader
  ring from Home Assistant. Targets a door (preferring an intercom when a door
  has several readers) or a specific device, with optional `room_name` to call a
  directory entry and `cancel` to stop a ringing doorbell.
  Requires UniFi Access 4.0.10 or later and an API token with `edit:device`.

## [3.1.1] - 2026-07-29

### Fixed
- **Guest passes:** reactivating or extending a pass that had already ended now
  re-assigns its PIN/QR credentials, so they work at the door again. Previously
  only the validity window was reopened while the controller had already removed
  the credentials. If the stored plaintext PIN is no longer available, a new PIN
  is generated and shown; credentials of a still-active pass are left unchanged.

## [3.1.0] - 2026-07-29

First tagged release of the **advanced** fork, branched from upstream 3.0.8.

### Added
- **Per-reader access-method switches** — Face Unlock, NFC, PIN, QR, Mobile
  Button, Mobile Tap, Hand Wave and Touch Pass, capability-gated per reader.
- **Face Anti-Spoofing** and **PIN Keypad Layout** selects.
- **Time-limited guest passes** (PIN/QR, single or multi-door) with a bundled
  Lovelace card.
- **Last Access** sensor with a bundled Lovelace card; doorbell rings appear as
  their own entries.
- **Garage door / gate (UGT)** cover mode with a per-door entity-type select.
- Doorbell entities fire the standard `ring` event while keeping the legacy
  start/stop events.

### Changed
- Guest card: the green arrival time is shown only while a pass is *active* or
  *expired*; revoked and reactivated passes show the validity end time again.
- Declared `http` and `frontend` as `after_dependencies`, required for the
  bundled cards.
- Documented all advanced features in the README.

---

# Upstream history

Releases of the original [imhotep/hass-unifi-access](https://github.com/imhotep/hass-unifi-access),
kept for reference. This fork branched from upstream **3.0.8**; upstream releases
between 1.3.2 and 3.0.8 are not documented here — see the upstream repository.

## [Unreleased upstream at the time of the fork]

### Added
- Full Unicode support for device names with special characters (ö, ä, ü, etc.)
- Support for Unifi Access G3 Intercom (UA-G3-Intercom)
- Unicode NFC normalization for consistent door name handling
- Fixed doorbell event detection for devices with special character names

### Fixed
- Unicode door name matching issues that prevented doorbell events from being detected
- WebSocket event matching for devices with German umlauts and other special characters

### Changed
- Improved international character support for German, French, and other languages

## [1.3.2] - 2024-10-21

### Changed
- Testing new event behavior
- Documentation updates

## [1.3.1] - 2024-10-21

### Changed
- Updated manifest version
- Documentation improvements

## [1.3.0] - 2024-09-15

### Added
- Door entry/exit result information in event attributes
- Device door association improvements

### Changed
- Updated async entry types for better compatibility

## [1.2.9] - 2024-08-12

### Added
- Better error handling for thumbnails
- Stale entity removal functionality

### Fixed
- Polling issues
- Thumbnail retrieval errors

## [1.2.8] - 2024-07-28

### Fixed
- DPS (Door Position Sensor) handling improvements
- Lock rule logic corrections
- Issues with UA-ULTRA devices (#96)

### Changed
- Version bumping process

## [1.2.7] - 2024-06-15

### Added
- Thumbnail support for door events
- Support for additional hub types
- Updated documentation links

### Changed
- Improved datetime handling
- Better hub compatibility

## [1.2.6] - 2024-05-20

### Added
- Interface device filtering (ignore interface devices)

### Fixed
- Restored missing credential provider functionality
- Small compatibility improvements

## [1.2.5] - 2024-04-18

### Added
- Chinese (Simplified) translation support

### Changed
- Updated manifest version

## [1.2.4] - 2024-03-25

### Added
- Basic support for UA-Intercom devices
- Credential Provider information for access.logs.add events
- Improved logging functionality

### Changed
- Updated README with new device support

## [1.2.3] - 2024-02-28

### Added
- Support for UAH-DOOR device type
- Default handler for unknown hub types
- Better error messages for unsupported devices

### Fixed
- Issue templates updated
- Documentation type corrections

## [1.2.2] - 2024-02-15

### Added
- Support for multiple doors on single update messages
- German (de) translation
- Italian (it) translation
- Dutch (nl) translation

### Changed
- Improved multi-door handling logic
- Code comments and documentation

## [1.2.1] - 2024-01-20

### Added
- Translation support infrastructure
- Multiple language files

## [1.2.0] - 2024-01-10

### Added
- Evacuation and lockdown functionality
- Temporary lock rules support
- Support for UGT (Unifi Gate Hub) devices
- Support for UAH-Ent (Enterprise) devices
- Support for UA-ULTRA devices
- GitHub Actions workflow
- Translation keys system

### Fixed
- Coordinator performance improvements
- Door lock rule support detection
- KeyError exception handling

### Changed
- Manifest file organization (alphabetical sorting)
- Documentation updates

## [1.1.6] - 2023-11-15

### Changed
- Version number update

## [1.1.5] - 2023-11-10

### Changed
- Updated manifest version
- Updated requests and websocket-client library versions

### Added
- Hardware doorbell support
- Instant updates via WebSocket
- Configuration cleanup

## [1.1.4] - 2023-10-25

### Added
- Support for OPEN door events
- Code refactoring for better maintainability

## [1.1.3] - 2023-10-15

### Added
- Event system implementation
- Access and doorbell press events
- Event metadata (door_name, door_id, type, authentication, actor)

### Fixed
- Potential threading issues
- Unused variable cleanup

### Changed
- README documentation improvements

## [1.1.2] - 2023-09-28

### Fixed
- Doorbell press variable assignment issues

## [1.1.1] - 2023-09-20

### Added
- Automatic WebSocket reconnection on connection close
- 5-second retry interval for reconnections

### Fixed
- Connection stability improvements

## [1.1.0] - 2023-09-10

### Added
- WebSocket support for real-time updates
- Doorbell status as boolean sensor
- String localization support

### Changed
- Moved from polling to WebSocket-based updates
- Improved real-time responsiveness

## [1.0.3] - 2023-08-25

### Fixed
- Only add doors when `is_bind_hub` is True
- Improved hub binding logic

## [1.0.2] - 2023-08-15

### Added
- Support for custom ports in configuration

## [1.0.1] - 2023-08-10

### Added
- SSL certificate verification option
- Configurable SSL handling

### Changed
- README documentation updates

## [1.0.0] - 2023-08-01

### Added
- Initial release
- Basic Unifi Access integration
- Door lock/unlock functionality
- Door position sensors
- Configuration flow setup
- Support for UAH (Unifi Access Hub)
- HACS integration
- Basic documentation

### Features
- Door control via Home Assistant interface
- Door position monitoring
- API token-based authentication
- SSL certificate handling options

---

## Legend

- **Added** - New features
- **Changed** - Changes in existing functionality  
- **Deprecated** - Soon-to-be removed features
- **Removed** - Removed features
- **Fixed** - Bug fixes
- **Security** - Vulnerability fixes