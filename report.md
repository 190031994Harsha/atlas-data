# Android trial: what was seen

- probe: 7.9 MB, version trial 1, 11 permissions, account name found: 0
- bharat-atlas-trial: 6.7 MB, version trial 1, 11 permissions, account name found: 0

## Android 13 (API 33), WebView 109.<number>.123, 8.8 minutes

- **FAILED** installs and starts (131 s): not within 120 s: data-ready=yes
- **FAILED** second start is faster, a value in localStorage stays, no service worker (0 s): no page in the list
- **FAILED** search a town and open its card (0 s): no page in the list
- **FAILED** voices of the phone (2 s): no page in the list
- **FAILED** position refused: the app says so and goes on (0 s): no page in the list
- **FAILED** keeps a region (small) (103 s): not within 90 s: data-ready=yes
- **FAILED** a real drive begins (0 s): no page in the list
- **FAILED** screen off for 5 minutes (0 s): no drive
- **FAILED** another app in front (0 s): no trip
- **FAILED** renderer killed during a trip (0 s): no drive
- **FAILED** the service ends with the trip (0 s): no page in the list
- **FAILED** trip ends from the notice (0 s): no page in the list
- **FAILED** Telugu: signs and, without a voice, a sound (0 s): no page in the list
- **FAILED** a phone that gives no direction (bearing 0): the trip still finds the road (0 s): no page in the list
- **open** slow net with a kept region (0 s)
- **FAILED** no network: start, search, route and drive (146 s): not within 120 s: data-ready=yes
- **FAILED** print window for a school sheet (0 s): no page in the list
- **FAILED** turned phone, back button (97 s): not within 90 s: data-ready=yes
- **passed** no account name in the log or on a screen, no crash of the app (0 s)
- **open** activity destroyed behind another app ("do not keep activities") (0 s)

## Android 15 (API 35), WebView 124.<number>.219, 24.6 minutes

- **passed** installs and starts (47 s)
- **passed** second start is faster, a value in localStorage stays, no service worker (40 s)
- **passed** search a town and open its card (27 s)
- **passed** voices of the phone (14 s)
- **passed** position refused: the app says so and goes on (33 s)
- **passed** keeps a region (small) (81 s)
- **passed** a real drive begins (74 s)
- **passed** screen off for 5 minutes (311 s)
- **passed** another app in front (56 s)
- **passed** renderer killed during a trip (47 s)
- **passed** the service ends with the trip (14 s)
- **passed** trip ends from the notice (55 s)
- **passed** Telugu: signs and, without a voice, a sound (61 s)
- **open** a phone that gives no direction (bearing 0): the trip still finds the road (0 s)
- **passed** slow net with a kept region (44 s)
- **passed** no network: start, search, route and drive (326 s)
- **passed** print window for a school sheet (10 s)
- **passed** turned phone, back button (11 s)
- **passed** no account name in the log or on a screen, no crash of the app (1 s)
- **passed** activity destroyed behind another app ("do not keep activities") (219 s)

## Blue line of the route in the pictures

- api-35 17-no-net-drive: 3.4 % of the map is route blue
- api-35 17b-no-net-drive-q0: 4.5 % of the map is route blue
- api-35 6-drive: 0.3 % of the map is route blue
- api-35 7-after-the-dark: 3.1 % of the map is route blue
