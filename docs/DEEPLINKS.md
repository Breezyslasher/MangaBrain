# Deep links

The Android and iOS apps open `mangabrain://` links. One link opens the same
screen on either phone, so a link can live in a note, a Home Assistant
dashboard, a shortcut, or a message to yourself.

| Link | Opens |
|---|---|
| `mangabrain://title/21` | Recommendations for title 21 (the MangaBrain id, as in `/recommend/21`) |
| `mangabrain://search?q=dune` | A title search |
| `mangabrain://describe?q=quiet+found+family+in+space` | A description search (at least 3 characters) |
| `mangabrain://browse` | Browse with the filters saved in the app |
| `mangabrain://foryou` | The For you feed |
| `mangabrain://random` | Surprise me: a random title and its recommendations |
| `mangabrain://mix?ids=21,5114,9253` | Recommendations blending up to five titles; the Mix tab fills with them |
| `mangabrain://discover`, `filters`, `mix`, `settings` | That tab |
| `mangabrain://server?url=http://192.168.1.10:8009` | Use that server, after asking |

Every link except `server` takes `medium` to switch the medium first:
`anime`, `manga`, `light_novel`, `one_shot`, `book`, `movie` or `tv`. For
example, `mangabrain://search?q=dune&medium=book` searches books, and
`mangabrain://foryou?medium=manga` opens the manga For you feed. An unknown
medium is ignored, and a link the app does not recognise only opens the app.

`mangabrain://title/21` and `mangabrain:///title/21` mean the same thing.
`title` also answers to `media` and `recommend`; `foryou` to `for-you`;
`random` to `surprise`.

## The server link

`mangabrain://server?url=...` never changes the server silently: the app
asks first, since a link from anywhere could otherwise point it at someone
else's server. Only the address travels in the link, never the access
token, and the saved token is dropped when the server changes, so it is not
sent to a host it was not made for. Enter the new server's token in
Settings > Server if it needs one.

## Trying a link

- Android: `adb shell am start -a android.intent.action.VIEW -d "mangabrain://title/21"`
- iOS Simulator: `xcrun simctl openurl booted "mangabrain://title/21"`
- Either phone: put the link in a note or a message and tap it.

The routes are parsed in `android/app/src/main/java/com/mangabrain/app/data/DeepLink.kt`
and `ios/MangaBrain/Core/DeepLink.swift`; `tests/test_deeplinks.py` checks
the two list the same routes.
